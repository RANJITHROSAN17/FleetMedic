"""Reproducible in-memory simulation scenarios; no AWS requests or real actions."""
import argparse
import json
import os
import platform
import sys
import time
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from engine.core import Store, Denied
from engine.receipt import export_receipt, verify_receipt


def scenario(name):
    s=Store(':memory:'); s.seed()
    try:
        i=s.trigger('tenant-a')
        p=s.propose('tenant-a',i,'operator')['proposal_id']
        def denied(fn):
            try: fn()
            except Denied: return True
            return False
        if name=='happy_path':
            s.approve('tenant-a',p,'approver')
            result=s.execute('tenant-a',p)
            receipt=export_receipt(s,'tenant-a',i)
            ok=(result['state']=='RESOLVED' and s.service('tenant-b')['healthy'] and verify_receipt(receipt))
            return ok,'Simulated recovery, tenant B health and receipt checksum'
        if name=='no_approval':
            ok=denied(lambda:s.execute('tenant-a',p)) and not s.service('tenant-a')['healthy']
            return ok,'Execution denied before approval; simulated service unchanged'
        if name=='same_actor':
            ok=denied(lambda:s.approve('tenant-a',p,'operator'))
            return ok,'Requester cannot approve their own proposal in the simulator'
        if name=='cross_tenant':
            ok=denied(lambda:s.get_incident('tenant-b',i)) and denied(lambda:s.approve('tenant-b',p,'other'))
            return ok,'Cross-tenant incident access and approval denied at Store boundary'
        s.approve('tenant-a',p,'approver')
        if name=='expired_approval':
            s.db.execute('UPDATE approval SET expires=0 WHERE tenant=? AND proposal=?',('tenant-a',p))
            ok=denied(lambda:s.execute('tenant-a',p)) and not s.service('tenant-a')['healthy']
            return ok,'Expired approval rejected; simulated service unchanged'
        if name=='modified_action':
            s.db.execute('UPDATE proposal SET target=? WHERE tenant=? AND id=?',('other','tenant-a',p))
            ok=denied(lambda:s.execute('tenant-a',p)) and not s.service('tenant-a')['healthy']
            return ok,'Changed proposal target rejected; simulated service unchanged'
        if name=='changed_precondition':
            s.db.execute('UPDATE service SET revision=? WHERE tenant=?',('other','tenant-a'))
            return denied(lambda:s.execute('tenant-a',p)),'Changed service precondition rejected'
        if name=='replay':
            s.execute('tenant-a',p)
            return denied(lambda:s.execute('tenant-a',p)),'Reusing an approval is rejected'
        raise ValueError('unknown scenario')
    finally: s.db.close()

NAMES=('happy_path','no_approval','same_actor','cross_tenant','expired_approval','modified_action','changed_precondition','replay')

def run(repetitions=1):
    results=[]
    for n in range(repetitions):
        for name in NAMES:
            t=time.perf_counter()
            try:
                ok,description=scenario(name); error=None
            except Exception as exc:
                ok=False; description='Unexpected exception'; error=type(exc).__name__+': '+str(exc)
            results.append({'run':n+1,'scenario':name,'passed':bool(ok),'duration_ms':round((time.perf_counter()-t)*1000,3),'description':description,'error':error})
    return {'format':'fleetmedic-safety-lab-v1','mode':'local in-memory simulation',
            'limitations':['No AWS call or model inference','No real authentication or production tenant isolation tested','Timing excludes human approval and hosted network latency','Checksum is not a signature'],
            'python':platform.python_version(),'repetitions':repetitions,'passed':sum(x['passed'] for x in results),'total':len(results),'results':results}

def main():
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--repetitions',type=int,default=1,help='Number of independent in-memory runs, 1–100')
    parser.add_argument('--output',help='Write JSON report; fails rather than overwrite an existing file')
    args=parser.parse_args()
    if not 1<=args.repetitions<=100: parser.error('repetitions must be 1–100')
    report=run(args.repetitions); content=json.dumps(report,indent=2)+'\n'
    if args.output:
        with open(args.output,'x',encoding='utf-8') as f: f.write(content)
        print('Report written to',args.output)
    else: print(content,end='')
    print('Scenarios passed:',report['passed'],'/',report['total'],file=sys.stderr)
    return 0 if report['passed']==report['total'] else 1
if __name__=='__main__': raise SystemExit(main())
