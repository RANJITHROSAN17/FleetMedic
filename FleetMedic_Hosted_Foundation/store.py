"""Per-subject state storage. Requires conditional DynamoDB writes and verified subject.
Not integrated with handler; no authentication is performed by this module.
"""
import hashlib,json,time
class Conflict(Exception): pass
class Missing(Exception): pass

def key(subject):
 if not isinstance(subject,str) or not subject or len(subject)>256: raise ValueError('invalid verified subject')
 return 'subject#'+hashlib.sha256(subject.encode()).hexdigest()

class Store:
 def __init__(self,client,table,ttl_seconds=86400): self.client=client;self.table=table;self.ttl_seconds=ttl_seconds
 def load(self,subject,include_expired=False):
  r=self.client.get_item(TableName=self.table,Key={'pk':{'S':key(subject)}},ConsistentRead=True)
  if 'Item' not in r: raise Missing()
  item=r['Item']
  if not include_expired and int(item['expires']['N']) <= int(time.time()): raise Missing()
  return json.loads(item['payload']['S']),int(item['version']['N'])
 def save(self,subject,state,expected_version=None):
  version=0 if expected_version is None else expected_version+1
  payload=json.dumps(state,separators=(',',':'),allow_nan=False)
  if len(payload.encode())>100000: raise ValueError('state too large')
  kwargs={'TableName':self.table,'Item':{'pk':{'S':key(subject)},'payload':{'S':payload},'version':{'N':str(version)},'expires':{'N':str(int(time.time())+self.ttl_seconds)}}}
  if expected_version is None:
   kwargs['ConditionExpression']='attribute_not_exists(pk)'
  else:
   kwargs.update(ConditionExpression='#v = :v',ExpressionAttributeNames={'#v':'version'},ExpressionAttributeValues={':v':{'N':str(expected_version)}})
  try: self.client.put_item(**kwargs)
  except Exception as e:
   if getattr(e,'response',{}).get('Error',{}).get('Code')=='ConditionalCheckFailedException': raise Conflict() from e
   raise
  return version

 def delete(self,subject,expected_version):
  try:
   self.client.delete_item(TableName=self.table,Key={'pk':{'S':key(subject)}},ConditionExpression='#v = :v',ExpressionAttributeNames={'#v':'version'},ExpressionAttributeValues={':v':{'N':str(expected_version)}})
  except Exception as e:
   if getattr(e,'response',{}).get('Error',{}).get('Code')=='ConditionalCheckFailedException': raise Conflict() from e
   raise
