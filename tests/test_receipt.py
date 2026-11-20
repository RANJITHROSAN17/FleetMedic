import copy
import unittest
from engine.core import Store, Denied
from engine.receipt import export_receipt, verify_receipt

class ReceiptTests(unittest.TestCase):
 def setUp(self):
  self.s=Store(':memory:'); self.s.seed(); self.i=self.s.trigger('tenant-a')
  p=self.s.propose('tenant-a',self.i,'a-operator')['proposal_id']
  self.s.approve('tenant-a',p,'a-approver'); self.s.execute('tenant-a',p)
 def tearDown(self): self.s.db.close()
 def test_receipt_is_verifiable(self):
  r=export_receipt(self.s,'tenant-a',self.i)
  self.assertTrue(verify_receipt(r)); self.assertEqual(r['body']['incident']['state'],'RESOLVED')
  self.assertEqual(len(r['body']['approvals']),1)
  self.assertTrue(any(e['event']=='verification' for e in r['body']['events']))
 def test_tamper_is_detected(self):
  r=export_receipt(self.s,'tenant-a',self.i); r['body']['incident']['state']='FORGED'
  self.assertFalse(verify_receipt(r))
 def test_cross_tenant_denied(self):
  with self.assertRaises(Denied): export_receipt(self.s,'tenant-b',self.i)
 def test_checksum_is_not_authenticity(self):
  r=export_receipt(self.s,'tenant-a',self.i); forged=copy.deepcopy(r); forged['body']['incident']['state']='FORGED'
  # An attacker can recompute an unkeyed hash. The checksum alone doesn't prove authorship.
  import json,hashlib
  forged['sha256']=hashlib.sha256(json.dumps(forged['body'],sort_keys=True,separators=(',',':'),ensure_ascii=False).encode()).hexdigest()
  self.assertTrue(verify_receipt(forged))
if __name__=='__main__': unittest.main()
