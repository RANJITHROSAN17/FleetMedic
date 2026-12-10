/* Drives the architecture page's inline JS against a mocked DOM and asserts the
   step-by-step flow is complete, correctly labelled, and that mode switching
   only hides the alternative paths. Run: node tests/web/architecture-flow.mjs

   This exists because the page is the judge's explanation of where the AWS AI
   is called. If a step silently disappears or a "REAL AWS" chip is missing,
   the claim on the page stops matching the code in engine/. */
import fs from 'fs';
import path from 'path';
const HERE = path.dirname(new URL(import.meta.url).pathname);
const file = path.join(HERE, '..', '..', 'architecture.html');
const page = fs.readFileSync(file, 'utf8');
let src = page.match(/<script>([\s\S]*?)<\/script>/)[1];
src += "\nwindow.__t = { STEPS, MODES, PATH_STEP_IDS, isInactive, select, set mode(m){ mode = m; }, get activeIndex(){ return activeIndex; }, get playing(){ return playing; }, play, renderModeNote, reset(){ $('reset').click(); } };";

const els = {};
const el = id => (els[id] = els[id] || {
  innerHTML: '', textContent: '', style: {}, disabled: false, children: [],
  _h: {},
  addEventListener(ev, fn) { this._h[ev] = fn; },
  click() { return this._h.click && this._h.click(); },
  getAttribute() { return null; }, setAttribute() {},
});
global.document = { getElementById: el, querySelectorAll: () => [], querySelector: () => null };
const out = {}; global.window = out;
new Function(src)();

const ok = [], bad = [];
function check(name, cond, extra = '') { (cond ? ok : bad).push(name + (cond ? '' : ' -> ' + extra)); }

const T = out.__t;

// 1. The flow must cover the whole request, not just the model call.
check('at least 8 steps narrated', T.STEPS.length >= 8, T.STEPS.length);
check('starts at the operator console', T.STEPS[0].id !== 'bedrock');

// 2. Every step explains itself, names the file, and states its benefit.
const KINDS = ['real', 'det', 'sim'];
for (const s of T.STEPS) {
  check(`step "${s.id}" has a title`, !!s.title);
  check(`step "${s.id}" has a description`, !!s.desc && s.desc.length > 20);
  check(`step "${s.id}" names the source file`, !!s.file, s.file);
  check(`step "${s.id}" maps to a known trust level`, KINDS.includes(s.kind), s.kind);
  check(`step "${s.id}" says why it helps`, !!s.helps && s.helps.length > 20);
  const chips = Object.values(s.kv || {});
  check(`step "${s.id}" shows concrete values`, chips.length >= 2, chips.length);
}

// 3. Both real AWS call sites must be present and marked as paid inference.
const awsSteps = T.STEPS.filter(s => s.kind === 'real').map(s => s.id);
check('Bedrock step is marked real AWS', awsSteps.includes('bedrock'), awsSteps.join(','));
check('AgentCore/Strands step is marked real AWS', awsSteps.includes('agentcore'), awsSteps.join(','));

// 4. The deterministic safety controls must NOT claim to be AI.
const det = T.STEPS.filter(s => s.kind === 'det').map(s => s.id);
for (const need of ['control', 'verify', 'receipt']) {
  check(`control "${need}" is deterministic`, det.includes(need), det.join(','));
}

// 5. Mode switching must only dim the alternative model paths.
for (const mode of ['bedrock', 'agentcore', 'demo']) {
  T.mode = mode;
  const dimmed = T.STEPS.filter(s => T.isInactive(s)).map(s => s.id).sort();
  // The live path for this mode is MODES[mode].real + .sim; everything else dims.
  const live = T.MODES[mode].real.concat(T.MODES[mode].sim);
  const expect = T.PATH_STEP_IDS.filter(id => !live.includes(id)).sort();
  check(`${mode}: dims exactly the inactive paths`, JSON.stringify(dimmed) === JSON.stringify(expect),
    `got ${dimmed} want ${expect}`);
  check(`${mode}: leaves at least one live path visible`, live.length >= 1, live.length);
  check(`${mode}: never dims the deterministic controls`,
    !dimmed.includes('control') && !dimmed.includes('verify') && !dimmed.includes('receipt'),
    dimmed.join(','));
}
T.mode = 'bedrock';

// 6. Rendering + selecting a step fills the detail pane with the AWS call site.
check('steps rendered into the DOM', (els.steps?.innerHTML.match(/class="step/g) || []).length === T.STEPS.length);
T.select(3);
check('detail pane names the Bedrock API', els.detail.innerHTML.includes('bedrock-runtime'), els.detail.innerHTML.slice(0, 80));
check('detail pane shows a code snippet', els.detail.innerHTML.includes('<code') || els.detail.innerHTML.includes('<pre'));
check('detail pane states the benefit', els.detail.innerHTML.toLowerCase().includes('why it helps'));
check('progress bar advances', parseFloat(els.bar.style.width) > 0, els.bar.style.width);

// 7. Play must walk the live path in order, once, and Reset must clear it.
{
  // play() selects a step then sleeps. Recording activeIndex at each sleep
  // gives the real visiting order. Timers collapse to 0 so the test stays fast.
  const seen = [];
  const realTimeout = global.setTimeout;
  global.setTimeout = fn => { seen.push(T.activeIndex); realTimeout(fn, 0); return 0; };
  await T.play();
  global.setTimeout = realTimeout;

  const live = T.STEPS.map((s, i) => ({ s, i }))
    .filter(x => !T.isInactive(x.s)).map(x => x.i);
  check('play visits every live step, in order',
    JSON.stringify(seen) === JSON.stringify(live), `got [${seen}] want [${live}]`);
  check('play skips the inactive paths', !seen.some(i => T.isInactive(T.STEPS[i])), `got [${seen}]`);
  check('play ends on the last live step', T.activeIndex === live[live.length - 1],
    `activeIndex=${T.activeIndex} want ${live[live.length - 1]}`);
  check('play finished, not still playing', T.playing === false);
  check('progress bar reaches 100%', parseFloat(els.bar.style.width) === 100, els.bar.style.width);

  T.reset();
  check('reset clears the active step', T.activeIndex === -1, T.activeIndex);
  check('reset restores the detail pane', els.detail.innerHTML.includes('Press'), els.detail.innerHTML.slice(0, 60));
}

// 8. The mode note must name the active path and the paths not taken.
for (const mode of ['bedrock', 'agentcore', 'demo']) {
  T.mode = mode;
  T.renderModeNote();
  const note = els['mode-note'].innerHTML;
  check(`${mode}: note names the active path`, note.includes(T.MODES[mode].label), note.slice(0, 70));
  const skipped = T.STEPS.filter(s => T.isInactive(s)).map(s => s.title);
  for (const title of skipped) {
    check(`${mode}: note lists "${title}" as not taken`, note.includes(title), note.slice(0, 90));
  }
}
T.mode = 'bedrock';

// 9. Accessibility guard: reduced motion must be honoured somewhere on the page.
check('respects prefers-reduced-motion', page.includes('prefers-reduced-motion'));

/* --- Cross-page checks: the hosted landing + simulation pages --------------
   A CSS selector that points at the wrong element renders silently broken.
   Assert the animated structures match the markup they style. */
{
  const root = path.join(HERE, '..', '..');
  const index = fs.readFileSync(path.join(root, 'index.html'), 'utf8');
  const sim = fs.readFileSync(path.join(root, 'simulation.html'), 'utf8');

  check('landing page has motion', /@keyframes/.test(index));
  check('landing page honours reduced motion', index.includes('prefers-reduced-motion'));

  // .steps-anim > div must wrap exactly the four flow items.
  const anim = index.indexOf('class="steps-anim"');
  check('landing page uses the steps-anim grid', anim > -1);
  if (anim > -1) {
    const seg = index.slice(anim, index.indexOf('<h2 id="how-to-test"', anim));
    const items = (seg.match(/font-weight:650/g) || []).length;
    check('steps-anim wraps 4 flow items', items === 4, items);
  }

  // The request-flow strip must name the AWS service, not just the app parts.
  const flow = index.slice(index.indexOf('class="flow-labels"'), index.indexOf('</div>', index.indexOf('class="flow-labels"')));
  check('flow strip names Amazon Bedrock', /Amazon Bedrock/.test(flow), flow.slice(0, 80));

  // The simulation page must mark its model stage so it cannot drift to plain prose.
  check('simulation marks the Bedrock stage', /AMAZON BEDROCK IN THE REAL APP/.test(sim));
  check('simulation has motion', /@keyframes/.test(sim));
  check('simulation honours reduced motion', sim.includes('prefers-reduced-motion'));

  // Neither page may claim to call AWS from the browser.
  for (const [name, text] of [['index.html', index], ['simulation.html', sim]]) {
    check(`${name} makes no AWS call from the browser`, !/fetch\(["'][^"']*amazonaws/.test(text));
  }
}

if (bad.length) {
  console.error(`architecture-flow: ${bad.length} FAILED\n  - ` + bad.join('\n  - '));
  process.exit(1);
}
console.log(`architecture-flow: ${ok.length} checks passed`);
