"""Synthetic, pure transition logic for a future hosted demo; no AWS mutations."""
import hashlib
import json
import time
import uuid

class Denied(Exception): pass

def _digest(p):
    return hashlib.sha256(json.dumps(p,sort_keys=True,separators=(',',':')).encode()).hexdigest()

def start():
    now=time.time()
    return {'version':0,'incident':{'id':'inc-'+uuid.uuid4().hex[:12],'resource':'checkout','state':'INVESTIGATING','started':now,'completed':None,'simulated':True,'evidence':[{'id':'deploy-1','type':'deployment','revision':'bad','previous':'stable'},{'id':'health-1','type':'health','error_rate':0.35}]+[{'id':f'alert-{n:02}','type':'alert','resource':'checkout'} for n in range(1,21)]},'service':{'revision':'bad','healthy':False},'proposal':None,'approval':None,'events':[{'event':'incident_created','timestamp':now}]}

def propose(state):
    if state['incident']['state']!='INVESTIGATING' or state['proposal'] is not None: raise Denied('Invalid state')
    p={'incident':state['incident']['id'],'resource':'checkout','action':'sim.rollback-release.v1','target':'stable','evidence':['deploy-1','health-1']}
    state['proposal']={'id':'prop-'+uuid.uuid4().hex[:12],'payload':p,'digest':_digest(p),'status':'WAITING_APPROVAL'}
    state['incident']['state']='WAITING_APPROVAL'; state['events'].append({'event':'proposal_created','timestamp':time.time(),'proposal':state['proposal']['id']})
    return state

def approve(state, now=None):
    p=state['proposal']; now=time.time() if now is None else now
    if not p or p['status']!='WAITING_APPROVAL' or state['incident']['state']!='WAITING_APPROVAL': raise Denied('Approval unavailable')
    # An in-product acknowledgement by the same authenticated judge is not real separation of duties.
    state['approval']={'digest':p['digest'],'expires':now+300,'used':False,'type':'simulated same-user acknowledgement'}
    p['status']='APPROVED';state['events'].append({'event':'demo_approved','timestamp':now,'proposal':p['id']})
    return state

def execute(state,now=None):
    now=time.time() if now is None else now; p=state.get('proposal');a=state.get('approval')
    if not p or not a or p['status']!='APPROVED' or a['used'] or a['expires']<now or a['digest']!=p['digest'] or _digest(p['payload'])!=p['digest']: raise Denied('Approval invalid')
    expected={'incident':state['incident']['id'],'resource':'checkout','action':'sim.rollback-release.v1','target':'stable','evidence':['deploy-1','health-1']}
    if p['payload']!=expected or state['incident']['state']!='WAITING_APPROVAL' or state['service']!={'revision':'bad','healthy':False}: raise Denied('Action or preconditions invalid')
    a['used']=True;state['service']={'revision':'stable','healthy':True};p['status']='RESOLVED';state['incident']['state']='RESOLVED';state['incident']['completed']=now
    state['events'].append({'event':'simulated_rollback_and_verification','timestamp':now,'proposal':p['id'],'passed':True})
    return state

def receipt(state):
    body={'format':'fleetmedic-hosted-simulation-receipt-v1','incident':state['incident'],'proposal':state['proposal'],'approval':state['approval'],'events':state['events'],'limitations':['Synthetic data and simulated actions','Same-user demo acknowledgement, not separation of duties','Checksum is not a digital signature']}
    return {'body':body,'sha256':_digest(body)}
