import io,json,os,unittest,copy
from unittest.mock import patch
from handler import handle
from store import Missing,Conflict
class Client:
 def __init__(self):self.calls=[]
 def invoke_agent_runtime(self,**kw):
  self.calls.append(kw);return {'response':io.BytesIO(json.dumps({'diagnosis':'deploy-1','advisory_only':True}).encode())}
class FakeStore:
 def __init__(self):self.items={}
 def load(self,subject,include_expired=False):
  if subject not in self.items:raise Missing()
  state,v=self.items[subject];return copy.deepcopy(state),v
 def save(self,subject,state,expected_version=None):
  if expected_version is None:
   if subject in self.items:raise Conflict()
   version=0
  else:
   if subject not in self.items or self.items[subject][1]!=expected_version:raise Conflict()
   version=expected_version+1
  self.items[subject]=(copy.deepcopy(state),version)
 def delete(self,subject,version):
  if subject not in self.items or self.items[subject][1]!=version:raise Conflict()
  del self.items[subject]
class FakeJobs:
 def start(self,subject,incident):self.incident=incident['id'];return {'job_id':'fake','status':'PENDING','simulated':True}
 def get(self,subject):return {'job_id':'fake','status':'COMPLETE','diagnosis':'deploy-1','incident_id':self.incident,'simulated':True}
class Tests(unittest.TestCase):
 def setUp(self):self.e={'routeKey':'POST /incident','requestContext':{'authorizer':{'jwt':{'claims':{'sub':'judge'}}}}};self.client=Client();self.store=FakeStore();self.jobs=FakeJobs()
 def call(self,route):self.e['routeKey']=route;return handle(self.e,self.client,self.store,self.jobs)
 def test_no_identity(self):self.assertEqual(handle({'routeKey':'POST /incident'},self.client,self.store)['statusCode'],401)
 def test_bad_body(self):self.e['body']='{"tenant":"other"}';self.assertEqual(self.call('POST /incident')['statusCode'],400)
 def test_workflow(self):
  self.assertEqual(self.call('POST /incident')['statusCode'],201)
  with patch.dict(os.environ,{'FLEETMEDIC_RUNTIME_ARN':'arn:aws:bedrock-agentcore:region:account:runtime/example'}):
   self.assertEqual(self.call('POST /diagnosis')['statusCode'],202)
   self.assertEqual(self.call('GET /diagnosis')['statusCode'],200)
  for r in ('POST /proposal','POST /approve','POST /execute','GET /receipt'):self.assertEqual(self.call(r)['statusCode'],200)
  self.assertEqual(json.loads(self.call('GET /incident')['body'])['incident']['state'],'RESOLVED')
 def test_isolation(self):
  self.call('POST /incident');self.e['requestContext']['authorizer']['jwt']['claims']['sub']='another'
  self.assertEqual(self.call('GET /incident')['statusCode'],404)
 def test_execute_before_approval(self):self.call('POST /incident');self.assertEqual(self.call('POST /execute')['statusCode'],403)
 def test_duplicate_incident(self):self.call('POST /incident');self.assertEqual(self.call('POST /incident')['statusCode'],409)
 def test_reset_is_per_user(self):
  self.call('POST /incident');self.e['requestContext']['authorizer']['jwt']['claims']['sub']='another';self.call('POST /incident')
  self.assertEqual(self.call('POST /reset')['statusCode'],200);self.assertEqual(self.call('GET /incident')['statusCode'],404)
  self.e['requestContext']['authorizer']['jwt']['claims']['sub']='judge';self.assertEqual(self.call('GET /incident')['statusCode'],200)
 def test_unknown_route(self):self.assertEqual(self.call('GET /unknown')['statusCode'],404)
if __name__=='__main__':unittest.main()
