"""Experimental Lambda handler. Requires verified API Gateway JWT authorizer.
Not safe to deploy before all gates in SECURITY_REVIEW.md are met.
"""
import json,os,uuid
from workflow import start,propose,approve,execute,receipt,Denied
from store import Store,Missing,Conflict
from jobs import Jobs, Busy, JobMissing, QuotaExceeded
MAX_RESPONSE=262144

def response(code,body):
 return {'statusCode':code,'headers':{'content-type':'application/json','cache-control':'no-store'},'body':json.dumps(body)}

def subject(event):
 try:
  sub=event['requestContext']['authorizer']['jwt']['claims']['sub']
  return sub if isinstance(sub,str) and 0<len(sub)<=256 else None
 except (KeyError,TypeError): return None

def invoke_runtime(client,arn,incident):
 r=client.invoke_agent_runtime(agentRuntimeArn=arn,qualifier='DEFAULT',runtimeSessionId=str(uuid.uuid4()),contentType='application/json',accept='application/json',payload=json.dumps({'incident':incident}).encode())
 data=r['response'].read(MAX_RESPONSE+1)
 if len(data)>MAX_RESPONSE: raise ValueError('response too large')
 body=json.loads(data.decode('utf-8'))
 if not isinstance(body,dict) or body.get('advisory_only') is not True or not isinstance(body.get('diagnosis'),str): raise ValueError('unexpected response')
 return body['diagnosis']

def handle(event,client=None,store=None,jobs=None):
 if not isinstance(event,dict) or not subject(event): return response(401,{'error':'Authentication required'})
 actor=subject(event); route=event.get('routeKey','')
 if route=='GET /health': return response(200,{'status':'ok','mode':'synthetic','version':'prototype'})
 allowed={'POST /incident','GET /incident','POST /diagnosis','GET /diagnosis','POST /proposal','POST /approve','POST /execute','GET /receipt','POST /reset'}
 if route not in allowed:return response(404,{'error':'Not found'})
 if event.get('body') not in (None,'','{}'):return response(400,{'error':'Request body must be empty'})
 try:
  if store is None:
   table=os.getenv('FLEETMEDIC_TABLE','')
   if not table:return response(503,{'error':'Demo storage unavailable'})
   import boto3
   store=Store(boto3.client('dynamodb'),table)
  if route=='POST /incident':
   state=start();store.save(actor,state);return response(201,state)
  state,version=store.load(actor,include_expired=(route=='POST /reset'))
  if route=='POST /reset':
   store.delete(actor,version)
   return response(200,{'reset':True,'simulated':True})
  if route=='GET /incident':return response(200,state)
  if route=='GET /receipt':return response(200,receipt(state))
  if route in ('POST /diagnosis','GET /diagnosis'):
   if jobs is None:
    import boto3
    table=os.getenv('FLEETMEDIC_JOBS_TABLE','');queue=os.getenv('FLEETMEDIC_QUEUE_URL','')
    if not table or not queue:return response(503,{'error':'Diagnosis service unavailable'})
    jobs=Jobs(boto3.client('dynamodb'),table,boto3.client('sqs'),queue)
   if route=='POST /diagnosis':return response(202,jobs.start(actor,state['incident']))
   result=jobs.get(actor)
   if result.get('incident_id')!=state['incident']['id']:raise JobMissing()
   return response(200,result)
  if route=='POST /proposal':propose(state)
  elif route=='POST /approve':approve(state)
  elif route=='POST /execute':execute(state)
  store.save(actor,state,version)
  return response(200,state)
 except QuotaExceeded:return response(429,{'error':'Demo diagnosis limit reached'})
 except Busy:return response(409,{'error':'Diagnosis already in progress'})
 except JobMissing:return response(404,{'error':'No diagnosis found'})
 except Missing:return response(404,{'error':'No active demo incident'})
 except Conflict:return response(409,{'error':'State changed; refresh and retry'})
 except Denied:return response(403,{'error':'Action not permitted in current simulated state'})
 except Exception:return response(503,{'error':'Demo service temporarily unavailable'})

def lambda_handler(event,context):return handle(event)
