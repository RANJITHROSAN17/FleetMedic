"""Experimental per-subject diagnosis jobs. Uses conditional DynamoDB writes.
Requires verified API Gateway identity and restricted queue/worker permissions.
"""
import json,time,uuid
from store import key
class Busy(Exception): pass
class QuotaExceeded(Exception): pass
class JobMissing(Exception): pass

def conditional(exc): return getattr(exc,'response',{}).get('Error',{}).get('Code')=='ConditionalCheckFailedException'
class Jobs:
 def __init__(self,db,table,queue,queue_url):self.db=db;self.table=table;self.queue=queue;self.queue_url=queue_url
 def consume_quota(self,sub):
  # Fixed lifetime cap per identity (TTL is cleanup only, not a cost cap).
  pk='quota#'+key(sub).split('#',1)[1]
  try:
   self.db.update_item(TableName=self.table,Key={'pk':{'S':pk}},UpdateExpression='SET #n = if_not_exists(#n, :zero) + :one, #exp = :expiry',ConditionExpression='attribute_not_exists(#n) OR #n < :limit',ExpressionAttributeNames={'#n':'request_count','#exp':'expires'},ExpressionAttributeValues={':zero':{'N':'0'},':one':{'N':'1'},':limit':{'N':'10'},':expiry':{'N':str(int(time.time())+120*86400)}})
  except Exception as exc:
   if conditional(exc):raise QuotaExceeded() from exc
   raise
 def start(self,sub,incident):
  self.consume_quota(sub)
  pk=key(sub);now=int(time.time());job=uuid.uuid4().hex
  item={'pk':{'S':pk},'job_id':{'S':job},'status':{'S':'PENDING'},'incident':{'S':json.dumps(incident,separators=(',',':'))},'incident_id':{'S':incident['id']},'expires':{'N':str(now+1800)}}
  try:self.db.put_item(TableName=self.table,Item=item,ConditionExpression='attribute_not_exists(pk) OR #s IN (:done, :failed) OR expires < :now',ExpressionAttributeNames={'#s':'status'},ExpressionAttributeValues={':done':{'S':'COMPLETE'},':failed':{'S':'FAILED'},':now':{'N':str(now)}})
  except Exception as exc:
   if conditional(exc):raise Busy() from exc
   raise
  try:self.queue.send_message(QueueUrl=self.queue_url,MessageBody=json.dumps({'pk':pk,'job_id':job}))
  except Exception:
   self.finish(pk,job,'FAILED',error='Unable to queue diagnosis',expected='PENDING')
   raise
  return {'job_id':job,'status':'PENDING','simulated':True}
 def get(self,sub):
  r=self.db.get_item(TableName=self.table,Key={'pk':{'S':key(sub)}},ConsistentRead=True)
  item=r.get('Item')
  if not item or int(item['expires']['N'])<=int(time.time()):raise JobMissing()
  out={'job_id':item['job_id']['S'],'status':item['status']['S'],'incident_id':item['incident_id']['S'],'simulated':True}
  if 'diagnosis' in item:out['diagnosis']=item['diagnosis']['S']
  if 'error' in item:out['error']=item['error']['S']
  return out
 def claim(self,pk,job):
  try:
   now=int(time.time())
   r=self.db.update_item(TableName=self.table,Key={'pk':{'S':pk}},UpdateExpression='SET #s = :running, lease_until = :lease',ConditionExpression='job_id = :job AND (#s = :pending OR (#s = :running AND lease_until < :now))',ExpressionAttributeNames={'#s':'status'},ExpressionAttributeValues={':running':{'S':'RUNNING'},':pending':{'S':'PENDING'},':job':{'S':job},':now':{'N':str(now)},':lease':{'N':str(now+300)}},ReturnValues='ALL_NEW')
   return json.loads(r['Attributes']['incident']['S'])
  except Exception as exc:
   if conditional(exc):return None
   raise
 def finish(self,pk,job,status,diagnosis=None,error=None,expected='RUNNING'):
  vals={':status':{'S':status},':expected':{'S':expected},':job':{'S':job},':result':{'S':diagnosis if diagnosis is not None else error or 'Diagnosis unavailable'}}
  names={'#s':'status','#result':'diagnosis' if diagnosis is not None else 'error'}
  try:self.db.update_item(TableName=self.table,Key={'pk':{'S':pk}},UpdateExpression='SET #s = :status, #result = :result',ConditionExpression='#s = :expected AND job_id = :job',ExpressionAttributeNames=names,ExpressionAttributeValues=vals)
  except Exception as exc:
   if not conditional(exc):raise
