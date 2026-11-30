"""Versioned human evaluations. No provider calls or automatic model training."""
import csv
import datetime as dt
import hashlib
import io
import json
import os
import re
import uuid
from collections import Counter
from .core import Invalid, text
from . import findings

DECISIONS = ('PURSUE', 'PROMISING', 'DROP')
METRICS = ('suitability_label', 'claims_supported', 'story_relevance', 'story_format', 'overall_pass')
QUESTIONS = [
 ('suitability', 'Is the suitability label supported by the evidence?', 'suitability_label'),
 ('suitability', 'Can the story work without mature themes?', None),
 ('source', 'Is the source first-hand?', None),
 ('source', 'Can this source type establish a trend?', None),
 ('claims', 'Is every factual claim supported by its cited passage?', 'claims_supported'),
 ('claims', 'Does the brief contain dated trend evidence?', None),
 ('recommendation', 'Does the recommendation follow from the evidence?', None),
 ('recommendation', 'Does the confidence match the evidence?', None),
 ('story', 'Is the theme relevant to Roblox players and gamers?', 'story_relevance'),
 ('story', 'Could this work in a format Bumpp can make today?', 'story_format'),
 ('story', 'Is the story angle specific enough to brief a writer?', None),
 ('gaps', 'Are the stated gaps the real decision blockers?', None),
 ('overall', 'Is this brief ready for a greenlight discussion as written?', 'overall_pass')]


def enabled():
    return os.environ.get('BUMPP_SCORECARDS_ENABLED', '1') == '1'


def seed():
    return dict(name='Research brief', definitions=[
        dict(term='Creative fit', meaning='An editorial hypothesis, not measured audience demand.'),
        dict(term='Not applicable', meaning='Use only when offered and genuinely inapplicable; not for uncertainty.'),
        dict(term='Pursue', meaning='Advance to research/editorial discussion. No production is authorized.'),
        dict(term='Promising', meaning='Retain for further evidence. No automatic scheduled collection.'),
        dict(term='Drop', meaning='Deprioritize this proposal; this is not a permanent source blacklist.')],
        decisions=[dict(key=k,label=k.title(),meaning='Research recommendation only.') for k in DECISIONS],
        tags=['Unsupported claim','Weak or wrong source','Stale data','No trend data','Unsuitable content','Not relevant to Bumpp','Weak reasoning','Unclear writing'],
        questions=[dict(key='q%02d'%(i+1),section=s,text=t,helper='',options=['yes','no','na'] if i==11 else ['yes','no'],gate=i==1,metric_key=m) for i,(s,t,m) in enumerate(QUESTIONS)])


SCHEMA = '''
CREATE TABLE IF NOT EXISTS finding_withdrawals(finding_id TEXT PRIMARY KEY REFERENCES finding_versions(id) ON DELETE CASCADE,created_at TEXT NOT NULL,actor TEXT NOT NULL,reason TEXT NOT NULL);
CREATE TABLE IF NOT EXISTS sc_cards(id TEXT PRIMARY KEY,created_by TEXT NOT NULL,created_at TEXT NOT NULL);
CREATE TABLE IF NOT EXISTS sc_versions(id TEXT PRIMARY KEY,card_id TEXT NOT NULL REFERENCES sc_cards(id),number INTEGER NOT NULL,status TEXT NOT NULL CHECK(status IN ('draft','live','retired')),revision INTEGER NOT NULL,payload TEXT NOT NULL,published_by TEXT,published_at TEXT, UNIQUE(card_id,number));
CREATE UNIQUE INDEX IF NOT EXISTS sc_one_live ON sc_versions(card_id) WHERE status='live';
CREATE UNIQUE INDEX IF NOT EXISTS sc_one_draft ON sc_versions(card_id) WHERE status='draft';
CREATE TABLE IF NOT EXISTS sc_groups(id TEXT PRIMARY KEY,finding_id TEXT NOT NULL UNIQUE REFERENCES finding_versions(id) ON DELETE CASCADE,version_id TEXT NOT NULL REFERENCES sc_versions(id),required INTEGER NOT NULL,ordinal INTEGER NOT NULL,created_at TEXT NOT NULL,independent INTEGER NOT NULL);
CREATE TABLE IF NOT EXISTS sc_assignments(group_id TEXT NOT NULL REFERENCES sc_groups(id) ON DELETE CASCADE,reviewer TEXT NOT NULL,created_at TEXT NOT NULL,PRIMARY KEY(group_id,reviewer));
CREATE TABLE IF NOT EXISTS sc_drafts(group_id TEXT NOT NULL,reviewer TEXT NOT NULL,revision INTEGER NOT NULL,payload TEXT NOT NULL,PRIMARY KEY(group_id,reviewer),FOREIGN KEY(group_id,reviewer) REFERENCES sc_assignments(group_id,reviewer) ON DELETE CASCADE);
CREATE TABLE IF NOT EXISTS sc_submissions(id TEXT PRIMARY KEY,group_id TEXT NOT NULL,reviewer TEXT NOT NULL,created_at TEXT NOT NULL,payload TEXT NOT NULL,UNIQUE(group_id,reviewer),FOREIGN KEY(group_id,reviewer) REFERENCES sc_assignments(group_id,reviewer) ON DELETE CASCADE);
CREATE TABLE IF NOT EXISTS sc_submission_history(id TEXT PRIMARY KEY,group_id TEXT NOT NULL REFERENCES sc_groups(id) ON DELETE CASCADE,reviewer TEXT NOT NULL,created_at TEXT NOT NULL,payload TEXT NOT NULL,superseded_by TEXT NOT NULL,reason TEXT NOT NULL);
CREATE TABLE IF NOT EXISTS sc_assignment_events(id TEXT PRIMARY KEY,group_id TEXT NOT NULL REFERENCES sc_groups(id) ON DELETE CASCADE,actor TEXT NOT NULL,target TEXT NOT NULL,created_at TEXT NOT NULL,reason TEXT NOT NULL);
CREATE TABLE IF NOT EXISTS sc_audit(id TEXT PRIMARY KEY,actor TEXT NOT NULL,created_at TEXT NOT NULL,event TEXT NOT NULL,version_id TEXT NOT NULL REFERENCES sc_versions(id));
'''


def initialize(store):
    findings.initialize(store)
    store.db.executescript(SCHEMA)
    with store.db:
        store.db.execute('BEGIN IMMEDIATE')
        store.db.execute("INSERT OR IGNORE INTO meta VALUES ('scorecards_schema','1')")
        if store.db.execute("SELECT value FROM meta WHERE key='scorecards_schema'").fetchone()[0] != '1':
            raise Invalid('Unsupported scorecard schema.')
        if not store.db.execute('SELECT 1 FROM sc_cards').fetchone():
            cid,vid=uuid.uuid4().hex,uuid.uuid4().hex
            store.db.execute('INSERT INTO sc_cards VALUES (?,?,?)',(cid,'system',store.clock()))
            store.db.execute('INSERT INTO sc_versions VALUES (?,?,2,\'live\',1,?,?,?)',(vid,cid,json.dumps(seed()),'system',store.clock()))
            store.db.execute("INSERT OR REPLACE INTO meta VALUES ('scorecards_active',?)",(cid,))
        store.db.execute("INSERT OR IGNORE INTO meta VALUES ('scorecards_sampling_seed',?)",(uuid.uuid4().hex,))
        store.db.execute("INSERT OR IGNORE INTO meta VALUES ('scorecards_started_at',?)",(store.clock(),))


def version(store,vid):
    r=store.db.execute('SELECT * FROM sc_versions WHERE id=?',(vid,)).fetchone()
    if not r:raise Invalid('Scorecard version not found.')
    return dict(r,definition=json.loads(r['payload']))


def catalog(store):
    initialize(store)
    active=store.db.execute("SELECT value FROM meta WHERE key='scorecards_active'").fetchone()[0]
    return dict(active_card=active,versions=[{k:v for k,v in version(store,r[0]).items() if k!='payload'} for r in store.db.execute('SELECT id FROM sc_versions ORDER BY rowid DESC')])


def definition(value,publish=False):
    if not isinstance(value,dict):raise Invalid('Expected a scorecard definition.')
    result=dict(name=text(value.get('name'),'Scorecard name',100),questions=[],definitions=[],decisions=[],tags=[])
    qs=value.get('questions')
    if not isinstance(qs,list) or not 1<=len(qs)<=40:raise Invalid('Use one to forty questions.')
    keys=set();metrics=set()
    for q in qs:
        if not isinstance(q,dict):raise Invalid('Invalid question.')
        key=text(q.get('key'),'Question key',80)
        if not re.fullmatch(r'[A-Za-z0-9][A-Za-z0-9_-]{0,79}',key) or key in ('__proto__','constructor','prototype'):raise Invalid('Use a safe stable question key.')
        if key in keys:raise Invalid('Question keys must be unique.')
        keys.add(key);opts=q.get('options')
        if opts not in (['yes','no'],['yes','no','na']):raise Invalid('Use Yes/No or Yes/No/N/A.')
        metric=q.get('metric_key') or None
        if metric and (metric not in METRICS or metric in metrics):raise Invalid('Use a unique supported metric mapping.')
        if metric:metrics.add(metric)
        if type(q.get('gate')) is not bool:raise Invalid('Gate must be true or false.')
        result['questions'].append(dict(key=key,text=text(q.get('text'),'Question',500,optional=not publish),section=text(q.get('section'),'Section',80),helper=text(q.get('helper',''),'Helper',1000,optional=True),options=opts,gate=q['gate'],metric_key=metric))
    tags=value.get('tags')
    if not isinstance(tags,list) or not 1<=len(tags)<=30:raise Invalid('Use one to thirty root-cause tags.')
    result['tags']=[text(t,'Tag',80) for t in tags]
    if len(set(result['tags']))!=len(tags):raise Invalid('Tags must be unique.')
    defs=value.get('definitions',[])
    if not isinstance(defs,list) or len(defs)>30:raise Invalid('Use at most thirty definitions.')
    for d in defs:
        if not isinstance(d,dict):raise Invalid('Invalid definition.')
        result['definitions'].append(dict(term=text(d.get('term'),'Term',100),meaning=text(d.get('meaning'),'Meaning',1000)))
    ds=value.get('decisions')
    if not isinstance(ds,list) or len(ds)!=3:raise Invalid('Provide the three research decisions.')
    for d in ds:
        if not isinstance(d,dict):raise Invalid('Invalid decision.')
        result['decisions'].append(dict(key=d.get('key'),label=text(d.get('label'),'Decision label',80),meaning=text(d.get('meaning'),'Decision meaning',1000)))
    if [d['key'] for d in result['decisions']]!=list(DECISIONS):raise Invalid('Decision keys must remain Pursue, Promising and Drop.')
    return result


def edit(store,actor,value):
    initialize(store);op=value.get('operation')
    with store.db:
        store.db.execute('BEGIN IMMEDIATE')
        if op=='create':
            cid,vid=uuid.uuid4().hex,uuid.uuid4().hex
            body=seed();body['name']=text(value.get('name'),'Scorecard name',100)
            store.db.execute('INSERT INTO sc_cards VALUES (?,?,?)',(cid,actor,store.clock()))
            store.db.execute("INSERT INTO sc_versions VALUES (?,?,1,'draft',1,?,NULL,NULL)",(vid,cid,json.dumps(body)))
        else:
            old=version(store,value.get('id'));cid=old['card_id'];vid=old['id']
            if op=='clone':
                draft=store.db.execute("SELECT id FROM sc_versions WHERE card_id=? AND status='draft'",(cid,)).fetchone()
                if draft:return {'id':draft[0]}
                vid=uuid.uuid4().hex
                number=store.db.execute('SELECT MAX(number)+1 FROM sc_versions WHERE card_id=?',(cid,)).fetchone()[0]
                store.db.execute("INSERT INTO sc_versions VALUES (?,?,?,'draft',1,?,NULL,NULL)",(vid,cid,number,json.dumps(old['definition'])))
            elif op in ('save','publish'):
                if old['status']!='draft':raise Invalid('Published scorecards are immutable. Create a new version.')
                if value.get('revision')!=old['revision']:raise Invalid('This draft changed. Reload before editing.')
                body=definition(value.get('definition'),publish=op=='publish')
                store.db.execute('UPDATE sc_versions SET payload=?,revision=revision+1 WHERE id=?',(json.dumps(body),vid))
                if op=='publish':
                    store.db.execute("UPDATE sc_versions SET status='retired' WHERE card_id=? AND status='live'",(cid,))
                    store.db.execute("UPDATE sc_versions SET status='live',published_by=?,published_at=? WHERE id=?",(actor,store.clock(),vid))
                    store.db.execute("INSERT OR REPLACE INTO meta VALUES ('scorecards_active',?)",(cid,))
            else:raise Invalid('Unsupported scorecard operation.')
        store.db.execute('INSERT INTO sc_audit VALUES (?,?,?,?,?)',(uuid.uuid4().hex,actor,store.clock(),op,vid))
    return {'id':vid}


def sync_groups(store,dataset):
    initialize(store)
    with store.db:
        store.db.execute('BEGIN IMMEDIATE')
        active=store.db.execute("SELECT v.id FROM sc_versions v JOIN meta m ON m.value=v.card_id AND m.key='scorecards_active' WHERE v.status='live'").fetchone()
        if not active:return
        key='scorecards_sequence_'+dataset
        store.db.execute('INSERT OR IGNORE INTO meta VALUES (?,?)',(key,'0'))
        seq=int(store.db.execute('SELECT value FROM meta WHERE key=?',(key,)).fetchone()[0])
        salt=store.db.execute("SELECT value FROM meta WHERE key='scorecards_sampling_seed'").fetchone()[0]
        started=store.db.execute("SELECT value FROM meta WHERE key='scorecards_started_at'").fetchone()[0]
        rows=store.db.execute('SELECT f.id,f.created_at,f.payload FROM finding_versions f JOIN candidates c ON c.id=f.candidate_id WHERE c.dataset=? AND f.version=(SELECT MAX(v.version) FROM finding_versions v WHERE v.candidate_id=f.candidate_id) AND NOT EXISTS(SELECT 1 FROM sc_groups g WHERE g.finding_id=f.id) AND NOT EXISTS(SELECT 1 FROM finding_withdrawals w WHERE w.finding_id=f.id) ORDER BY f.created_at,f.rowid',(dataset,)).fetchall()
        for row in rows:
            slot=int(hashlib.sha256((salt+dataset+str(seq//5)).encode()).hexdigest(),16)%5
            store.db.execute('INSERT INTO sc_groups VALUES (?,?,?,?,?,?,?)',(uuid.uuid4().hex,row[0],active[0],2 if seq%5==slot else 1,seq,store.clock(),int(row['created_at']>=started and not json.loads(row['payload']).get('agent',{}).get('revises'))))
            seq+=1
        store.db.execute('UPDATE meta SET value=? WHERE key=?',(str(seq),key))


def withdraw_unstarted(store,fid,actor,reason):
    """Explicit maintenance action; never discard a teammate's review work."""
    initialize(store)
    actor=text(actor,'actor',100);reason=text(reason,'withdrawal reason',1000)
    with store.db:
        store.db.execute('BEGIN IMMEDIATE')
        row=store.db.execute('SELECT candidate_id,version FROM finding_versions WHERE id=?',(fid,)).fetchone()
        if not row:raise Invalid('Brief not found.')
        latest=store.db.execute('SELECT MAX(version) FROM finding_versions WHERE candidate_id=?',(row['candidate_id'],)).fetchone()[0]
        if row['version']!=latest:raise Invalid('Only the latest brief can be withdrawn.')
        for table in ('research_runs','exp_batches'):
            if store.db.execute('SELECT 1 FROM sqlite_master WHERE name=?',(table,)).fetchone() and store.db.execute('SELECT 1 FROM '+table+" WHERE status='RUNNING'").fetchone():raise Invalid('Wait for active research to finish.')
        g=store.db.execute('SELECT id FROM sc_groups WHERE finding_id=?',(fid,)).fetchone()
        if g:
            for table in ('sc_assignments','sc_drafts','sc_submissions'):
                if store.db.execute('SELECT 1 FROM '+table+' WHERE group_id=?',(g[0],)).fetchone():raise Invalid('A teammate has started reviewing this brief. Finish or resolve that review first.')
        store.db.execute('INSERT OR IGNORE INTO finding_withdrawals VALUES (?,?,?,?)',(fid,store.clock(),actor,reason))
        if g:store.db.execute('DELETE FROM sc_groups WHERE id=?',(g[0],))


def group(store,fid):
    r=store.db.execute('SELECT * FROM sc_groups WHERE finding_id=?',(fid,)).fetchone()
    if not r:raise Invalid('Open Review briefs first to assign a scorecard.')
    return dict(r)


def submissions(store,gid):
    return [dict(r,answers=json.loads(r['payload'])) for r in store.db.execute('SELECT * FROM sc_submissions WHERE group_id=? ORDER BY created_at,id',(gid,))]


def pending(store):
    return {r[0] for r in store.db.execute('SELECT g.finding_id FROM sc_groups g LEFT JOIN sc_submissions s ON s.group_id=g.id GROUP BY g.id HAVING COUNT(s.id)<g.required')}


def guard_revision(store,cid):
    if not enabled() or not store.db.execute("SELECT 1 FROM sqlite_master WHERE name='sc_groups'").fetchone():return
    if store.db.execute('SELECT 1 FROM sc_groups g JOIN finding_versions f ON f.id=g.finding_id WHERE f.candidate_id=? AND (SELECT count(*) FROM sc_submissions s WHERE s.group_id=g.id)<g.required',(cid,)).fetchone():
        raise Invalid('Finish the assigned scorecard reviews before creating a new brief version.')


def summary(store,dataset,actor):
    sync_groups(store,dataset)
    return dict(enabled=True,identity=actor,local_fixture=actor.startswith('local:'),groups=[dict(r) for r in store.db.execute('''SELECT g.*,f.candidate_id,f.version AS brief_version,
        (SELECT count(*) FROM sc_submissions s WHERE s.group_id=g.id) AS completed,
        EXISTS(SELECT 1 FROM sc_submissions s WHERE s.group_id=g.id AND s.reviewer=?) AS mine,
        EXISTS(SELECT 1 FROM sc_assignments a WHERE a.group_id=g.id AND a.reviewer=?) AS claimed,
        (SELECT count(*) FROM sc_assignments a WHERE a.group_id=g.id) AS assigned
        FROM sc_groups g JOIN finding_versions f ON f.id=g.finding_id JOIN candidates c ON c.id=f.candidate_id WHERE c.dataset=? ORDER BY g.created_at,g.ordinal''',(actor,actor,dataset))])


def context(store,fid,actor,claim=False):
    initialize(store);g=group(store,fid)
    if claim:
        with store.db:
            store.db.execute('BEGIN IMMEDIATE')
            assigned=store.db.execute('SELECT reviewer FROM sc_assignments WHERE group_id=?',(g['id'],)).fetchall()
            if actor not in [r[0] for r in assigned]:
                if len(assigned)>=g['required']:raise Invalid('All review places are assigned. Wait for the completed reviews.')
                store.db.execute('INSERT INTO sc_assignments VALUES (?,?,?)',(g['id'],actor,store.clock()))
    rows=submissions(store,g['id']);complete=len(rows)>=g['required']
    d=store.db.execute('SELECT * FROM sc_drafts WHERE group_id=? AND reviewer=?',(g['id'],actor)).fetchone()
    own=next((s for s in rows if s['reviewer']==actor),None)
    v=version(store,g['version_id'])
    return dict(group=g,scorecard={k:x for k,x in v.items() if k!='payload'},identity=actor,completed=len(rows),complete=complete,
        assignments=[dict(reviewer=r['reviewer'],submitted=any(x['reviewer']==r['reviewer'] for x in rows)) for r in store.db.execute('SELECT reviewer FROM sc_assignments WHERE group_id=?',(g['id'],))],
        claimed=bool(store.db.execute('SELECT 1 FROM sc_assignments WHERE group_id=? AND reviewer=?',(g['id'],actor)).fetchone()),
        draft=json.loads(d['payload']) if d else {},draft_revision=d['revision'] if d else 0,
        submission=own,reviews=rows if complete else ([own] if own else []),
        corrections=[dict(r,answers=json.loads(r['payload'])) for r in store.db.execute('SELECT * FROM sc_submission_history WHERE group_id=? AND (? OR reviewer=?) ORDER BY rowid',(g['id'],int(complete),actor))])


def answers(value,card,strict):
    incoming=value.get('answers',{})
    if not isinstance(incoming,dict) or set(incoming)-{q['key'] for q in card['questions']}:raise Invalid('Unexpected question answers.')
    out={};skip=False;length=0
    for q in card['questions']:
        a=incoming.get(q['key'],{})
        if not isinstance(a,dict):raise Invalid('Invalid answer.')
        val=a.get('value') or None
        if skip:out[q['key']]=dict(value='skipped',comment='',tags=[]);continue
        if val not in [None]+q['options']:raise Invalid('Invalid answer option.')
        comment=text(a.get('comment',''),'Comment',2000,optional=True);length+=len(comment)
        tags=a.get('tags',[])
        if not isinstance(tags,list) or any(t not in card['tags'] for t in tags) or len(set(tags))!=len(tags):raise Invalid('Choose valid root-cause tags.')
        if strict and not val:raise Invalid('Answer every required question.')
        if strict and val=='no' and (not comment or not tags):raise Invalid('Every No needs a comment and a root-cause tag.')
        out[q['key']]=dict(value=val,comment=comment,tags=tags if val=='no' else [])
        if q['gate'] and val=='no':skip=True
    if length>12000:raise Invalid('Keep combined comments within 12,000 characters.')
    decision='DROP' if skip else value.get('decision') or None
    if decision not in [None]+list(DECISIONS) or (strict and not decision):raise Invalid('Choose a research decision.')
    return dict(answers=out,decision=decision,gate_failed=skip)


def save_labels(store,fid,actor,value,submit=False):
    initialize(store);g=group(store,fid)
    with store.db:
        store.db.execute('BEGIN IMMEDIATE')
        if not store.db.execute('SELECT 1 FROM sc_assignments WHERE group_id=? AND reviewer=?',(g['id'],actor)).fetchone():raise Invalid('Start your review before saving.')
        if value.get('version_id')!=g['version_id']:raise Invalid('Scorecard version mismatch. Reload this review.')
        body=answers(value,version(store,g['version_id'])['definition'],submit)
        old=store.db.execute('SELECT * FROM sc_submissions WHERE group_id=? AND reviewer=?',(g['id'],actor)).fetchone()
        if old:
            if submit and json.loads(old['payload'])==body:return {'id':old['id'],'submitted':True}
            raise Invalid('This review is submitted and read-only.')
        draft=store.db.execute('SELECT revision FROM sc_drafts WHERE group_id=? AND reviewer=?',(g['id'],actor)).fetchone()
        rev=draft[0] if draft else 0
        if value.get('draft_revision')!=rev:raise Invalid('Your draft changed in another tab. Reload before saving.')
        if submit:
            sid=uuid.uuid4().hex
            store.db.execute('INSERT INTO sc_submissions VALUES (?,?,?,?,?)',(sid,g['id'],actor,store.clock(),json.dumps(body)))
            return dict(id=sid,submitted=True)
        store.db.execute('INSERT INTO sc_drafts VALUES (?,?,?,?) ON CONFLICT(group_id,reviewer) DO UPDATE SET revision=excluded.revision,payload=excluded.payload',(g['id'],actor,rev+1,json.dumps(body)))
        return dict(draft_revision=rev+1,submitted=False)


def protect_state(store,state):
    """Blindness is an API property, not merely a hidden UI panel."""
    hidden=pending(store)
    state['editorial']['comments']=[c for c in state['editorial']['comments'] if c['finding_id'] not in hidden]
    state['research_agent']['reviews']=[r for r in state['research_agent']['reviews'] if r['finding_id'] not in hidden]
    for run in state['research_agent']['runs']:
        for job in run.get('jobs',[]):job.pop('revision',None)
    return state


def revision_packet(store,fid,actor,reconciliation=''):
    initialize(store);g=group(store,fid);rows=submissions(store,g['id'])
    if len(rows)<g['required']:raise Invalid('Wait for all assigned reviewers before revising.')
    card=version(store,g['version_id'])['definition'];reconciliation=text(reconciliation,'Reconciliation',2000,optional=True)
    disagree=len(rows)>1 and any(rows[0]['answers']['answers'][q['key']]['value']!=rows[1]['answers']['answers'][q['key']]['value'] for q in card['questions'])
    if len({r['answers']['decision'] for r in rows})>1:disagree=True
    if disagree and not reconciliation:raise Invalid('Reviewers disagree. Explain how the revision should handle the disagreement.')
    return dict(group_id=g['id'],finding_id=fid,scorecard_version=g['version_id'],requested_by=actor,reconciliation=reconciliation,
        questions=card['questions'],submissions=[dict(id=r['id'],reviewer=r['reviewer'],**r['answers']) for r in rows])


def reviewer_consistency(rows, questions):
    """Use only completed, filtered, independent pairs from ONE scorecard version.

    Kappa cohorts never pool questions or different rater identities. Twenty
    comparable labels is a display minimum, not a reliability/significance test.
    """
    groups={};cohorts={};differences=[]
    excluded=dict(incomplete=0,non_independent=0,invalid_pair=0)
    by_question={q['key']:dict(key=q['key'],text=q['text'],equal=0,denominator=0,both_na=0,excluded=0) for q in questions}
    agreement=dict(equal=0,denominator=0,pairs=0,both_na=0)
    for row in rows:groups.setdefault(row['group_id'],[]).append(row)
    for rs in groups.values():
        if rs[0]['required']!=2:continue
        if len(rs)!=2:excluded['incomplete']+=1;continue
        if not all(r['independent'] for r in rs):excluded['non_independent']+=1;continue
        rs=sorted(rs,key=lambda r:r['reviewer'])
        reviewers=[r['reviewer'] for r in rs]
        if not all(reviewers) or reviewers[0]==reviewers[1]:excluded['invalid_pair']+=1;continue
        agreement['pairs']+=1;changed=[]
        for q in questions:
            a,b=[r['answers'][q['key']]['value'] for r in rs]
            stats=by_question[q['key']]
            key=(*reviewers,q['key'])
            cohort=cohorts.setdefault(key,dict(reviewers=reviewers,question_key=q['key'],question=q['text'],
                counts=dict(yes_yes=0,yes_no=0,no_yes=0,no_no=0),excluded=0))
            if a!=b:changed.append(dict(key=q['key'],values=[a,b]))
            if a==b=='na':stats['both_na']+=1;agreement['both_na']+=1
            if a not in ('yes','no') or b not in ('yes','no'):
                stats['excluded']+=1;cohort['excluded']+=1;continue
            stats['denominator']+=1;stats['equal']+=a==b
            agreement['denominator']+=1;agreement['equal']+=a==b
            cohort['counts'][a+'_'+b]+=1
        if changed or rs[0]['decision']!=rs[1]['decision']:
            differences.append(dict(finding_id=rs[0]['finding_id'],candidate_id=rs[0]['candidate_id'],title=rs[0]['title'],
                brief_version=rs[0]['brief_version'],submission_ids=[r['id'] for r in rs],questions=changed,
                decision_difference=rs[0]['decision']!=rs[1]['decision']))
    for c in cohorts.values():
        yy,yn,ny,nn=[c['counts'][k] for k in ('yes_yes','yes_no','no_yes','no_no')]
        n=yy+yn+ny+nn;c.update(denominator=n,equal=yy+nn,kappa=None,minimum=20)
        if n<20:c['status']='more_pairs_needed'
        elif not all((yy+yn,ny+nn,yy+ny,yn+nn)):c['status']='constant_answers'
        else:
            # Cohen's kappa: (observed - chance agreement) / (1 - chance).
            expected=((yy+yn)*(yy+ny)+(ny+nn)*(yn+nn))/(n*n)
            c.update(status='available',kappa=((yy+nn)/n-expected)/(1-expected))
    return agreement,dict(pairs=agreement['pairs'],excluded=excluded,questions=list(by_question.values()),
        differences=differences,cohorts=sorted(cohorts.values(),key=lambda c:(c['reviewers'],c['question_key'])))


def evals(store,dataset,filters):
    initialize(store)
    vid=filters.get('version_id')
    if not vid:raise Invalid('Choose one scorecard version.')
    card=version(store,vid)['definition'];rows=[]
    for key in ('from','to'):
        if filters.get(key):
            try: dt.date.fromisoformat(filters[key])
            except (TypeError,ValueError): raise Invalid('Use a valid date for '+key+'.')
    if filters.get('from') and filters.get('to') and filters['from']>filters['to']:raise Invalid('The start date must come before the end date.')
    for r in store.db.execute('''SELECT s.*,g.finding_id,g.required,g.independent,f.candidate_id,f.version AS brief_version,f.payload AS brief_payload
        FROM sc_submissions s JOIN sc_groups g ON g.id=s.group_id JOIN finding_versions f ON f.id=g.finding_id JOIN candidates c ON c.id=f.candidate_id
        WHERE c.dataset=? AND g.version_id=? AND (SELECT count(*) FROM sc_submissions x WHERE x.group_id=g.id)>=g.required ORDER BY s.created_at DESC,s.id''',(dataset,vid)):
        if dataset=='live' and r['reviewer'].startswith('local:'):continue
        row=dict(r);body=json.loads(row.pop('payload'));brief=json.loads(row.pop('brief_payload'));item=store.get(row['candidate_id'])['latest']
        if filters.get('reviewer') and row['reviewer']!=filters['reviewer']:continue
        if filters.get('feed') and filters['feed'] not in item.get('feed_ids',[]):continue
        if filters.get('from') and row['created_at'][:10]<filters['from']:continue
        if filters.get('to') and row['created_at'][:10]>filters['to']:continue
        agent=brief.get('agent',{})
        if filters.get('model') and (agent.get('model') or 'human')!=filters['model']:continue
        if filters.get('prompt_hash') and (agent.get('prompt_hash') or 'unrecorded')!=filters['prompt_hash']:continue
        row.update(body,title=item.get('title',brief['headline']),feed_ids=item.get('feed_ids',[]),model=agent.get('model'),prompt_hash=agent.get('prompt_hash'),provider=agent.get('provider'),lesson_ids=agent.get('lesson_ids',[]))
        rows.append(row)
    metrics={}
    for key in METRICS:
        q=next((q for q in card['questions'] if q['metric_key']==key),None)
        vals=[r['answers'][q['key']]['value'] for r in rows] if q else []
        eligible=[v for v in vals if v in ('yes','no')]
        metrics[key]=dict(yes=eligible.count('yes'),no=eligible.count('no'),denominator=len(eligible),available=bool(q))
    keys={q['metric_key']:q['key'] for q in card['questions'] if q['metric_key']}
    fit=[]
    if all(k in keys for k in ('story_relevance','story_format')):
        fit=[[r['answers'][keys[k]]['value'] for k in ('story_relevance','story_format')] for r in rows]
        fit=[v for v in fit if all(x in ('yes','no') for x in v)]
    metrics['creative_fit']=dict(yes=sum(v==['yes','yes'] for v in fit),denominator=len(fit))
    by_question=[]
    for q in card['questions']:
        vals=Counter(r['answers'][q['key']]['value'] for r in rows)
        by_question.append(dict(key=q['key'],text=q['text'],counts={v:vals[v] for v in ('yes','no','na','skipped')}))
    agreement,consistency=reviewer_consistency(rows,card['questions'])
    tag_counts=Counter();tag_briefs={}
    for r in rows:
        for a in r['answers'].values():
            for tag in a['tags']:
                tag_counts[tag]+=1;tag_briefs.setdefault(tag,set()).add(r['finding_id'])
    return dict(version_id=vid,rows=rows,questions=card['questions'],metrics=metrics,by_question=by_question,
        counts=dict(submissions=len(rows),briefs=len({r['finding_id'] for r in rows}),titles=len({r['candidate_id'] for r in rows}),gated=sum(r['gate_failed'] for r in rows)),
        agreement=agreement,consistency=consistency,
        error_tags=[dict(tag=k,answers=n,briefs=len(tag_briefs[k])) for k,n in sorted(tag_counts.items(),key=lambda kv:(-len(tag_briefs[kv[0]]),kv[0]))],
        note='Completed review groups only. Metrics grade human judgments about briefs, not audience outcomes. Local identities are software fixtures.' if dataset=='demo' else 'Completed review groups only. Metrics grade human judgments about briefs, not audience outcomes.')


def export_csv(data):
    out=io.StringIO();writer=csv.writer(out)
    writer.writerow(['finding_id','brief_version','scorecard_version','title','reviewer','submitted_at','decision','question','answer','comment','tags','provider','model','prompt_hash'])
    def safe(v):
        s=str(v or '')
        return "'"+s if s.lstrip().startswith(('=','+','-','@')) or s.startswith(('\t','\r','\n')) else s
    for r in data['rows']:
        for q in data['questions']:
            a=r['answers'][q['key']]
            writer.writerow([safe(x) for x in [r['finding_id'],r['brief_version'],data['version_id'],r['title'],r['reviewer'],r['created_at'],r['decision'],q['text'],a['value'],a['comment'],' | '.join(a['tags']),r.get('provider'),r.get('model'),r.get('prompt_hash')]])
    return out.getvalue()


def release_assignment(store,fid,actor,target,reason):
    initialize(store);g=group(store,fid)
    target=text(target,'Reviewer',200);reason=text(reason,'Reassignment reason',1000)
    with store.db:
        store.db.execute('BEGIN IMMEDIATE')
        if store.db.execute('SELECT 1 FROM sc_submissions WHERE group_id=? AND reviewer=?',(g['id'],target)).fetchone():raise Invalid('Submitted labels cannot be reassigned.')
        if not store.db.execute('SELECT 1 FROM sc_assignments WHERE group_id=? AND reviewer=?',(g['id'],target)).fetchone():raise Invalid('That review is no longer assigned.')
        store.db.execute('INSERT INTO sc_assignment_events VALUES (?,?,?,?,?,?)',(uuid.uuid4().hex,g['id'],actor,target,store.clock(),reason))
        store.db.execute('DELETE FROM sc_assignments WHERE group_id=? AND reviewer=?',(g['id'],target))
    return {'released':True}


def correct_labels(store,fid,actor,value):
    initialize(store);g=group(store,fid)
    reason=text(value.get('correction_reason'),'Correction reason',1000)
    with store.db:
        store.db.execute('BEGIN IMMEDIATE')
        if value.get('version_id')!=g['version_id']:raise Invalid('Scorecard version mismatch.')
        body=answers(value,version(store,g['version_id'])['definition'],True)
        old=store.db.execute('SELECT * FROM sc_submissions WHERE group_id=? AND reviewer=?',(g['id'],actor)).fetchone()
        if not old:raise Invalid('Submit your review before correcting it.')
        if old['id']!=value.get('submission_id'):
            prior=store.db.execute('SELECT superseded_by FROM sc_submission_history WHERE id=? AND reviewer=? AND group_id=?',(value.get('submission_id'),actor,g['id'])).fetchone()
            if prior and prior[0]==old['id'] and json.loads(old['payload'])==body:return {'id':old['id'],'submitted':True}
            raise Invalid('This review changed. Reload before correcting it.')
        if store.db.execute("SELECT 1 FROM sqlite_master WHERE name='research_runs'").fetchone():
            for run in store.db.execute("SELECT payload FROM research_runs WHERE status NOT IN ('FAILED','INTERRUPTED')"):
                if json.loads(run[0]).get('evaluation_group')==g['id']:raise Invalid('These labels already informed a revision. Review the newer brief instead.')
        sid=uuid.uuid4().hex
        store.db.execute('INSERT INTO sc_submission_history VALUES (?,?,?,?,?,?,?)',(old['id'],g['id'],actor,old['created_at'],old['payload'],sid,reason))
        if len(submissions(store,g['id']))>=g['required']:
            store.db.execute('UPDATE sc_groups SET independent=0 WHERE id=?',(g['id'],))
        store.db.execute('DELETE FROM sc_submissions WHERE id=?',(old['id'],))
        store.db.execute('INSERT INTO sc_submissions VALUES (?,?,?,?,?)',(sid,g['id'],actor,store.clock(),json.dumps(body)))
    return {'id':sid,'submitted':True}
