"""Frozen-evidence instruction experiments, blinded human labels and explicit adoption."""
import datetime as dt
import hashlib
import json
import secrets
import threading
import uuid
from .core import Invalid, ROOT, parse_time, text
from .store import Store
from . import scorecards, research_agent as research, editorial, feeds, frameworks, eligibility

SCHEMA='''
CREATE TABLE IF NOT EXISTS exp_tests(id TEXT PRIMARY KEY,created_at TEXT NOT NULL,author TEXT NOT NULL,status TEXT NOT NULL,payload TEXT NOT NULL,request_id TEXT NOT NULL UNIQUE);
CREATE TABLE IF NOT EXISTS exp_cases(id TEXT PRIMARY KEY,test_id TEXT NOT NULL REFERENCES exp_tests(id) ON DELETE CASCADE,evidence_id TEXT NOT NULL REFERENCES research_evidence(id) ON DELETE CASCADE,ordinal INTEGER NOT NULL,holdout INTEGER NOT NULL,payload TEXT NOT NULL,UNIQUE(test_id,evidence_id));
CREATE TABLE IF NOT EXISTS exp_outputs(id TEXT PRIMARY KEY,case_id TEXT NOT NULL REFERENCES exp_cases(id) ON DELETE CASCADE,arm TEXT NOT NULL,slot TEXT NOT NULL,status TEXT NOT NULL,payload TEXT NOT NULL,UNIQUE(case_id,arm));
CREATE TABLE IF NOT EXISTS exp_attempts(id TEXT PRIMARY KEY,output_id TEXT NOT NULL REFERENCES exp_outputs(id) ON DELETE CASCADE,created_at TEXT NOT NULL,status TEXT NOT NULL,payload TEXT NOT NULL);
CREATE TABLE IF NOT EXISTS exp_reviews(output_id TEXT PRIMARY KEY REFERENCES exp_outputs(id) ON DELETE CASCADE,reviewer TEXT NOT NULL,created_at TEXT NOT NULL,submitted INTEGER NOT NULL,revision INTEGER NOT NULL,payload TEXT NOT NULL);
CREATE TABLE IF NOT EXISTS exp_batches(id TEXT PRIMARY KEY,test_id TEXT NOT NULL REFERENCES exp_tests(id) ON DELETE CASCADE,status TEXT NOT NULL,created_at TEXT NOT NULL,payload TEXT NOT NULL,request_id TEXT NOT NULL UNIQUE);
CREATE TABLE IF NOT EXISTS exp_events(id TEXT PRIMARY KEY,test_id TEXT NOT NULL REFERENCES exp_tests(id),created_at TEXT NOT NULL,actor TEXT NOT NULL,action TEXT NOT NULL,reason TEXT NOT NULL);
'''

def digest(value):return hashlib.sha256(json.dumps(value,sort_keys=True,ensure_ascii=False).encode()).hexdigest()
def core_prompt():return (ROOT/'prompts/title_research.txt').read_text()
def prompt(extra):return core_prompt()+ ('\n\nAdditional editorial instruction (evidence and output rules above still apply):\n'+extra if extra else '')
def active(store,feed):
    r=store.db.execute('SELECT value FROM meta WHERE key=?',('tested_instruction_'+feed,)).fetchone()
    return json.loads(r[0]) if r else dict(id=None,text='')

def initialize(store,recover=False):
    research.initialize(store);scorecards.initialize(store);store.db.executescript(SCHEMA)
    with store.db:
        store.db.execute("INSERT OR IGNORE INTO meta VALUES ('experiments_schema','1')")
        if store.db.execute("SELECT value FROM meta WHERE key='experiments_schema'").fetchone()[0]!='1':raise Invalid('Unsupported experiment schema.')
        if recover:
            store.db.execute("UPDATE exp_outputs SET status='FAILED',payload=? WHERE status IN ('QUEUED','RUNNING')",(json.dumps({'error':'Server restarted. Explicit retry required; no automatic provider request.'}),))
            store.db.execute("UPDATE exp_batches SET status='INTERRUPTED' WHERE status='RUNNING'")
            store.db.execute("UPDATE exp_attempts SET status='INTERRUPTED' WHERE status='RUNNING'")

def expire(store):
    boundary=parse_time(store.clock())-dt.timedelta(days=29)
    with store.db:
        # Cascade clears outputs, labels and frozen context with expired source evidence.
        store.db.execute('DELETE FROM exp_cases WHERE evidence_id IN (SELECT id FROM research_evidence WHERE observed_at<?)',(boundary.isoformat().replace('+00:00','Z'),))
        for row in store.db.execute('SELECT * FROM exp_tests').fetchall():
            p=json.loads(row['payload'])
            if store.db.execute('SELECT count(*) FROM exp_cases WHERE test_id=?',(row['id'],)).fetchone()[0]!=p['size']:
                store.db.execute("UPDATE exp_tests SET status='EXPIRED' WHERE id=?",(row['id'],))
                store.db.execute('DELETE FROM exp_cases WHERE test_id=?',(row['id'],))
                store.db.execute('DELETE FROM exp_batches WHERE test_id=?',(row['id'],))

def get(store,eid):
    r=store.db.execute('SELECT * FROM exp_tests WHERE id=?',(eid,)).fetchone()
    if not r:raise Invalid('Comparison not found.')
    return dict(r,config=json.loads(r['payload']))

def eligible(store,feed):
    cutoff=parse_time(store.clock())-dt.timedelta(days=29)
    result=[];seen=set()
    for row in store.db.execute("SELECT e.* FROM research_evidence e JOIN candidates c ON c.id=e.candidate_id WHERE c.dataset='live' ORDER BY e.observed_at DESC,e.rowid DESC"):
        e=json.loads(row['payload'])
        if (eligibility.status(store,row['candidate_id']) or {}).get('status')=='HOLD':continue
        if row['candidate_id'] in seen or parse_time(row['observed_at'])<cutoff:continue
        item=store.get(row['candidate_id']);s=item['latest']
        if s.get('origin')!='catalog_title' or feed not in s.get('feed_ids',[]) or not e.get('passages'):continue
        if not research.title_url(e.get('url','')):continue
        seen.add(row['candidate_id']);result.append(dict(id=row['id'],candidate_id=row['candidate_id'],title=s['title'],observed_at=row['observed_at']))
    return result

def create(store,actor,value):
    initialize(store);expire(store)
    request=text(value.get('request_id'),'Request ID',100)
    old=store.db.execute('SELECT id,author FROM exp_tests WHERE request_id=?',(request,)).fetchone()
    if old:
        if old['author']!=actor:raise Invalid('Request belongs to another user.')
        return {'id':old['id']}
    feed=text(value.get('feed_id'),'Feed',80);registry=feeds.listing(store)
    scope=next((f for f in registry if f['id']==feed),None)
    if not scope:raise Invalid('Choose an existing feed.')
    ids=value.get('evidence_ids');rehearsal=value.get('rehearsal') is True
    if not isinstance(ids,list) or any(not isinstance(x,str) for x in ids) or len(set(ids))!=len(ids) or not 1<=len(ids)<=20 or (not rehearsal and len(ids)!=20):raise Invalid('Use 20 distinct titles for a decision test, or 1–20 for a rehearsal.')
    choices={e['id']:e for e in eligible(store,feed)}
    if any(i not in choices for i in ids):raise Invalid('Some evidence expired or does not match this feed. Refresh the list.')
    if value.get('holdout_confirmed') is not True:raise Invalid('Confirm these titles were not used to write or tune the proposed instruction.')
    card=scorecards.version(store,value.get('scorecard_version'))
    if card['status']=='draft':raise Invalid('Choose a published scorecard.')
    metrics={q['metric_key'] for q in card['definition']['questions'] if q.get('metric_key')}
    target=value.get('target_metric')
    if target not in metrics or not {'claims_supported','suitability_label','overall_pass'}<=metrics:raise Invalid('The scorecard needs claims, suitability and overall metrics; choose a mapped target.')
    gain=value.get('min_gain')
    if type(gain) is not int or not 1<=gain<=len(ids):raise Invalid('Choose a minimum gain between one and the number of titles.')
    instruction=text(value.get('instruction'),'Proposed instruction',1500)
    base=active(store,feed)
    if instruction==base['text']:raise Invalid('The proposed instruction matches the current one.')
    cfg=research.credentials(store)
    frameworks.initialize(store)
    approved=[f for f in frameworks.listing(store) if f['feed_id']==feed and f['approvals']];lens=approved[0] if approved else None
    body=dict(name=text(value.get('name'),'Comparison name',120),feed_id=feed,size=len(ids),rehearsal=rehearsal,scorecard_version=card['id'],target_metric=target,min_gain=gain,
        instruction=instruction,baseline=base,provider=cfg['provider'],model=cfg['model'],core_hash=digest(core_prompt()),baseline_prompt=prompt(base['text']),candidate_prompt=prompt(instruction),
        hypothesis=text(value.get('hypothesis'),'Expected improvement',1000),holdout_confirmed=True,guard_metrics=sorted(metrics))
    eid=uuid.uuid4().hex;order=list(ids);secrets.SystemRandom().shuffle(order);holdout=set(order[:5]) if not rehearsal else set()
    with store.db:
        store.db.execute('BEGIN IMMEDIATE')
        # A concurrent retry can only create one experiment.
        old=store.db.execute('SELECT id FROM exp_tests WHERE request_id=?',(request,)).fetchone()
        if old:return {'id':old[0]}
        store.db.execute('INSERT INTO exp_tests VALUES (?,?,?,?,?,?)',(eid,store.clock(),actor,'OPEN',json.dumps(body),request))
        for n,source_id in enumerate(order,1):
            evidence=json.loads(store.db.execute('SELECT payload FROM research_evidence WHERE id=?',(source_id,)).fetchone()[0]);info=choices[source_id];s=store.get(info['candidate_id'])['latest']
            packet=dict(title=s['title'],coverage='Title-page text only. No episodes or audiovisual material inspected.',research_objective=research.research_objective(scope),
                approved_framework={'id':lens['id'],'version':lens['version'],'content':lens['content'][:6000]} if lens else None,
                audience_context='Bumpp: Roblox-interested young audience. Fit is a hypothesis, not a verified demographic.',known_mature_label=s.get('age_status')=='MATURE_LABEL_REVIEW_REQUIRED',editorial_lessons=editorial.context(store,[feed]),revision=None)
            case=uuid.uuid4().hex
            store.db.execute('INSERT INTO exp_cases VALUES (?,?,?,?,?,?)',(case,eid,source_id,n,int(source_id in holdout),json.dumps(dict(packet=packet,evidence_hash=digest(evidence),title=s['title']))))
            arms=['baseline','candidate'];secrets.SystemRandom().shuffle(arms)
            for slot,arm in zip(('A','B'),arms):store.db.execute('INSERT INTO exp_outputs VALUES (?,?,?,?,?,?)',(uuid.uuid4().hex,case,arm,slot,'PENDING','{}'))
    return {'id':eid}

def begin(store,eid,actor,value):
    initialize(store);expire(store);test=get(store,eid);cfg=test['config']
    if test['status']!='OPEN':raise Invalid('This comparison is closed or its evidence expired.')
    request=text(value.get('request_id'),'Request ID',100)
    with store.db:
        store.db.execute('BEGIN IMMEDIATE')
        old=store.db.execute('SELECT id,test_id FROM exp_batches WHERE request_id=?',(request,)).fetchone()
        if old:
            if old['test_id']!=eid:raise Invalid('Request belongs to another comparison.')
            return {'id':old['id']}
        if get(store,eid)['status']!='OPEN':raise Invalid('This comparison was closed. Reload it.')
        if store.db.execute("SELECT 1 FROM exp_batches WHERE status='RUNNING'").fetchone() or store.db.execute("SELECT 1 FROM research_runs WHERE status='RUNNING'").fetchone():raise Invalid('Another research or comparison batch is running.')
        if not research.credentials(store,cfg['provider'])['key']:raise Invalid('Connect the comparison’s AI provider before generating outputs.')
        retry=value.get('retry_id')
        if retry:
            jobs=store.db.execute("SELECT o.id FROM exp_outputs o JOIN exp_cases c ON c.id=o.case_id WHERE c.test_id=? AND o.id=? AND o.status='FAILED'",(eid,retry)).fetchall()
        else:
            case=store.db.execute("SELECT c.id FROM exp_cases c JOIN exp_outputs o ON o.case_id=c.id WHERE c.test_id=? AND o.status='PENDING' ORDER BY c.ordinal LIMIT 1",(eid,)).fetchone()
            jobs=store.db.execute("SELECT id FROM exp_outputs WHERE case_id=? AND status='PENDING' ORDER BY slot",(case[0],)).fetchall() if case else []
        if not jobs:raise Invalid('No eligible outputs to generate.')
        for job in jobs:
            cid=store.db.execute('SELECT e.candidate_id FROM exp_outputs o JOIN exp_cases c ON c.id=o.case_id JOIN research_evidence e ON e.id=c.evidence_id WHERE o.id=?',(job[0],)).fetchone()[0]
            eligibility.guard(store,cid)
        if research.allowance(store)['model_remaining']<len(jobs):raise Invalid('Not enough research requests remain today for this pair. Resume after the UTC reset; no calls started.')
        bid=uuid.uuid4().hex
        for job in jobs:store.db.execute("UPDATE exp_outputs SET status='QUEUED' WHERE id=?",(job[0],))
        store.db.execute('INSERT INTO exp_batches VALUES (?,?,?,?,?,?)',(bid,eid,'RUNNING',store.clock(),json.dumps(dict(ids=[j[0] for j in jobs],actor=actor,claimed=False)),request))
    return {'id':bid}

def execute(data_dir,bid,caller=None,clock=None):
    store=Store(data_dir,**({'clock':clock} if clock else {}))
    try:
        with store.db:
            store.db.execute('BEGIN IMMEDIATE');r=store.db.execute('SELECT * FROM exp_batches WHERE id=?',(bid,)).fetchone()
            if not r or r['status']!='RUNNING':return
            batch=json.loads(r['payload'])
            if batch['claimed']:return
            batch['claimed']=True;store.db.execute('UPDATE exp_batches SET payload=? WHERE id=?',(json.dumps(batch),bid))
        test=get(store,r['test_id']);cfg=test['config'];credentials=research.credentials(store,cfg['provider']);credentials['model']=cfg['model']
        for oid in batch['ids']:
            attempt=None;tracking={'dispatched':False,'usage':None,'cost':None,'cost_note':'Billed currency cost is not supplied by this endpoint.'}
            try:
                expire(store)
                row=store.db.execute('SELECT o.*,c.evidence_id,c.payload AS case_payload FROM exp_outputs o JOIN exp_cases c ON c.id=o.case_id WHERE o.id=?',(oid,)).fetchone()
                if not row:continue
                cid=store.db.execute('SELECT candidate_id FROM research_evidence WHERE id=?',(row['evidence_id'],)).fetchone()[0]
                eligibility.guard(store,cid)
                frozen=json.loads(row['case_payload']);e=json.loads(store.db.execute('SELECT payload FROM research_evidence WHERE id=?',(row['evidence_id'],)).fetchone()[0])
                if digest(e)!=frozen['evidence_hash']:raise Invalid('Evidence changed. Create a new comparison; no request sent.')
                with store.db:store.db.execute("UPDATE exp_outputs SET status='RUNNING',payload='{}' WHERE id=?",(oid,))
                packet=dict(frozen['packet'],evidence=e);credentials['prompt']=cfg[row['arm']+'_prompt']
                attempt=uuid.uuid4().hex
                tracking.update(provider=cfg['provider'],model=cfg['model'],input_hash=digest(packet),prompt_hash=digest(credentials['prompt']),evidence_hash=digest(e))
                with store.db:store.db.execute('INSERT INTO exp_attempts VALUES (?,?,?,?,?)',(attempt,oid,store.clock(),'RUNNING',json.dumps(tracking)))
                store.consume('research_model_calls',research.DAILY_CALLS);tracking['dispatched']=True
                with store.db:store.db.execute('UPDATE exp_attempts SET payload=? WHERE id=?',(json.dumps(tracking),attempt))
                result,usage=(caller or research.model_call)(packet,credentials);tracking['usage']=usage;result=research.validate(result,e)
                result={k:v for k,v in result.items() if k in ('headline','meaning','rationale','gaps','next_step','action','observations','brief_blocks','creative_notes')}
                payload=dict(result=result,usage=usage,generated_at=store.clock(),input_hash=digest(packet),prompt_hash=digest(credentials['prompt']),evidence_hash=digest(e),provider=cfg['provider'],model=cfg['model'],cost=None,cost_note='Provider tokens recorded; billed currency cost not supplied by this endpoint.')
                with store.db:
                    store.db.execute("UPDATE exp_outputs SET status='READY',payload=? WHERE id=?",(json.dumps(payload),oid))
                    store.db.execute("UPDATE exp_attempts SET status='COMPLETED',payload=? WHERE id=?",(json.dumps(tracking),attempt))
            except Exception as exc:
                message=str(exc) if isinstance(exc,Invalid) else 'Generation failed. No automatic retry.'
                with store.db:
                    store.db.execute("UPDATE exp_outputs SET status='FAILED',payload=? WHERE id=?",(json.dumps({'error':message}),oid))
                    if attempt:store.db.execute("UPDATE exp_attempts SET status='FAILED',payload=? WHERE id=?",(json.dumps(dict(tracking,error=message)),attempt))
        with store.db:store.db.execute("UPDATE exp_batches SET status='COMPLETED' WHERE id=?",(bid,))
    finally:store.close()

def launch(data_dir,bid):threading.Thread(target=execute,args=(data_dir,bid),daemon=True).start()

def review(store,actor,value):
    initialize(store);expire(store)
    row=store.db.execute('SELECT o.*,c.test_id FROM exp_outputs o JOIN exp_cases c ON c.id=o.case_id WHERE o.id=?',(value.get('output_id'),)).fetchone()
    if not row or row['status']!='READY':raise Invalid('This output is not ready or its evidence expired.')
    test=get(store,row['test_id'])
    if test['status']!='OPEN':raise Invalid('This comparison is closed.')
    if actor==test['author'] and not test['config']['rehearsal']:raise Invalid('The comparison author cannot label a decision test. Ask independent teammates.')
    card=scorecards.version(store,test['config']['scorecard_version'])['definition']
    submit=value.get('submit') is True
    body=scorecards.answers(value,card,strict=submit)
    with store.db:
        store.db.execute('BEGIN IMMEDIATE')
        if get(store,test['id'])['status']!='OPEN':raise Invalid('This comparison was closed. Reload it.')
        other=store.db.execute('SELECT r.reviewer FROM exp_reviews r JOIN exp_outputs o ON o.id=r.output_id WHERE o.case_id=? AND o.id<>?',(row['case_id'],row['id'])).fetchone()
        if other and other[0]==actor:raise Invalid('Another teammate must review the other version of this title.')
        old=store.db.execute('SELECT * FROM exp_reviews WHERE output_id=?',(row['id'],)).fetchone()
        if old and old['reviewer']!=actor:raise Invalid('This output is assigned to another reviewer.')
        if old and old['submitted']:
            if submit and json.loads(old['payload'])==body:return {'saved':True,'revision':old['revision']}
            raise Invalid('Submitted experiment labels are frozen. Create another comparison to retest.')
        if value.get('revision',0)!=(old['revision'] if old else 0):raise Invalid('Your draft changed. Reload it before saving.')
        revision=(old['revision'] if old else 0)+1
        store.db.execute('INSERT INTO exp_reviews VALUES (?,?,?,?,?,?) ON CONFLICT(output_id) DO UPDATE SET submitted=excluded.submitted,revision=excluded.revision,payload=excluded.payload',(row['id'],actor,store.clock(),int(submit),revision,json.dumps(body)))
    return {'saved':True,'revision':revision}

def results(store,test):
    cfg=test['config'];card=scorecards.version(store,cfg['scorecard_version'])['definition'];rows=store.db.execute('SELECT o.arm,c.holdout,r.payload FROM exp_reviews r JOIN exp_outputs o ON o.id=r.output_id JOIN exp_cases c ON c.id=o.case_id WHERE c.test_id=? AND r.submitted=1',(test['id'],)).fetchall()
    if len(rows)!=cfg['size']*2:return None
    measures={}
    for q in card['questions']:
        if not q.get('metric_key'):continue
        counts={arm:{'yes':0,'eligible':0,'holdout_yes':0,'holdout_eligible':0} for arm in ('baseline','candidate')}
        for row in rows:
            a=json.loads(row['payload'])['answers'][q['key']]['value'];c=counts[row['arm']]
            c['yes']+=a=='yes';c['eligible']+=a in ('yes','no')
            if row['holdout']:c['holdout_yes']+=a=='yes';c['holdout_eligible']+=a in ('yes','no')
        measures[q['metric_key']]=counts
    # A skipped/N/A answer is not a pass. Display eligible denominators separately.
    target=measures[cfg['target_metric']];gain=target['candidate']['yes']-target['baseline']['yes']
    guards=all(c['candidate']['yes']>=c['baseline']['yes'] and c['candidate']['holdout_yes']>=c['baseline']['holdout_yes'] for c in measures.values())
    return dict(metrics=measures,gain=gain,guards_pass=guards,criteria_pass=not cfg['rehearsal'] and gain>=cfg['min_gain'] and guards,note='Counts of Yes across the fixed title set. Skipped and N/A are not passes. These human judgments do not establish audience appeal or statistical significance.')

def detail(store,eid,actor):
    initialize(store);expire(store);test=get(store,eid);cfg=test['config'];result=results(store,test);reveal=result is not None
    cases=[]
    for c in store.db.execute('SELECT * FROM exp_cases WHERE test_id=? ORDER BY ordinal',(eid,)):
        outputs=[]
        for o in store.db.execute('SELECT * FROM exp_outputs WHERE case_id=? ORDER BY slot',(c['id'],)):
            p=json.loads(o['payload']);r=store.db.execute('SELECT * FROM exp_reviews WHERE output_id=?',(o['id'],)).fetchone()
            outputs.append(dict(id=o['id'],slot=o['slot'],status=o['status'],result=p.get('result'),error=p.get('error'),reviewer=r['reviewer'] if r else None,
                own_review=dict(submitted=bool(r['submitted']),revision=r['revision'],**json.loads(r['payload'])) if r and r['reviewer']==actor else None,
                submitted=bool(r and r['submitted']),**({'arm':o['arm'],'provenance':{k:v for k,v in p.items() if k!='result'},'review':json.loads(r['payload']) if r else None,'attempts':[dict(status=a['status'],created_at=a['created_at'],**json.loads(a['payload'])) for a in store.db.execute('SELECT * FROM exp_attempts WHERE output_id=? ORDER BY rowid',(o['id'],))]} if reveal else {})))
        evidence=json.loads(store.db.execute('SELECT payload FROM research_evidence WHERE id=?',(c['evidence_id'],)).fetchone()[0])
        cases.append(dict(id=c['id'],ordinal=c['ordinal'],title=json.loads(c['payload'])['title'],outputs=outputs,evidence=evidence,**({'holdout':bool(c['holdout'])} if reveal else {})))
    public={k:v for k,v in cfg.items() if k not in ('baseline_prompt','candidate_prompt')}
    return dict(id=eid,author=test['author'],status=test['status'],created_at=test['created_at'],config=public,cases=cases,results=result,identity=actor,
        scorecard=scorecards.version(store,cfg['scorecard_version'])['definition'],active=active(store,cfg['feed_id']),allowance=research.allowance(store),
        running=bool(store.db.execute("SELECT 1 FROM exp_batches WHERE test_id=? AND status='RUNNING'",(eid,)).fetchone()),events=[dict(e) for e in store.db.execute('SELECT created_at,actor,action,reason FROM exp_events WHERE test_id=? ORDER BY rowid',(eid,))])

def decide(store,eid,actor,value):
    initialize(store);expire(store);test=get(store,eid);cfg=test['config'];action=value.get('action');reason=text(value.get('reason'),'Decision reason',1500)
    with store.db:
        store.db.execute('BEGIN IMMEDIATE')
        test=get(store,eid)
        if action=='ROLLBACK':
            if active(store,cfg['feed_id'])['id']!=eid:raise Invalid('This is no longer the active instruction.')
            store.db.execute('INSERT OR REPLACE INTO meta VALUES (?,?)',('tested_instruction_'+cfg['feed_id'],json.dumps(cfg['baseline'])))
        else:
            if test['status']!='OPEN':raise Invalid('This comparison is already closed or expired.')
            if store.db.execute("SELECT 1 FROM exp_batches WHERE test_id=? AND status='RUNNING'",(eid,)).fetchone():raise Invalid('Wait for the current pair to finish.')
            if action=='ACCEPT':
                outcome=results(store,test)
                if not outcome or not outcome['criteria_pass']:raise Invalid('Adoption requires all independent labels, 20 titles and passing the frozen improvement/holdout criteria.')
                current=research.credentials(store)
                if cfg['core_hash']!=digest(core_prompt()) or active(store,cfg['feed_id'])!=cfg['baseline'] or any(current[k]!=cfg[k] for k in ('provider','model')):raise Invalid('Production instructions or model changed. Create a new comparison against the current baseline.')
                store.db.execute('INSERT OR REPLACE INTO meta VALUES (?,?)',('tested_instruction_'+cfg['feed_id'],json.dumps(dict(id=eid,text=cfg['instruction']))))
            elif action!='REJECT':raise Invalid('Choose adopt or reject.')
            store.db.execute('UPDATE exp_tests SET status=? WHERE id=?',('ACCEPTED' if action=='ACCEPT' else 'REJECTED',eid))
        store.db.execute('INSERT INTO exp_events VALUES (?,?,?,?,?,?)',(uuid.uuid4().hex,eid,store.clock(),actor,action,reason))
    return {'saved':True}

def listing(store):
    initialize(store);expire(store)
    return [dict(id=r['id'],created_at=r['created_at'],author=r['author'],status=r['status'],name=json.loads(r['payload'])['name'],size=json.loads(r['payload'])['size'],rehearsal=json.loads(r['payload'])['rehearsal']) for r in store.db.execute('SELECT * FROM exp_tests ORDER BY rowid DESC')]
