/* Verifies the landing page copy buttons deliver executable commands,
   including the Windows single-backslash script path. */
import fs from 'fs';
const page = fs.readFileSync('index.html','utf8');
const src = page.match(/<script>([\s\S]*?)<\/script>/)[1];
const btns = [];
Object.defineProperty(globalThis, 'navigator', {
  value: { clipboard: { writeText: async (t) => { globalThis.__copied = t; } } },
  configurable: true,
});
global.document = {
  querySelectorAll: sel => btns,
  createElement: () => ({ style:{}, select(){}, value:'' }),
  body: { appendChild(){}, removeChild(){} },
  execCommand: () => true,
};
btns.push({ getAttribute: () => "cd FleetMedic-main\n.\\run-demo.ps1",
            addEventListener: (e, fn) => { btns.handler = fn; },
            get textContent(){return 'Copy';}, set textContent(v){} });
new Function(src)();
(async () => {
  await btns.handler.call(btns[0]);
  console.log('clipboard received:', JSON.stringify(globalThis.__copied));
})();
