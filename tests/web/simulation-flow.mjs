/* Drives the browser simulation's state machine and asserts every denial
   path matches the Python server. Run: node tests/web/simulation-flow.mjs */
import fs from 'fs';
import path from 'path';
const HERE = path.dirname(new URL(import.meta.url).pathname);
const page = fs.readFileSync(path.join(HERE,'..','..','simulation.html'),'utf8');
let src = page.match(/<script>([\s\S]*?)<\/script>/)[1];
// Capture audit + state by exposing internals for the test.
src += "\nwindow.__t = { createIncident, propose, approve, execute, receipt, get S(){return S;}, get i(){return incidentId;}, get p(){return proposalId;} };";
const els = {};
const el = id => (els[id] = els[id] || { textContent:'', innerHTML:'', disabled:false, addEventListener(){}, style:{} });
global.document = { getElementById: el, querySelectorAll: () => [] };
const out = {}; global.window = out;
new Function(src)();

const ok = [], bad = [];
function check(name, cond, extra='') { (cond?ok:bad).push(name + (cond?'':' -> '+extra)); }

const T = out.__t;
// 1. Full happy path
const inc = T.createIncident();
check('incident created', !!inc, inc);
check('tenant-a unhealthy', T.S.services['tenant-a'].healthy === 0);
const pid = T.propose(inc, 'a-operator');
check('proposal created', !!pid);
check('state WAITING_APPROVAL', T.S.incidents[inc].state === 'WAITING_APPROVAL');

// 2. Denials
check('self-approve denied', T.approve(pid,'a-operator') === false);
check('execute-before-approve denied', T.execute(pid,'a-operator') === null);
check('separate approver ok', T.approve(pid,'a-approver') === true);

// 3. Tamper: mutate payload after approval
const digestBefore = T.S.proposals[pid].digest;
T.S.proposals[pid].payload.target = 'latest';
check('tamper caught', T.execute(pid,'a-operator') === null);
T.S.proposals[pid].payload.target = 'stable';   // restore

// 4. Expiry
T.S.proposals[pid].expires = Date.now() - 1000;
check('expired approval denied', T.execute(pid,'a-operator') === null);
T.S.proposals[pid].expires = Date.now() + 300000;

// 5. Success + replay
check('execute resolves', T.execute(pid,'a-operator') === 'RESOLVED');
check('tenant-a recovered', T.S.services['tenant-a'].healthy === 1);
check('replay denied', T.execute(pid,'a-operator') === null);
check('tenant-b untouched', T.S.services['tenant-b'].healthy === 1);

// 6. Receipt checksum
const r = T.receipt(inc);
check('receipt has 64-hex checksum', /^[0-9a-f]{64}$/.test(r.sha256), r.sha256);

// 7. Second incident rejected while service bad? (after recovery it should work)
const inc2 = T.createIncident();
check('can seed a second incident after recovery', !!inc2);

console.log('PASS:'); ok.forEach(x=>console.log('  ✓ '+x));
if (bad.length) { console.log('FAIL:'); bad.forEach(x=>console.log('  ✗ '+x)); process.exit(1); }
