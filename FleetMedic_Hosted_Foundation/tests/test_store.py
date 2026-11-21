import unittest
from store import Store,Missing,Conflict
class Conditional(Exception):
 def __init__(self):self.response={'Error':{'Code':'ConditionalCheckFailedException'}}
class Fake:
 def __init__(self):self.items={}
 def get_item(self,TableName,Key,ConsistentRead):
  item=self.items.get(Key['pk']['S']);return {'Item':item} if item else {}
 def put_item(self,**kwargs):
  item=kwargs['Item'];k=item['pk']['S'];old=self.items.get(k)
  if kwargs['ConditionExpression']=='attribute_not_exists(pk)' and old:raise Conditional()
  if kwargs['ConditionExpression']=='#v = :v' and (not old or old['version']!=kwargs['ExpressionAttributeValues'][':v']):raise Conditional()
  self.items[k]=item
 def delete_item(self,**kwargs):
  k=kwargs['Key']['pk']['S']; old=self.items.get(k)
  if not old or old['version']!=kwargs['ExpressionAttributeValues'][':v']:raise Conditional()
  del self.items[k]
class Tests(unittest.TestCase):
 def setUp(self):self.store=Store(Fake(),'demo')
 def test_subject_isolation(self):
  self.store.save('one',{'value':'one'})
  with self.assertRaises(Missing):self.store.load('two')
 def test_stale_update_fails(self):
  self.store.save('one',{'value':0});self.store.save('one',{'value':1},0)
  with self.assertRaises(Conflict):self.store.save('one',{'value':2},0)
  self.assertEqual(self.store.load('one')[0]['value'],1)
 def test_create_conflict(self):
  self.store.save('one',{})
  with self.assertRaises(Conflict):self.store.save('one',{})
 def test_delete_checks_version(self):
  self.store.save('one',{'value':0});self.store.save('one',{'value':1},0)
  with self.assertRaises(Conflict):self.store.delete('one',0)
  self.store.delete('one',1)
  with self.assertRaises(Missing):self.store.load('one')
 def test_expired_not_returned(self):
  self.store.ttl_seconds=-1;self.store.save('one',{})
  with self.assertRaises(Missing):self.store.load('one')
  _,version=self.store.load('one',include_expired=True);self.store.delete('one',version)
  self.store.ttl_seconds=86400;self.store.save('one',{})
if __name__=='__main__':unittest.main()
