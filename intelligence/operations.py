"""Team workload and in-app reports. No messages, provider calls or source collection."""
import datetime as dt
import json
import re
import uuid
from .core import Invalid, parse_time, text
from . import scorecards, improvements, followups, recall, eligibility

DEFAULTS=dict(auto_assign=False,weekly_reports=False,due_days=3,max_open=5)
SCHEMA='''
CREATE TABLE IF NOT EXISTS review_roster(email TEXT PRIMARY KEY,active INTEGER NOT NULL,updated_by TEXT NOT NULL,updated_at TEXT NOT NULL);
CREATE TABLE IF NOT EXISTS review_ops_events(id TEXT PRIMARY KEY,actor TEXT NOT NULL,created_at TEXT NOT NULL,payload TEXT NOT NULL);
CREATE TABLE IF NOT EXISTS quality_reports(id TEXT PRIMARY KEY,created_at TEXT NOT NULL,period_key TEXT NOT NULL UNIQUE,payload TEXT NOT NULL);
CREATE TABLE IF NOT EXISTS quality_report_sources(report_id TEXT NOT NULL REFERENCES quality_reports(id) ON DELETE CASCADE,submission_id TEXT NOT NULL REFERENCES sc_submissions(id) ON DELETE CASCADE,PRIMARY KEY(report_id,submission_id));
'''

def initialize(store):
    scorecards.initialize(store);store.db.executescript(SCHEMA);followups.initialize(store);recall.initialize(store);eligibility.initialize(store)
    with store.db:
        store.db.execute("INSERT OR IGNORE INTO meta VALUES ('review_ops_schema','1')")
        if store.db.execute("SELECT value FROM meta WHERE key='review_ops_schema'").fetchone()[0]!='1':raise Invalid('Unsupported review operations schema.')

def settings(store):
    row=store.db.execute("SELECT value FROM meta WHERE key='review_ops'").fetchone()
    return dict(DEFAULTS,**(json.loads(row[0]) if row else {}))

def configure(store,actor,value,hosted=False):
    initialize(store)
    with store.db:
        store.db.execute('BEGIN IMMEDIATE')
        if value.get('operation')=='member':
            email=text(value.get('email'),'Team email',100).casefold()
            if not re.fullmatch(r'[^\s@]+@[^\s@]+\.[^\s@]+',email) or (hosted and not email.endswith('@houseofblueberry.com')):raise Invalid('Use a team email at houseofblueberry.com.')
            if type(value.get('active')) is not bool:raise Invalid('Choose active or paused.')
            store.db.execute('INSERT INTO review_roster VALUES (?,?,?,?) ON CONFLICT(email) DO UPDATE SET active=excluded.active,updated_by=excluded.updated_by,updated_at=excluded.updated_at',(email,int(value['active']),actor,store.clock()))
        elif value.get('operation')=='settings':
            cfg=settings(store)
            for k in ('auto_assign','weekly_reports'):
                if type(value.get(k)) is not bool:raise Invalid('Choose whether '+k.replace('_',' ')+' is enabled.')
                cfg[k]=value[k]
            for k,maximum in [('due_days',14),('max_open',50)]:
                n=value.get(k)
                if type(n) is not int or not 1<=n<=maximum:raise Invalid('Invalid '+k.replace('_',' ')+'.')
                cfg[k]=n
            store.db.execute("INSERT OR REPLACE INTO meta VALUES ('review_ops',?)",(json.dumps(cfg),))
        else:raise Invalid('Unknown team setting.')
        store.db.execute('INSERT INTO review_ops_events VALUES (?,?,?,?)',(uuid.uuid4().hex,actor,store.clock(),json.dumps(value)))
    return {'saved':True}

def allocate(store,actor='system',automatic=False):
    initialize(store);scorecards.sync_groups(store,'live');cfg=settings(store)
    if automatic and not cfg['auto_assign']:return {'assigned':0}
    count=0
    with store.db:
        store.db.execute('BEGIN IMMEDIATE')
        members=[r[0] for r in store.db.execute('SELECT email FROM review_roster WHERE active=1 ORDER BY email')]
        # Never displace an existing claim, draft or submission; fill empty places only.
        for g in store.db.execute('''SELECT g.* FROM sc_groups g JOIN finding_versions f ON f.id=g.finding_id JOIN candidates c ON c.id=f.candidate_id
            WHERE c.dataset='live' AND f.version=(SELECT MAX(version) FROM finding_versions WHERE candidate_id=f.candidate_id) ORDER BY g.ordinal''').fetchall():
            assigned={r[0] for r in store.db.execute('SELECT reviewer FROM sc_assignments WHERE group_id=?',(g['id'],))}
            while len(assigned)<g['required']:
                loads=[]
                for email in members:
                    if email in assigned:continue
                    load=store.db.execute('SELECT count(*) FROM sc_assignments a WHERE reviewer=? AND NOT EXISTS(SELECT 1 FROM sc_submissions s WHERE s.group_id=a.group_id AND s.reviewer=a.reviewer)',(email,)).fetchone()[0]
                    last=store.db.execute('SELECT MAX(created_at) FROM sc_assignments WHERE reviewer=?',(email,)).fetchone()[0] or ''
                    if load<cfg['max_open']:loads.append((load,last,email))
                if not loads:break
                email=min(loads)[2]
                store.db.execute('INSERT INTO sc_assignments VALUES (?,?,?)',(g['id'],email,store.clock()))
                store.db.execute('INSERT INTO sc_assignment_events VALUES (?,?,?,?,?,?)',(uuid.uuid4().hex,g['id'],actor,email,store.clock(),'Allocated empty review place'))
                assigned.add(email);count+=1
    return {'assigned':count}

def purge_reports(store):
    cutoff=(parse_time(store.clock())-dt.timedelta(days=29)).isoformat().replace('+00:00','Z')
    with store.db:
        for r in store.db.execute('SELECT * FROM quality_reports').fetchall():
            payload=json.loads(r['payload'])
            n=store.db.execute('SELECT count(*) FROM quality_report_sources WHERE report_id=?',(r['id'],)).fetchone()[0]
            if r['created_at']<cutoff or n!=payload['counts']['submissions']:store.db.execute('DELETE FROM quality_reports WHERE id=?',(r['id'],))

def generate_report(store,start,end,actor='system',replace=False):
    initialize(store);purge_reports(store)
    vid=store.db.execute("SELECT v.id FROM sc_versions v JOIN meta m ON m.value=v.card_id AND m.key='scorecards_active' WHERE v.status='live'").fetchone()[0]
    result=improvements.report(store,'live',dict(version_id=vid,**{'from':start,'to':end}));data=result['evaluations']
    key=start+':'+end+':'+vid
    # Store no copied source passages, title text or free-form reviewer comments.
    body=dict(start=start,end=end,scorecard_version=vid,generated_by=actor,counts=data['counts'],metrics=data['metrics'],agreement=data['agreement'],issues=data['error_tags'][:3],note=data['note'])
    with store.db:
        store.db.execute('BEGIN IMMEDIATE')
        old=store.db.execute('SELECT id FROM quality_reports WHERE period_key=?',(key,)).fetchone()
        if old and not replace:return {'id':old[0],'existing':True}
        rid=old[0] if old else uuid.uuid4().hex
        if old:
            store.db.execute('DELETE FROM quality_report_sources WHERE report_id=?',(rid,))
            store.db.execute('UPDATE quality_reports SET created_at=?,payload=? WHERE id=?',(store.clock(),json.dumps(body),rid))
        else:store.db.execute('INSERT INTO quality_reports VALUES (?,?,?,?)',(rid,store.clock(),key,json.dumps(body)))
        for r in data['rows']:store.db.execute('INSERT INTO quality_report_sources VALUES (?,?)',(rid,r['id']))
    return {'id':rid,'existing':False}

def tick(store):
    if not scorecards.enabled():return
    initialize(store);store.purge();purge_reports(store);allocate(store,automatic=True)
    if settings(store)['weekly_reports']:
        today=parse_time(store.clock()).date();monday=today-dt.timedelta(days=today.weekday())
        generate_report(store,str(monday-dt.timedelta(days=7)),str(monday-dt.timedelta(days=1)))
    with store.db:store.db.execute("INSERT OR REPLACE INTO meta VALUES ('review_ops_worker',?)",(json.dumps(dict(at=store.clock(),status='ok')),))

def state(store,actor):
    initialize(store);scorecards.sync_groups(store,'live');purge_reports(store);cfg=settings(store)
    rows=[]
    for r in store.db.execute('''SELECT g.id,g.finding_id,g.required,f.candidate_id,f.version FROM sc_groups g JOIN finding_versions f ON f.id=g.finding_id JOIN candidates c ON c.id=f.candidate_id WHERE c.dataset='live' AND (SELECT count(*) FROM sc_submissions s WHERE s.group_id=g.id)<g.required ORDER BY g.ordinal'''):
        row=dict(r);row['title']=store.get(r['candidate_id'])['latest']['title'];row['assignments']=[]
        for a in store.db.execute('SELECT * FROM sc_assignments WHERE group_id=?',(r['id'],)):
            done=bool(store.db.execute('SELECT 1 FROM sc_submissions WHERE group_id=? AND reviewer=?',(r['id'],a['reviewer'])).fetchone())
            due=parse_time(a['created_at'])+dt.timedelta(days=cfg['due_days'])
            row['assignments'].append(dict(reviewer=a['reviewer'],submitted=done,due_at=due.isoformat(),overdue=not done and due<parse_time(store.clock())))
        row['open_places']=max(0,r['required']-len(row['assignments']));rows.append(row)
    comparisons=[]
    if store.db.execute("SELECT 1 FROM sqlite_master WHERE name='exp_outputs'").fetchone():
        for r in store.db.execute("SELECT t.id,t.payload,count(o.id) AS waiting FROM exp_tests t JOIN exp_cases c ON c.test_id=t.id JOIN exp_outputs o ON o.case_id=c.id WHERE t.status='OPEN' AND o.status='READY' AND NOT EXISTS(SELECT 1 FROM exp_reviews v WHERE v.output_id=o.id AND v.submitted=1) GROUP BY t.id ORDER BY t.created_at"):
            comparisons.append(dict(id=r['id'],name=json.loads(r['payload'])['name'],waiting=r['waiting']))
    heartbeat=store.db.execute("SELECT value FROM meta WHERE key='review_ops_worker'").fetchone()
    return dict(identity=actor,followups=followups.listing(store,actor),settings=cfg,worker=json.loads(heartbeat[0]) if heartbeat else None,comparisons=comparisons,roster=[dict(r) for r in store.db.execute('SELECT * FROM review_roster ORDER BY email')],queue=rows,
        reports=[dict(id=r['id'],created_at=r['created_at'],**json.loads(r['payload'])) for r in store.db.execute('SELECT * FROM quality_reports ORDER BY created_at DESC,rowid DESC LIMIT 12')])


def report_markdown(store,rid):
    initialize(store);purge_reports(store)
    row=store.db.execute('SELECT payload FROM quality_reports WHERE id=?',(rid,)).fetchone()
    if not row:raise Invalid('Report expired or is not available.')
    r=json.loads(row[0])
    lines=['# Team quality summary','',r['start']+' to '+r['end']+' (UTC)', 'Scorecard: '+r['scorecard_version'],'',str(r['counts']['submissions'])+' completed scorecards across '+str(r['counts']['briefs'])+' brief versions.',r['note'],'']
    for key,m in r['metrics'].items():lines.append(key+': '+str(m['yes'])+' Yes / '+str(m['denominator'])+' eligible answers')
    lines+=['','## Recurring issues']
    for issue in r['issues']:
        import html
        lines.append('- '+html.escape(issue['tag'])+': '+str(issue['briefs'])+' affected brief versions')
    lines+=['','Human review measures only; this summary does not demonstrate audience demand. Source feedback remains in the original reviews.']
    return '\n'.join(lines)+'\n'
