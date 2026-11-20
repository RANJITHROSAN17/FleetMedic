"""Export local simulator evidence with an integrity checksum, not an authenticity signature."""
import hashlib
import hmac
import json
from engine.core import Denied

def _digest(data):
    return hashlib.sha256(json.dumps(data,sort_keys=True,separators=(',',':'),ensure_ascii=False).encode('utf-8')).hexdigest()

def export_receipt(store, tenant, incident_id):
    incident=store.get_incident(tenant,incident_id)
    proposals=store.db.execute('SELECT id,resource,action,target,digest,status FROM proposal WHERE tenant=? AND incident=? ORDER BY id',(tenant,incident_id)).fetchall()
    approvals=[]
    for proposal in proposals:
        row=store.db.execute('SELECT approver,expires,used FROM approval WHERE tenant=? AND proposal=?',(tenant,proposal[0])).fetchone()
        if row:
            approvals.append({'proposal_id':proposal[0],'approver':row[0],'expires':row[1],'used':bool(row[2])})
    # Filter tenant first, and include only events tied to this incident or its proposal IDs.
    ids={p[0] for p in proposals}
    events=[]
    for ts,event,detail in store.db.execute('SELECT ts,event,detail FROM audit WHERE tenant=? ORDER BY id',(tenant,)):
        data=json.loads(detail)
        if data.get('incident')==incident_id or data.get('proposal') in ids:
            events.append({'timestamp':ts,'event':event,'detail':data})
    body={'format':'fleetmedic-simulation-receipt-v1','tenant':tenant,'incident':incident,
          'proposals':[dict(zip(('id','resource','action','target','digest','status'),p)) for p in proposals],
          'approvals':approvals,'events':events,'limitations':['synthetic data','demo actors are not authenticated','checksum is not a digital signature']}
    return {'body':body,'sha256':_digest(body)}

def verify_receipt(receipt):
    if not isinstance(receipt,dict) or set(receipt)!= {'body','sha256'} or not isinstance(receipt['sha256'],str): return False
    try: return hmac.compare_digest(_digest(receipt['body']),receipt['sha256'])
    except (TypeError,ValueError): return False
