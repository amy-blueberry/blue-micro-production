"""Version-bound feedback and separately retained, explicitly approved editorial memory."""
import json
import uuid
from .core import Invalid, text

SECTIONS=('general','observed','meaning','rationale','gaps','next_step')
KINDS=('CORRECTION','PREFERENCE','HYPOTHESIS')

def initialize(store):
    store.db.executescript('''
    CREATE TABLE IF NOT EXISTS finding_comments(id TEXT PRIMARY KEY,finding_id TEXT NOT NULL REFERENCES finding_versions(id) ON DELETE CASCADE,created_at TEXT NOT NULL,payload TEXT NOT NULL);
    CREATE TABLE IF NOT EXISTS editorial_lessons(id TEXT PRIMARY KEY,created_at TEXT NOT NULL,payload TEXT NOT NULL);
    CREATE TABLE IF NOT EXISTS editorial_lesson_events(id TEXT PRIMARY KEY,lesson_id TEXT NOT NULL REFERENCES editorial_lessons(id),created_at TEXT NOT NULL,payload TEXT NOT NULL);
    ''')

def listing(store):
    initialize(store)
    comments=[dict(id=r['id'],finding_id=r['finding_id'],created_at=r['created_at'],**json.loads(r['payload'])) for r in store.db.execute('SELECT * FROM finding_comments ORDER BY rowid')]
    lessons=[]
    for r in store.db.execute('SELECT * FROM editorial_lessons ORDER BY rowid DESC'):
        events=[dict(created_at=e['created_at'],**json.loads(e['payload'])) for e in store.db.execute('SELECT * FROM editorial_lesson_events WHERE lesson_id=? ORDER BY rowid',(r['id'],))]
        lessons.append(dict(id=r['id'],created_at=r['created_at'],**json.loads(r['payload']),status=events[-1]['status'] if events else 'DRAFT',events=events))
    return {'comments':comments,'lessons':lessons}

def comment(store,value):
    initialize(store)
    row=store.db.execute('SELECT * FROM finding_versions WHERE id=?',(value.get('finding_id'),)).fetchone()
    if not row:raise Invalid('Brief no longer exists. Refresh first.')
    if value.get('section') not in SECTIONS or value.get('kind') not in KINDS:raise Invalid('Choose a section and feedback type.')
    body={k:text(value.get(k),k,n) for k,n in [('author',100),('text',2000)]}
    body.update(section=value['section'],kind=value['kind'])
    cid=uuid.uuid4().hex
    with store.db:store.db.execute('INSERT INTO finding_comments VALUES (?,?,?,?)',(cid,row['id'],store.clock(),json.dumps(body)))
    return cid

def propose(store,value):
    initialize(store)
    # Durable memory contains editorial principles, never copied source passages.
    if value.get('kind') not in ('PREFERENCE','HYPOTHESIS'):raise Invalid('Factual corrections stay with their source; only preferences or hypotheses become lasting lessons.')
    if value.get('retention_confirmed') is not True:raise Invalid('Confirm this is an original editorial lesson, not copied source text or personal data.')
    feed=value.get('feed_id')
    if not store.db.execute('SELECT 1 FROM feed_definitions WHERE id=?',(feed,)).fetchone():raise Invalid('Choose an existing feed.')
    body={k:text(value.get(k),k,n) for k,n in [('author',100),('text',1500)]}
    body.update(kind=value['kind'],feed_id=feed)
    for key in ('expected_effect','success_check'):
        if value.get(key):body[key]=text(value[key],key.replace('_',' '),1000)
    if value.get('request_id'):body['request_id']=text(value['request_id'],'Request ID',100)
    evaluation_ids=value.get('evaluation_ids',[])
    if not isinstance(evaluation_ids,list) or len(evaluation_ids)>200 or any(not isinstance(x,str) for x in evaluation_ids):raise Invalid('Choose at most 200 source evaluations.')
    if evaluation_ids:
        if not store.db.execute("SELECT 1 FROM sqlite_master WHERE name='sc_submissions'").fetchone():raise Invalid('Source evaluations are unavailable.')
        for sid in evaluation_ids:
            row=store.db.execute('SELECT f.candidate_id,g.required,g.id FROM sc_submissions s JOIN sc_groups g ON g.id=s.group_id JOIN finding_versions f ON f.id=g.finding_id WHERE s.id=?',(sid,)).fetchone()
            if not row or store.db.execute('SELECT COUNT(*) FROM sc_submissions WHERE group_id=?',(row['id'],)).fetchone()[0]<row['required']:raise Invalid('Only completed evaluations can support a lesson proposal.')
            if feed not in store.get(row['candidate_id'])['latest'].get('feed_ids',[]):raise Invalid('Source evaluations must match the lesson feed.')
        body['evaluation_ids']=list(dict.fromkeys(evaluation_ids))

    lid=uuid.uuid4().hex
    with store.db:
        store.db.execute('BEGIN IMMEDIATE')
        if body.get('request_id'):
            for r in store.db.execute('SELECT id,payload FROM editorial_lessons'):
                previous=json.loads(r['payload'])
                if previous.get('request_id')==body['request_id'] and previous['author']==body['author']:
                    if previous!=body:raise Invalid('This proposal was already saved with different text. Reload it before continuing.')
                    return r['id']
        store.db.execute('INSERT INTO editorial_lessons VALUES (?,?,?)',(lid,store.clock(),json.dumps(body)))
    return lid

def decide(store,value):
    initialize(store)
    if value.get('status') not in ('APPROVED','RETIRED'):raise Invalid('Choose approve or retire.')
    author=text(value.get('author'),'reviewer',100)
    if not store.db.execute('SELECT 1 FROM editorial_lessons WHERE id=?',(value.get('id'),)).fetchone():raise Invalid('Lesson not found.')
    reason=text(value.get('reason',''),'Decision reason',1000,optional=True)
    with store.db:
        store.db.execute('BEGIN IMMEDIATE')
        prior=store.db.execute('SELECT payload FROM editorial_lesson_events WHERE lesson_id=? ORDER BY rowid DESC LIMIT 1',(value['id'],)).fetchone()
        current=json.loads(prior['payload'])['status'] if prior else 'DRAFT'
        if value.get('expected_status') and value['expected_status']!=current:raise Invalid('This lesson changed. Reload it before deciding.')
        if current==value['status']:return
        store.db.execute('INSERT INTO editorial_lesson_events VALUES (?,?,?,?)',(uuid.uuid4().hex,value['id'],store.clock(),json.dumps({'status':value['status'],'author':author,'reason':reason})))

def context(store,feed_ids):
    eligible=[x for x in listing(store)['lessons'] if x['status']=='APPROVED' and x['feed_id'] in feed_ids]
    # Explicitly bounded context, newest matching lessons first.
    return [dict(id=x['id'],kind=x['kind'],text=x['text']) for x in eligible[:8]]
