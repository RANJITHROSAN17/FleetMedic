import io,json,unittest
from worker import process
class Jobs:
 def __init__(self,incident=None):self.incident=incident;self.finished=[]
 def claim(self,pk,job):return self.incident
 def finish(self,*args,**kwargs):self.finished.append((args,kwargs))
class Runtime:
 def invoke_agent_runtime(self,**kw):return {'response':io.BytesIO(b'{"diagnosis":"deploy-1","advisory_only":true}')}
class BadRuntime:
 def invoke_agent_runtime(self,**kw):raise Exception('sensitive error')
def record():return {'messageId':'m','body':json.dumps({'pk':'subject#abc','job_id':'a'*32})}
class Tests(unittest.TestCase):
 def test_success(self):
  j=Jobs({'simulated':True});r=process([record()],j,Runtime(),'arn:example');self.assertEqual(r['batchItemFailures'],[]);self.assertEqual(j.finished[0][0][2],'COMPLETE')
 def test_failure_redacts_details(self):
  j=Jobs({'simulated':True});r=process([record()],j,BadRuntime(),'arn:example');self.assertEqual(r['batchItemFailures'],[]);self.assertNotIn('sensitive',str(j.finished))
 def test_duplicate_not_invoked(self):
  j=Jobs();self.assertEqual(process([record()],j,BadRuntime(),'arn:example')['batchItemFailures'],[]);self.assertEqual(j.finished,[])
 def test_bad_message_retried(self):
  self.assertEqual(process([{'messageId':'m','body':'bad'}],Jobs(),Runtime(),'arn:example')['batchItemFailures'],[{'itemIdentifier':'m'}])
if __name__=='__main__':unittest.main()
