import io, json, unittest
from engine.runtime_client import diagnose_runtime, RuntimeErrorSafe
class FakeClient:
 def __init__(self,response): self.response=response; self.calls=[]
 def invoke_agent_runtime(self,**kwargs):
  self.calls.append(kwargs); return {'response':io.BytesIO(self.response)}
class TestRuntimeClient(unittest.TestCase):
 def setUp(self): self.i={'simulated':True,'evidence':[{'id':'a'}]}; self.arn='arn:aws:bedrock-agentcore:region:123:runtime/test'
 def test_success_and_payload(self):
  c=FakeClient(json.dumps({'diagnosis':'evidence a','advisory_only':True}).encode())
  result=diagnose_runtime(self.i,self.arn,client=c)
  self.assertTrue(result['simulated_evidence']); self.assertEqual(json.loads(c.calls[0]['payload'])['incident'],self.i)
 def test_real_data_denied_before_call(self):
  c=FakeClient(b'{}')
  with self.assertRaises(RuntimeErrorSafe): diagnose_runtime({'simulated':False},self.arn,client=c)
  self.assertEqual(c.calls,[])
 def test_malformed_response_fails_closed(self):
  with self.assertRaises(RuntimeErrorSafe): diagnose_runtime(self.i,self.arn,client=FakeClient(b'{oops'))
 def test_nonadvisory_rejected(self):
  with self.assertRaises(RuntimeErrorSafe): diagnose_runtime(self.i,self.arn,client=FakeClient(b'{"diagnosis":"ok","advisory_only":false}'))
 def test_oversized_rejected_before_call(self):
  c=FakeClient(b'{}')
  with self.assertRaises(RuntimeErrorSafe): diagnose_runtime({'simulated':True,'text':'x'*66000},self.arn,client=c)
  self.assertEqual(c.calls,[])
if __name__=='__main__': unittest.main()
