import copy,unittest
from workflow import start,propose,approve,execute,receipt,Denied
class WorkflowTests(unittest.TestCase):
 def setup_proposal(self): return propose(start())
 def test_success(self):
  s=execute(approve(self.setup_proposal(),now=100),now=101)
  self.assertEqual(s['incident']['state'],'RESOLVED'); self.assertTrue(s['approval']['used']); self.assertEqual(s['service']['revision'],'stable'); self.assertIn('sha256',receipt(s))
 def test_unapproved(self):
  with self.assertRaises(Denied): execute(self.setup_proposal())
 def test_expired(self):
  s=approve(self.setup_proposal(),now=100)
  with self.assertRaises(Denied): execute(s,now=401)
 def test_tampered(self):
  s=approve(self.setup_proposal(),now=100);s['proposal']['payload']['target']='other'
  with self.assertRaises(Denied): execute(s,now=101)
 def test_replay(self):
  s=execute(approve(self.setup_proposal(),now=100),now=101)
  with self.assertRaises(Denied): execute(s,now=102)
 def test_changed_service(self):
  s=approve(self.setup_proposal(),now=100);s['service']['revision']='other'
  with self.assertRaises(Denied): execute(s,now=101)
 def test_duplicate_proposal_denied(self):
  s=self.setup_proposal()
  with self.assertRaises(Denied): propose(s)
if __name__=='__main__': unittest.main()
