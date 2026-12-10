"""Simulator-only incident engine. No AWS mutation calls are implemented."""
import hashlib
import json
import sqlite3
import time
import uuid

class Denied(Exception):
    pass

class Store:
    def __init__(self, path='fleetmedic.db'):
        self.db = sqlite3.connect(path, check_same_thread=False, isolation_level=None)
        self.db.execute('PRAGMA foreign_keys=ON')
        self.db.execute('PRAGMA busy_timeout=5000')
        self.db.executescript('''
        CREATE TABLE IF NOT EXISTS service (tenant TEXT NOT NULL, resource TEXT NOT NULL, revision TEXT NOT NULL, healthy INTEGER NOT NULL, PRIMARY KEY(tenant,resource));
        CREATE TABLE IF NOT EXISTS incident (tenant TEXT NOT NULL, id TEXT NOT NULL, resource TEXT NOT NULL, state TEXT NOT NULL, started REAL NOT NULL, completed REAL, evidence TEXT NOT NULL, PRIMARY KEY(tenant,id));
        CREATE TABLE IF NOT EXISTS proposal (tenant TEXT NOT NULL, id TEXT NOT NULL, incident TEXT NOT NULL, resource TEXT NOT NULL, action TEXT NOT NULL, target TEXT NOT NULL, digest TEXT NOT NULL, status TEXT NOT NULL, requester TEXT NOT NULL, PRIMARY KEY(tenant,id));
        CREATE TABLE IF NOT EXISTS approval (tenant TEXT NOT NULL, proposal TEXT NOT NULL, digest TEXT NOT NULL, approver TEXT NOT NULL, expires REAL NOT NULL, used INTEGER NOT NULL DEFAULT 0, PRIMARY KEY(tenant,proposal));
        CREATE TABLE IF NOT EXISTS audit (id INTEGER PRIMARY KEY AUTOINCREMENT, tenant TEXT NOT NULL, ts REAL NOT NULL, event TEXT NOT NULL, detail TEXT NOT NULL);
        ''')

    def audit(self, tenant, event, detail):
        self.db.execute('INSERT INTO audit(tenant,ts,event,detail) VALUES(?,?,?,?)', (tenant,time.time(),event,json.dumps(detail)))

    def seed(self):
        self.db.execute('BEGIN IMMEDIATE')
        try:
            for table in ('approval','proposal','incident','service','audit'):
                self.db.execute(f'DELETE FROM {table}')
            for tenant in ('tenant-a','tenant-b'):
                self.db.execute('INSERT INTO service VALUES(?,?,?,?)',(tenant,'checkout','stable',1))
                self.audit(tenant,'seeded',{'mode':'SIMULATED'})
            self.db.execute('COMMIT')
        except BaseException:
            self.db.execute('ROLLBACK'); raise

    def trigger(self, tenant):
        self.db.execute('BEGIN IMMEDIATE')
        try:
            svc=self.db.execute('SELECT revision,healthy FROM service WHERE tenant=? AND resource=?',(tenant,'checkout')).fetchone()
            if not svc or svc != ('stable',1): raise Denied('Tenant unavailable or service not ready; reset required')
            incident='inc-'+uuid.uuid4().hex[:12]; start=time.time()
            evidence=[{'id':'deploy-1','type':'deployment','revision':'bad','previous':'stable'}, {'id':'health-1','type':'health','error_rate':0.35}, *[{'id':f'alert-{i:02}','type':'alert','resource':'checkout'} for i in range(1,21)]]
            self.db.execute('UPDATE service SET revision=?,healthy=? WHERE tenant=? AND resource=?',('bad',0,tenant,'checkout'))
            self.db.execute('INSERT INTO incident VALUES(?,?,?,?,?,?,?)',(tenant,incident,'checkout','INVESTIGATING',start,None,json.dumps(evidence)))
            self.audit(tenant,'incident_created',{'incident':incident,'alerts':20,'correlation':'same tenant/resource and seed time'})
            self.db.execute('COMMIT'); return incident
        except BaseException:
            self.db.execute('ROLLBACK'); raise

    def incident_exists(self, incident):
        """True if the incident exists for ANY tenant.

        Used only to distinguish 'you may not see this' (authorization) from
        'this demo data was reset' (staleness). Never exposed as data.
        """
        return self.db.execute('SELECT 1 FROM incident WHERE id=? LIMIT 1',(incident,)).fetchone() is not None

    def get_incident(self, tenant, incident):
        row=self.db.execute('SELECT resource,state,started,completed,evidence FROM incident WHERE tenant=? AND id=?',(tenant,incident)).fetchone()
        if not row: raise Denied('Not found or not authorized')
        return {'id':incident,'resource':row[0],'state':row[1],'started':row[2],'completed':row[3],'evidence':json.loads(row[4]),'simulated':True}

    def propose(self, tenant, incident, actor):
        self.db.execute('BEGIN IMMEDIATE')
        try:
            obj=self.get_incident(tenant,incident)
            if obj['state'] != 'INVESTIGATING': raise Denied('Invalid state')
            payload={'tenant':tenant,'incident':incident,'resource':obj['resource'],'action':'sim.rollback-release.v1','target':'stable','evidence':['deploy-1','health-1']}
            digest=hashlib.sha256(json.dumps(payload,sort_keys=True,separators=(',',':')).encode()).hexdigest()
            pid='prop-'+uuid.uuid4().hex[:12]
            self.db.execute('INSERT INTO proposal VALUES(?,?,?,?,?,?,?,?,?)',(tenant,pid,incident,obj['resource'],payload['action'],payload['target'],digest,'WAITING_APPROVAL',actor))
            self.db.execute('UPDATE incident SET state=? WHERE tenant=? AND id=?',('WAITING_APPROVAL',tenant,incident))
            self.audit(tenant,'proposal_created',{'proposal':pid,'digest':digest})
            self.db.execute('COMMIT'); return {'proposal_id':pid,'hash':digest,'action':payload['action'],'status':'WAITING_APPROVAL'}
        except BaseException:
            self.db.execute('ROLLBACK'); raise

    def approve(self, tenant, proposal, actor):
        self.db.execute('BEGIN IMMEDIATE')
        try:
            p=self.db.execute('SELECT digest,status,requester FROM proposal WHERE tenant=? AND id=?',(tenant,proposal)).fetchone()
            if not p or p[1]!='WAITING_APPROVAL' or p[2]==actor: raise Denied('Approval unavailable or separation of duties violated')
            self.db.execute('INSERT INTO approval VALUES(?,?,?,?,?,0)',(tenant,proposal,p[0],actor,time.time()+300))
            self.db.execute('UPDATE proposal SET status=? WHERE tenant=? AND id=?',('APPROVED',tenant,proposal))
            self.audit(tenant,'approved',{'proposal':proposal,'actor':actor})
            self.db.execute('COMMIT')
        except BaseException:
            self.db.execute('ROLLBACK'); raise

    def execute(self, tenant, proposal):
        self.db.execute('BEGIN IMMEDIATE')
        try:
            p=self.db.execute('SELECT incident,resource,action,target,digest,status FROM proposal WHERE tenant=? AND id=?',(tenant,proposal)).fetchone()
            a=self.db.execute('SELECT digest,expires,used FROM approval WHERE tenant=? AND proposal=?',(tenant,proposal)).fetchone()
            if not p or not a or p[5]!='APPROVED' or a[0]!=p[4] or a[1]<time.time() or a[2]: raise Denied('Not authorized or approval invalid')
            payload={'tenant':tenant,'incident':p[0],'resource':p[1],'action':p[2],'target':p[3],'evidence':['deploy-1','health-1']}
            actual_digest=hashlib.sha256(json.dumps(payload,sort_keys=True,separators=(',',':')).encode()).hexdigest()
            if p[2]!='sim.rollback-release.v1' or p[3]!='stable' or p[1]!='checkout' or actual_digest!=p[4]: raise Denied('Action denied or proposal modified')
            obj=self.get_incident(tenant,p[0]); svc=self.db.execute('SELECT revision,healthy FROM service WHERE tenant=? AND resource=?',(tenant,p[1])).fetchone()
            if obj['state']!='WAITING_APPROVAL' or svc!=('bad',0): raise Denied('Preconditions changed')
            self.db.execute('UPDATE approval SET used=1 WHERE tenant=? AND proposal=?',(tenant,proposal))
            self.db.execute('UPDATE proposal SET status=? WHERE tenant=? AND id=?',('EXECUTING',tenant,proposal))
            self.db.execute('UPDATE service SET revision=?,healthy=? WHERE tenant=? AND resource=?',('stable',1,tenant,p[1]))
            self.db.execute('UPDATE incident SET state=? WHERE tenant=? AND id=?',('VERIFYING',tenant,p[0]))
            self.audit(tenant,'simulated_rollback',{'proposal':proposal,'resource':p[1]})
            self.db.execute('COMMIT')
        except BaseException:
            self.db.execute('ROLLBACK'); raise
        # Independent deterministic check of simulator state, not model output.
        actual=self.db.execute('SELECT revision,healthy FROM service WHERE tenant=? AND resource=?',(tenant,p[1])).fetchone()
        success=actual==('stable',1); state='RESOLVED' if success else 'ESCALATED'
        self.db.execute('BEGIN IMMEDIATE')
        try:
            self.db.execute('UPDATE incident SET state=?,completed=? WHERE tenant=? AND id=?',(state,time.time() if success else None,tenant,p[0]))
            self.db.execute('UPDATE proposal SET status=? WHERE tenant=? AND id=?',(state,tenant,proposal))
            self.audit(tenant,'verification',{'incident':p[0],'proposal':proposal,'passed':success,'simulated':True})
            self.db.execute('COMMIT')
        except BaseException:
            self.db.execute('ROLLBACK'); raise
        return {'state':state,'simulated':True}

    def service(self,tenant):
        row=self.db.execute('SELECT revision,healthy FROM service WHERE tenant=? AND resource=?',(tenant,'checkout')).fetchone()
        if not row: raise Denied('Not found or not authorized')
        return {'resource':'checkout','revision':row[0],'healthy':bool(row[1]),'simulated':True}
