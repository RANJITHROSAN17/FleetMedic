"""FleetMedic API. X-Demo-Actor is NOT authentication: run the public demo in
FLEETMEDIC_DEMO_MODE with synthetic data only. See DEPLOY.md."""
import os, threading
from fastapi import FastAPI, Header, HTTPException, Request
from fastapi.responses import FileResponse
from pathlib import Path
from engine.core import Store, Denied
from engine.demo_diagnosis import demo_mode_enabled
from engine.guard import ModelCallGuard, client_key

app=FastAPI(title='FleetMedic simulator API')
store=Store(os.getenv('FLEETMEDIC_DB','fleetmedic.db'))
lock=threading.RLock()
model_guard=ModelCallGuard()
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
def diagnosis_mode():
    if os.getenv('FLEETMEDIC_RUNTIME_ARN'): return 'agentcore'
    from engine.bedrock_direct import direct_enabled
    if direct_enabled(): return 'bedrock'
    return 'demo-rules' if demo_mode_enabled() else 'unconfigured'


@app.get('/health')
def health():
    body={'status':'ok','mode':'SIMULATED','diagnosis_mode':diagnosis_mode(),
          'security':'DEMO — synthetic data only; demo personas are not authenticated'}
    if diagnosis_mode() in ('agentcore','bedrock'):
        body['model_budget']=model_guard.stats()
    return body
@app.post('/local-admin/reset')
def reset():
    if os.getenv('FLEETMEDIC_ALLOW_RESET')!='1': raise HTTPException(403,'Reset disabled')
    result=invoke(lambda:(store.seed() or {'reset':True}))
    model_guard.note_reset()
    return result
@app.post('/incidents')
def trigger(x_demo_actor:str=Header()):
    tenant,role=actor(x_demo_actor)
    if role!='operator': raise HTTPException(403,'Operator required')
    return invoke(lambda:{'incident_id':store.trigger(tenant)})
@app.get('/incidents/{incident}')
def incident(incident:str,x_demo_actor:str=Header()):
    tenant,_=actor(x_demo_actor)
    try:
        return invoke(lambda:store.get_incident(tenant,incident))
    except HTTPException as e:
        # Distinguish a genuine authorization denial from stale demo state.
        # A cross-tenant attempt must stay a 403 with the isolation message,
        # because that denial is one of the behaviours judges are asked to test.
        if e.status_code==403 and not store.incident_exists(incident):
            raise HTTPException(409,'This incident is no longer in the demo database. It was probably reset by another visitor or a redeploy. Click "Create incident" to start a fresh walkthrough.') from e
        raise
@app.post('/incidents/{incident}/diagnose')
def diagnose(incident:str,request:Request,x_demo_actor:str=Header()):
    tenant,_=actor(x_demo_actor)
    obj=invoke(lambda:store.get_incident(tenant,incident))
    from engine.runtime_client import diagnose_runtime, RuntimeErrorSafe
    mode=diagnosis_mode()

    # Real paths cost money and are public, so they are rate limited per client.
    if mode in ('agentcore','bedrock'):
        allowed,reason=model_guard.check(client_key(request))
        if not allowed:
            raise HTTPException(429,reason)

    if mode=='agentcore':
        try:
            return diagnose_runtime(obj,os.getenv('FLEETMEDIC_RUNTIME_ARN'),os.getenv('AWS_REGION','ap-southeast-2'))
        except RuntimeErrorSafe as e:
            raise HTTPException(503,str(e)) from e

    if mode=='bedrock':
        from engine.bedrock_direct import diagnose_bedrock
        try:
            return diagnose_bedrock(obj)
        except RuntimeErrorSafe as e:
            raise HTTPException(503,str(e)) from e

    if demo_mode_enabled():
        from engine.demo_diagnosis import demo_diagnosis
        try:
            return demo_diagnosis(obj)
        except RuntimeErrorSafe as e:
            raise HTTPException(400,str(e)) from e

    raise HTTPException(503,'No diagnosis path configured: set FLEETMEDIC_RUNTIME_ARN, FLEETMEDIC_BEDROCK_MODEL or FLEETMEDIC_DEMO_MODE')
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
