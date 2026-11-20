import unittest
from engine.core import Store,Denied
class CoreTests(unittest.TestCase):
 def setUp(self): self.s=Store(':memory:'); self.s.seed()
 def tearDown(self): self.s.db.close()
 def test_flow_and_isolation(self):
  i=self.s.trigger('tenant-a'); self.assertEqual(len([x for x in self.s.get_incident('tenant-a',i)['evidence'] if x['type']=='alert']),20)
  with self.assertRaises(Denied): self.s.get_incident('tenant-b',i)
  p=self.s.propose('tenant-a',i,'a-operator')['proposal_id']
  with self.assertRaises(Denied): self.s.execute('tenant-a',p)
  with self.assertRaises(Denied): self.s.approve('tenant-a',p,'a-operator')
  with self.assertRaises(Denied): self.s.approve('tenant-b',p,'b-operator')
  self.s.approve('tenant-a',p,'a-approver'); self.assertEqual(self.s.execute('tenant-a',p)['state'],'RESOLVED')
  with self.assertRaises(Denied): self.s.execute('tenant-a',p)
  self.assertEqual(self.s.service('tenant-b')['revision'],'stable')
 def test_stale_approval(self):
  i=self.s.trigger('tenant-a'); p=self.s.propose('tenant-a',i,'one')['proposal_id']; self.s.approve('tenant-a',p,'two')
  self.s.db.execute('UPDATE approval SET expires=0 WHERE tenant=? AND proposal=?',('tenant-a',p))
  with self.assertRaises(Denied): self.s.execute('tenant-a',p)
 def test_changed_target_denied(self):
  i=self.s.trigger('tenant-a'); p=self.s.propose('tenant-a',i,'one')['proposal_id']; self.s.approve('tenant-a',p,'two')
  self.s.db.execute('UPDATE service SET revision=? WHERE tenant=?',('other','tenant-a'))
  with self.assertRaises(Denied): self.s.execute('tenant-a',p)
if __name__=='__main__': unittest.main()
