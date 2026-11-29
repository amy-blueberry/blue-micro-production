"""Explicit research reminders. Never collects sources or starts paid work."""
import datetime as dt
import json
import uuid
from . import scorecards
from .core import Invalid, parse_time, text

SCHEMA='''
CREATE TABLE IF NOT EXISTS research_followups(
 id TEXT PRIMARY KEY,candidate_id TEXT NOT NULL REFERENCES candidates(id) ON DELETE CASCADE,
 finding_id TEXT NOT NULL REFERENCES finding_versions(id) ON DELETE CASCADE,
 owner TEXT NOT NULL,due_date TEXT NOT NULL,question TEXT NOT NULL,
 status TEXT NOT NULL CHECK(status IN ('OPEN','DONE','CANCELLED')),
 outcome TEXT NOT NULL,revision INTEGER NOT NULL,created_at TEXT NOT NULL,updated_at TEXT NOT NULL);
CREATE UNIQUE INDEX IF NOT EXISTS research_followups_one_open ON research_followups(candidate_id) WHERE status='OPEN';
CREATE TABLE IF NOT EXISTS research_followup_events(
 id TEXT PRIMARY KEY,followup_id TEXT NOT NULL REFERENCES research_followups(id) ON DELETE CASCADE,
 request_id TEXT NOT NULL UNIQUE,actor TEXT NOT NULL,created_at TEXT NOT NULL,request TEXT NOT NULL,payload TEXT NOT NULL);
'''

def initialize(store):
    scorecards.initialize(store)
    store.db.executescript(SCHEMA)
    with store.db:
        store.db.execute("INSERT OR IGNORE INTO meta VALUES ('research_followups_schema','1')")
        if store.db.execute("SELECT value FROM meta WHERE key='research_followups_schema'").fetchone()[0]!='1':
            raise Invalid('Unsupported research follow-up schema.')

def brief(store,fid):
    row=store.db.execute('SELECT * FROM finding_versions WHERE id=?',(fid,)).fetchone()
    if not row:raise Invalid('The brief expired or was removed. Open a retained brief.')
    candidate=store.get(row['candidate_id'])
    if candidate['dataset']!='live':raise Invalid('Follow-ups are for live research briefs.')
    group=scorecards.group(store,fid)
    if not group or len(scorecards.submissions(store,group['id']))<group['required']:
        raise Invalid('Finish all required reviews before scheduling a follow-up.')
    expiry=min(parse_time(row['created_at']),parse_time(candidate['latest']['observed_at']))+dt.timedelta(days=29)
    return row,candidate,expiry

def owners(store,actor):
    rows=store.db.execute('SELECT email FROM review_roster WHERE active=1').fetchall() if store.db.execute("SELECT 1 FROM sqlite_master WHERE name='review_roster'").fetchone() else []
    return sorted({actor,*[r[0] for r in rows]})

def decorate(store,row,history=False):
    r=dict(row);f=store.db.execute('SELECT version,created_at FROM finding_versions WHERE id=?',(r['finding_id'],)).fetchone()
    candidate=store.get(r['candidate_id']);latest=store.db.execute('SELECT id,version FROM finding_versions WHERE candidate_id=? ORDER BY version DESC LIMIT 1',(r['candidate_id'],)).fetchone()
    expiry=min(parse_time(f['created_at']),parse_time(candidate['latest']['observed_at']))+dt.timedelta(days=29)
    r.update(title=candidate['latest']['title'],brief_version=f['version'],latest_finding_id=latest['id'],latest_version=latest['version'],
        due=r['status']=='OPEN' and r['due_date']<=store.clock()[:10],expires_at=expiry.isoformat())
    if history:r['history']=[dict(actor=e['actor'],created_at=e['created_at'],**json.loads(e['payload'])) for e in store.db.execute('SELECT * FROM research_followup_events WHERE followup_id=? ORDER BY rowid DESC',(r['id'],))]
    return r

def context(store,fid,actor):
    initialize(store);f,c,expiry=brief(store,fid)
    current=store.db.execute("SELECT * FROM research_followups WHERE candidate_id=? AND status='OPEN'",(f['candidate_id'],)).fetchone()
    if current:expiry=parse_time(decorate(store,current)['expires_at'])
    last_date=(expiry.date()-dt.timedelta(days=1)).isoformat()
    return dict(identity=actor,owners=owners(store,actor),finding_id=fid,title=c['latest']['title'],brief_version=f['version'],
        today=store.clock()[:10],last_date=last_date,expires_at=expiry.isoformat(),
        suggested_date=min((parse_time(store.clock()).date()+dt.timedelta(days=14)).isoformat(),last_date),
        existing=decorate(store,current,True) if current else None)

def listing(store,actor):
    initialize(store)
    return dict(identity=actor,today=store.clock()[:10],owners=owners(store,actor),items=[decorate(store,r) for r in store.db.execute(
        "SELECT * FROM research_followups ORDER BY CASE status WHEN 'OPEN' THEN 0 ELSE 1 END,due_date,id")])

def detail(store,rid,actor):
    initialize(store);r=store.db.execute('SELECT * FROM research_followups WHERE id=?',(rid,)).fetchone()
    if not r:raise Invalid('Follow-up expired or was removed.')
    result=context(store,r['finding_id'],actor);result['item']=decorate(store,r,True)
    return result

def save(store,actor,value):
    initialize(store);request=text(value.get('request_id'),'Request ID',100)
    request_body=json.dumps(value,sort_keys=True)
    with store.db:
        store.db.execute('BEGIN IMMEDIATE')
        previous=store.db.execute('SELECT * FROM research_followup_events WHERE request_id=?',(request,)).fetchone()
        if previous:
            if previous['actor']!=actor or previous['request']!=request_body:raise Invalid('This request ID was already used for a different change.')
            return dict(id=previous['followup_id'],saved=True)
        operation=value.get('operation')
        if operation not in ('save','complete','cancel','reopen'):raise Invalid('Choose a follow-up action.')
        rid=value.get('id');row=store.db.execute('SELECT * FROM research_followups WHERE id=?',(rid,)).fetchone() if rid else None
        if rid and not row:raise Invalid('Follow-up expired or was removed.')
        if row:
            if type(value.get('revision')) is not int or value['revision']!=row['revision']:raise Invalid('A teammate changed this follow-up. Reload it before saving.')
            if operation=='reopen' and row['status']=='OPEN':raise Invalid('This follow-up is already open.')
            if operation!='reopen' and row['status']!='OPEN':raise Invalid('This follow-up is closed. Reopen it to plan another check.')
        elif operation!='save':raise Invalid('Save a follow-up before closing it.')
        f,c,expiry=brief(store,row['finding_id'] if row else value.get('finding_id'))
        result=dict(row) if row else dict(id=uuid.uuid4().hex,candidate_id=f['candidate_id'],finding_id=f['id'],revision=0,created_at=store.clock())
        if operation in ('save','reopen'):
            owner=text(value.get('owner'),'Follow-up owner',100).casefold()
            if owner not in owners(store,actor) and (not row or owner!=row['owner']):raise Invalid('Choose yourself or an active person from the team roster.')
            due=text(value.get('due_date'),'Recheck date',10)
            try:parsed=dt.date.fromisoformat(due)
            except ValueError:raise Invalid('Choose a valid recheck date.')
            if parsed.isoformat()!=due or due<store.clock()[:10] or parsed>=expiry.date():raise Invalid('Choose today or a later date before the linked evidence expires.')
            conflict=store.db.execute("SELECT id FROM research_followups WHERE candidate_id=? AND status='OPEN' AND id!=?",(f['candidate_id'],result['id'])).fetchone()
            if conflict:raise Invalid('This title already has an open follow-up. Open it from Team & reports.')
            result.update(owner=owner,due_date=due,question=text(value.get('question'),'What evidence should change?',2000),status='OPEN',outcome='')
        else:
            result.update(status='DONE' if operation=='complete' else 'CANCELLED',outcome=text(value.get('outcome'),'Outcome or cancellation reason',2000))
        reason=text(value.get('reason'),'Reason for this change',1000) if row else 'Follow-up scheduled after completed reviews.'
        result.update(revision=result['revision']+1,updated_at=store.clock())
        if row:
            store.db.execute('UPDATE research_followups SET owner=?,due_date=?,question=?,status=?,outcome=?,revision=?,updated_at=? WHERE id=?',tuple(result[k] for k in ('owner','due_date','question','status','outcome','revision','updated_at','id')))
        else:
            store.db.execute('INSERT INTO research_followups VALUES (?,?,?,?,?,?,?,?,?,?,?)',tuple(result[k] for k in ('id','candidate_id','finding_id','owner','due_date','question','status','outcome','revision','created_at','updated_at')))
        store.db.execute('INSERT INTO research_followup_events VALUES (?,?,?,?,?,?,?)',(uuid.uuid4().hex,result['id'],request,actor,store.clock(),request_body,json.dumps(dict(operation=operation,reason=reason,snapshot=result))))
    return dict(id=result['id'],saved=True)
