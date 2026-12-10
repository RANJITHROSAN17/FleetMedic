/* Verifies the landing page's copy buttons deliver executable commands.

   The bug this guards against: HTML-escaped backslashes turning a Windows path
   into a broken command on the clipboard. The original version of this test used
   a hardcoded fixture, so it verified the handler but not the shipped commands.
   This version reads every data-copy value out of index.html, so a broken
   command in the page is what fails the test. */
import fs from 'fs';
import path from 'path';
import { fileURLToPath } from 'url';

const HERE = path.dirname(fileURLToPath(import.meta.url));
const page = fs.readFileSync(path.join(HERE, '..', '..', 'index.html'), 'utf8');

const ok = [], bad = [];
const check = (name, cond, extra = '') => (cond ? ok : bad).push(name + (cond ? '' : ' -> ' + extra));

/* --- 1. Pull the real copy payloads out of the page ---------------------- */
const unescapeHtml = s => s
  .replace(/&quot;/g, '"').replace(/&#39;/g, "'")
  .replace(/&lt;/g, '<').replace(/&gt;/g, '>').replace(/&amp;/g, '&');

const raw = [...page.matchAll(/data-copy="([^"]*)"/g)].map(m => unescapeHtml(m[1]));
check('page has copy buttons', raw.length > 0, raw.length);

/* --- 2. Every command must be complete and runnable ---------------------- */
// Only the "download and run" commands must cd into the extracted folder and
// finish by invoking a launcher. Diagnostics like `python scripts/verify_aws.py`
// are run from the repo root and are checked for shape, not entry.
const isLauncherCommand = cmd => /run-(demo|real)\.(sh|cmd|ps1)/.test(cmd);
// `--check` mode deliberately validates the environment instead of starting the
// server, so it does not need a model, but it must still be a real invocation.
const isCheckMode = cmd => /run-real\.(sh|cmd|ps1)\s+--check/.test(cmd);

for (const cmd of raw) {
  const firstLine = cmd.split('\n')[0];

  if (isLauncherCommand(cmd)) {
    check(`[${firstLine.slice(0, 40)}] starts in the repo`,
      /^cd FleetMedic-main$/.test(firstLine), JSON.stringify(firstLine));
  }

  // No leftover HTML entities, which would paste literally into a shell.
  check(`[${firstLine.slice(0, 40)}] has no HTML entities`, !/&(amp|quot|lt|gt|#\d+);/.test(cmd), cmd);

  // A Windows path needs a single backslash before the script name.
  // `.\\run-demo.ps1` (doubled) is the classic escaping bug.
  if (/run-[\w.-]+\.ps1/.test(cmd)) {
    const badSlash = /\\\\run-/.test(cmd);
    check(`[${firstLine.slice(0, 40)}] ps1 path uses one backslash`, !badSlash, JSON.stringify(cmd));
  }

  // A .cmd launcher MUST be prefixed with .\ to run.
  // PowerShell resolves a bare name from PATH, not the current directory, so
  // "run-demo.cmd" alone fails with CommandNotFoundException. This exact bug
  // shipped once; the check stays.
  if (/run-[\w.-]+\.cmd/.test(cmd)) {
    const bare = /(?:^|\n)\s*(run-(?:demo|real)\.cmd)/.exec(cmd);
    check(`[${firstLine.slice(0, 40)}] cmd launcher is prefixed with .\\`,
      !bare, bare ? `bare invocation: ${bare[1]}` : '');
  }

  // Real-mode commands that START the server must name a target, or the
  // launcher refuses to start. A --check run is exempt: it reports what is
  // missing instead of starting.
  if (/run-real\.(sh|cmd|ps1)/.test(cmd) && !isCheckMode(cmd)) {
    check(`[${firstLine.slice(0, 40)}] real command selects a path`,
      /FLEETMEDIC_BEDROCK_MODEL|FLEETMEDIC_RUNTIME_ARN/.test(cmd), JSON.stringify(cmd));
  }

  // That final line must be an actual command, not a comment or blank.
  const lastLine = cmd.trimEnd().split('\n').pop().trim();
  if (isLauncherCommand(cmd)) {
    check(`[${firstLine.slice(0, 40)}] ends with a launcher invocation`,
      /^(?:\.\/|\.\\|)run-(?:demo|real)\.(?:sh|cmd|ps1)(?: --check)?$/.test(lastLine),
      JSON.stringify(lastLine));
  } else {
    check(`[${firstLine.slice(0, 40)}] ends with a command, not a comment`,
      lastLine.length > 0 && !lastLine.startsWith('#') && !lastLine.startsWith('REM '),
      JSON.stringify(lastLine));
  }
}

/* --- 3. Drive the page's real handler with each payload ------------------ */
const handlerSrc = page.match(/<script>([\s\S]*?)<\/script>/)[1];
const buttons = raw.map(payload => {
  const b = {
    getAttribute: k => (k === 'data-copy' ? payload : null),
    addEventListener: (_e, fn) => { b.handler = fn; },
    textContent: 'Copy',
  };
  return b;
});

Object.defineProperty(globalThis, 'navigator', {
  value: { clipboard: { writeText: async t => { globalThis.__copied = t; } } },
  configurable: true,
  writable: true,
});
globalThis.document = {
  querySelectorAll: sel => (sel.includes('copy') ? buttons : []),
  createElement: () => ({ style: {}, select() {}, value: '' }),
  body: { appendChild() {}, removeChild() {} },
  execCommand: () => true,
};

new Function(handlerSrc)();

for (const b of buttons) {
  if (!b.handler) { check('button got a click handler', false, 'no handler attached'); continue; }
  globalThis.__copied = undefined;
  await b.handler.call(b);
  const expected = b.getAttribute('data-copy');
  check(`clipboard received the exact command [${expected.split('\n')[0].slice(0, 30)}]`,
    globalThis.__copied === expected, JSON.stringify(globalThis.__copied));
}

/* --- 4. The Windows .cmd launcher must be offered ------------------------ */
check('page offers the .cmd launcher for Windows',
  raw.some(c => /^\.\\run-demo\.cmd$/m.test(c)), 'no .cmd launcher in any copy button');

if (bad.length) {
  console.error(`copy-buttons: ${bad.length} FAILED\n  - ` + bad.join('\n  - '));
  process.exit(1);
}
console.log(`copy-buttons: ${ok.length} checks passed across ${raw.length} commands`);
