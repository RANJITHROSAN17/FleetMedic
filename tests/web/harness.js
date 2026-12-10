/* Executes the operator console's inline JS against a mocked DOM + fetch.
   Catches the class of bug that silently breaks the page for judges. */
// Minimal DOM + fetch mock to actually RUN the page script.
const fs = require('fs');
const path = require('path');
const page = fs.readFileSync(path.join(__dirname, '..', '..', 'web', 'index.html'), 'utf8');
const m = page.match(/<script>([\s\S]*?)<\/script>/);
if (!m) { console.error('no inline script found in web/index.html'); process.exit(1); }
const src = m[1];

const els = {};
function el(id){ if(!els[id]) els[id]={id,textContent:'',style:{},disabled:false,onclick:null,addEventListener(){}}; return els[id]; }
global.document = { getElementById: el };

const health = JSON.parse(process.argv[2] || '{}');
global.fetch = async (path, opts) => {
  if (path === '/health') return { ok:true, json: async()=>health };
  if (path === '/incidents' ) return { ok:true, json: async()=>({incident_id:'inc-1'}) };
  if (path.includes('/incidents/') && path.endsWith('/diagnose')) return { ok:true, json: async()=>({diagnosis:'d', model_called:true, model_id:'m', usage:{inputTokens:10,outputTokens:5}}) };
  return { ok:true, json: async()=>({state:'X', evidence:[{type:'alert'}]}) };
};

(async () => {
  eval(src);
  await new Promise(r=>setTimeout(r,50));
  console.log('mode-tag :', el('mode-tag').textContent);
  console.log('mode-pill:', el('mode-pill').textContent);
  console.log('hint     :', el('mode-hint').textContent);
  console.log('diag-note:', el('diag-note').textContent.slice(0,70));
  // Exercise the trigger + diagnose handlers to prove they don't throw.
  await el('trigger').onclick();
  await el('diagnose').onclick();
  const m = el('output').textContent.match(/_VERIFIED[^"]*/);
  console.log('verified :', m ? m[0] : 'NOT FOUND');
})();
