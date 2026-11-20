import unittest
from scripts.safety_lab import NAMES, run
class SafetyLabTests(unittest.TestCase):
 def test_scenarios(self):
  report=run(2)
  self.assertEqual(report['total'],len(NAMES)*2)
  self.assertEqual(report['passed'],report['total'],report['results'])
 def test_report_disclaims_authentication(self):
  self.assertTrue(any('authentication' in x for x in run()['limitations']))
if __name__=='__main__': unittest.main()
