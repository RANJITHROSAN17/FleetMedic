import json,time,unittest
from jobs import Jobs,Busy,JobMissing,QuotaExceeded
class Conditional(Exception):
 def __init__(self):self.response={'Error':{'Code':'ConditionalCheckFailedException'}}
class DB:
 def __init__(self):self.items={}
 def put_item(self,**k):
  item=k['Item'];pk=item['pk']['S'];old=self.items.get(pk)
  if old and old['status']['S'] not in ('COMPLETE','FAILED') and int(old['expires']['N'])>=int(time.time()):raise Conditional()
  self.items[pk]=item
 def get_item(self,**k):
  item=self.items.get(k['Key']['pk']['S']);return {'Item':item} if item else {}
 def update_item(self,**k):
  pk=k['Key']['pk']['S'];item=self.items.get(pk);v=k['ExpressionAttributeValues']
  if '#n' in k.get('ExpressionAttributeNames',{}):
   count=int(item['request_count']['N']) if item else 0
   if count>=10:raise Conditional()
   self.items[pk]={'pk':{'S':pk},'request_count':{'N':str(count+1)},'expires':v[':expiry']};return {}
  if not item or item['job_id']!=v[':job']:raise Conditional()
  if 'ALL_NEW'==k.get('ReturnValues'):
   if item['status']['S']!='PENDING':raise Conditional()
   item['status']=v[':running'];return {'Attributes':item}
  if item['status']!=v[':expected']:raise Conditional()
  item['status']=v[':status'];item[k['ExpressionAttributeNames']['#result']]=v[':result'];return {}
class Queue:
 def __init__(self,fail=False):self.messages=[];self.fail=fail
 def send_message(self,**kw):
  if self.fail:raise RuntimeError('unavailable')
  self.messages.append(json.loads(kw['MessageBody']))
class Tests(unittest.TestCase):
 def setUp(self):self.db=DB();self.q=Queue();self.jobs=Jobs(self.db,'jobs',self.q,'url');self.inc={'id':'inc-example','simulated':True}
 def test_new_job_and_cross_subject_isolation(self):
  result=self.jobs.start('a',self.inc);self.assertEqual(result['status'],'PENDING');self.assertEqual(self.jobs.get('a')['incident_id'],'inc-example')
  with self.assertRaises(JobMissing):self.jobs.get('b')
 def test_duplicate_request_denied(self):
  self.jobs.start('a',self.inc)
  with self.assertRaises(Busy):self.jobs.start('a',self.inc)
 def test_complete_allows_new_job(self):
  self.jobs.start('a',self.inc);m=self.q.messages[0];self.assertEqual(self.jobs.claim(m['pk'],m['job_id']),self.inc);self.jobs.finish(m['pk'],m['job_id'],'COMPLETE',diagnosis='deploy-1');self.assertEqual(self.jobs.get('a')['diagnosis'],'deploy-1');self.jobs.start('a',self.inc)
 def test_queue_failure_marked_failed(self):
  self.q.fail=True
  with self.assertRaises(RuntimeError):self.jobs.start('a',self.inc)
  self.assertEqual(self.jobs.get('a')['status'],'FAILED')
 def test_per_user_quota(self):
  for _ in range(10):self.jobs.consume_quota('a')
  with self.assertRaises(QuotaExceeded):self.jobs.consume_quota('a')
  self.jobs.consume_quota('b')
 def test_wrong_job_cannot_claim(self):
  self.jobs.start('a',self.inc);m=self.q.messages[0];self.assertIsNone(self.jobs.claim(m['pk'],'x'*32))
if __name__=='__main__':unittest.main()
