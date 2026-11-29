"""Attributed, reversible spending decisions for retained title evidence."""
import json
import uuid
from .core import Invalid, text

SCHEMA='''
CREATE TABLE IF NOT EXISTS research_eligibility(
 candidate_id TEXT PRIMARY KEY REFERENCES candidates(id) ON DELETE CASCADE,
 observation_id TEXT NOT NULL REFERENCES observations(id) ON DELETE CASCADE,
 revision INTEGER NOT NULL,status TEXT NOT NULL,reason TEXT NOT NULL,actor TEXT NOT NULL,updated_at TEXT NOT NULL);
CREATE TABLE IF NOT EXISTS research_eligibility_events(
 id TEXT PRIMARY KEY,candidate_id TEXT NOT NULL REFERENCES candidates(id) ON DELETE CASCADE,
 observation_id TEXT NOT NULL REFERENCES observations(id) ON DELETE CASCADE,
 status TEXT NOT NULL,reason TEXT NOT NULL,actor TEXT NOT NULL,created_at TEXT NOT NULL,review_context TEXT NOT NULL);
'''

def initialize(store):
    store.db.executescript(SCHEMA)
    with store.db:
        store.db.execute("INSERT OR IGNORE INTO meta VALUES ('research_eligibility_schema','1')")
        if store.db.execute("SELECT value FROM meta WHERE key='research_eligibility_schema'").fetchone()[0]!='1':raise Invalid('Unsupported research eligibility schema.')

def exists(store):return bool(store.db.execute("SELECT 1 FROM sqlite_master WHERE name='research_eligibility'").fetchone())

def status(store,cid):
    if not exists(store):return None
    row=store.db.execute('SELECT * FROM research_eligibility WHERE candidate_id=?',(cid,)).fetchone()
    return dict(row) if row else None

def summary(store):
    if not exists(store):return []
    # Reasons remain in the explicit context endpoint; no peer comments in app state.
    return [dict(candidate_id=r['candidate_id'],status=r['status'],revision=r['revision'],updated_at=r['updated_at']) for r in store.db.execute('SELECT * FROM research_eligibility')]

def guard(store,cid):
    row=status(store,cid)
    if row and row['status']=='HOLD':raise Invalid('Paid research is paused for this title. Open Research spending in the title workspace to review or change the decision. No request started.')

def running(store):
    for table in ('research_runs','exp_batches'):
        if store.db.execute('SELECT 1 FROM sqlite_master WHERE name=?',(table,)).fetchone() and store.db.execute('SELECT 1 FROM '+table+" WHERE status='RUNNING'").fetchone():return True
    return False

def review_state(store,cid):
    from . import scorecards
    if store.db.execute("SELECT 1 FROM sqlite_master WHERE name='sc_groups'").fetchone() and store.db.execute('SELECT 1 FROM sc_groups g JOIN finding_versions f ON f.id=g.finding_id WHERE f.candidate_id=? AND (SELECT count(*) FROM sc_submissions s WHERE s.group_id=g.id)<g.required',(cid,)).fetchone():
        raise Invalid('Complete the assigned scorecard reviews before changing research spending. Independent answers stay private until reviews finish.')
    row=store.db.execute('SELECT id,version FROM finding_versions WHERE candidate_id=? ORDER BY version DESC LIMIT 1',(cid,)).fetchone() if store.db.execute("SELECT 1 FROM sqlite_master WHERE name='finding_versions'").fetchone() else None
    if not row:return dict(finding_id=None,brief_version=None,reviewed=0,gate_failures=0)
    g=store.db.execute('SELECT * FROM sc_groups WHERE finding_id=?',(row['id'],)).fetchone() if store.db.execute("SELECT 1 FROM sqlite_master WHERE name='sc_groups'").fetchone() else None
    if not g:raise Invalid('Complete the brief’s scorecard reviews before changing its research spending decision.')
    labels=scorecards.submissions(store,g['id'])
    if len(labels)<g['required']:raise Invalid('Complete the assigned reviews before changing research spending.')
    return dict(finding_id=row['id'],brief_version=row['version'],reviewed=len(labels),gate_failures=sum(bool(r['answers']['gate_failed']) for r in labels))

def context(store,cid):
    initialize(store);item=store.get(cid)
    if item['dataset']!='live' or item['latest'].get('origin')!='catalog_title':raise Invalid('Spending decisions apply to live title records.')
    blocked=None
    try:reviews=review_state(store,cid)
    except Invalid as exc:blocked=str(exc);reviews=None
    if running(store):blocked='A research or comparison batch is running. Wait for it to finish before changing spending decisions.'
    observation=store.db.execute('SELECT id FROM observations WHERE candidate_id=? ORDER BY observed_at DESC LIMIT 1',(cid,)).fetchone()[0]
    return dict(candidate_id=cid,title=item['latest']['title'],observation_id=observation,decision=status(store,cid),reviews=reviews,blocked=blocked,
        history=[dict(r,review_context=json.loads(r['review_context'])) for r in store.db.execute('SELECT * FROM research_eligibility_events WHERE candidate_id=? ORDER BY created_at DESC,rowid DESC',(cid,))] if reviews is not None else [])

def save(store,actor,value):
    initialize(store);cid=value.get('candidate_id');reason=text(value.get('reason'),'Decision reason',1000)
    choice=value.get('status')
    if choice not in ('HOLD','REFERENCE'):raise Invalid('Choose pause paid research or allow internal reference research.')
    with store.db:
        store.db.execute('BEGIN IMMEDIATE');item=store.get(cid)
        if item['dataset']!='live' or item['latest'].get('origin')!='catalog_title':raise Invalid('Choose a live title record.')
        if running(store):raise Invalid('A research or comparison batch is running. Wait for it to finish before changing spending decisions.')
        reviews=review_state(store,cid)
        if value.get('finding_id')!=reviews['finding_id']:raise Invalid('The brief changed. Reopen Research spending before saving.')
        observation=store.db.execute('SELECT id FROM observations WHERE candidate_id=? ORDER BY observed_at DESC LIMIT 1',(cid,)).fetchone()[0]
        if value.get('observation_id')!=observation:raise Invalid('Discovery evidence changed. Reopen Research spending before saving.')
        old=status(store,cid);revision=old['revision'] if old else 0
        if type(value.get('revision')) is not int or value['revision']!=revision:raise Invalid('This decision changed. Reopen Research spending before saving.')
        if old and old['status']==choice and old['reason']==reason:return {'saved':True}
        store.db.execute('INSERT INTO research_eligibility VALUES (?,?,?,?,?,?,?) ON CONFLICT(candidate_id) DO UPDATE SET observation_id=excluded.observation_id,revision=excluded.revision,status=excluded.status,reason=excluded.reason,actor=excluded.actor,updated_at=excluded.updated_at',(cid,observation,revision+1,choice,reason,actor,store.clock()))
        store.db.execute('INSERT INTO research_eligibility_events VALUES (?,?,?,?,?,?,?,?)',(uuid.uuid4().hex,cid,observation,choice,reason,actor,store.clock(),json.dumps(reviews)))
    return {'saved':True}
