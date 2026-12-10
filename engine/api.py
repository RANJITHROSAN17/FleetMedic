"""FleetMedic API. X-Demo-Actor is NOT authentication: run the public demo in
FLEETMEDIC_DEMO_MODE with synthetic data only. See DEPLOY.md."""
import os, threading
from fastapi import FastAPI, Header, HTTPException
from fastapi.responses import FileResponse
from pathlib import Path
from engine.core import Store, Denied
from engine.demo_diagnosis import demo_mode_enabled

app=FastAPI(title='FleetMedic simulator API')
store=Store(os.getenv('FLEETMEDIC_DB','fleetmedic.db'))
lock=threading.RLock()
# Fixed test personas only, NOT a security boundary for public deployment.
PERSONAS={'a-operator':('tenant-a','operator'),'a-approver':('tenant-a','approver'),'b-operator':('tenant-b','operator')}
def actor(value):
    if value not in PERSONAS: raise HTTPException(401,'Unknown demo persona')
    return PERSONAS[value]
def invoke(f):
    try:
        with lock: return f()
    except Denied as e: raise HTTPException(403,str(e)) from e
@app.get('/')
def home(): return FileResponse(Path(__file__).resolve().parent.parent / 'web' / 'index.html')
@app.get('/health')
def health():
    arn=os.getenv('FLEETMEDIC_RUNTIME_ARN')
    mode='agentcore' if arn else ('demo-rules' if demo_mode_enabled() else 'unconfigured')
    return {'status':'ok','mode':'SIMULATED','diagnosis_mode':mode,
            'security':'DEMO — synthetic data only; demo personas are not authenticated'}
@app.post('/local-admin/reset')
def reset():
    if os.getenv('FLEETMEDIC_ALLOW_RESET')!='1': raise HTTPException(403,'Reset disabled')
    return invoke(lambda:(store.seed() or {'reset':True}))
@app.post('/incidents')
def trigger(x_demo_actor:str=Header()):
    tenant,role=actor(x_demo_actor)
    if role!='operator': raise HTTPException(403,'Operator required')
    return invoke(lambda:{'incident_id':store.trigger(tenant)})
@app.get('/incidents/{incident}')
def incident(incident:str,x_demo_actor:str=Header()):
    tenant,_=actor(x_demo_actor); return invoke(lambda:store.get_incident(tenant,incident))
@app.post('/incidents/{incident}/diagnose')
def diagnose(incident:str,x_demo_actor:str=Header()):
    tenant,_=actor(x_demo_actor)
    obj=invoke(lambda:store.get_incident(tenant,incident))
    from engine.runtime_client import diagnose_runtime, RuntimeErrorSafe
    arn=os.getenv('FLEETMEDIC_RUNTIME_ARN')
    # A configured Runtime always wins; demo mode is only an explicit fallback.
    if not arn and demo_mode_enabled():
        from engine.demo_diagnosis import demo_diagnosis
        try:
            return demo_diagnosis(obj)
        except RuntimeErrorSafe as e:
            raise HTTPException(400,str(e)) from e
    try:
        return diagnose_runtime(obj,arn,os.getenv('AWS_REGION','ap-southeast-2'))
    except RuntimeErrorSafe as e:
        raise HTTPException(503,str(e)) from e
@app.post('/incidents/{incident}/proposal')
def proposal(incident:str,x_demo_actor:str=Header()):
    tenant,role=actor(x_demo_actor)
    if role!='operator': raise HTTPException(403,'Operator required')
    return invoke(lambda:store.propose(tenant,incident,x_demo_actor))
@app.post('/proposals/{proposal}/approve')
def approve(proposal:str,x_demo_actor:str=Header()):
    tenant,role=actor(x_demo_actor)
    if role!='approver': raise HTTPException(403,'Approver required')
    return invoke(lambda:(store.approve(tenant,proposal,x_demo_actor) or {'approved':True}))
@app.post('/proposals/{proposal}/execute')
def execute(proposal:str,x_demo_actor:str=Header()):
    tenant,role=actor(x_demo_actor)
    if role!='operator': raise HTTPException(403,'Operator required')
    return invoke(lambda:store.execute(tenant,proposal))
@app.get('/service')
def service(x_demo_actor:str=Header()):
    tenant,_=actor(x_demo_actor); return invoke(lambda:store.service(tenant))

@app.get('/incidents/{incident}/receipt')
def receipt(incident:str,x_demo_actor:str=Header()):
    from engine.receipt import export_receipt
    tenant,_=actor(x_demo_actor)
    return invoke(lambda:export_receipt(store,tenant,incident))
