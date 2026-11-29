"""Human-curated reference titles and bounded discovery coverage checks. No paid work."""
import datetime as dt
import ipaddress
import json
import urllib.parse
import uuid
from .core import Invalid, parse_time, text

SCHEMA='''
CREATE TABLE IF NOT EXISTS recall_checks(
 id TEXT PRIMARY KEY,parent_id TEXT,revision INTEGER NOT NULL,status TEXT NOT NULL,
 created_at TEXT NOT NULL,updated_at TEXT NOT NULL,created_by TEXT NOT NULL,
 definition TEXT NOT NULL,frozen_at TEXT,finalized_at TEXT,finalized_by TEXT,coverage_note TEXT NOT NULL);
CREATE TABLE IF NOT EXISTS recall_pool(
 id TEXT PRIMARY KEY,check_id TEXT NOT NULL REFERENCES recall_checks(id) ON DELETE CASCADE,
 observation_id TEXT REFERENCES observations(id) ON DELETE SET NULL,
 candidate_id TEXT REFERENCES candidates(id) ON DELETE SET NULL);
CREATE TABLE IF NOT EXISTS recall_labels(
 check_id TEXT NOT NULL REFERENCES recall_checks(id) ON DELETE CASCADE,entry_id TEXT NOT NULL,
 status TEXT NOT NULL,pool_id TEXT REFERENCES recall_pool(id) ON DELETE CASCADE,
 reason TEXT NOT NULL,actor TEXT NOT NULL,updated_at TEXT NOT NULL,PRIMARY KEY(check_id,entry_id));
'''

def initialize(store):
    store.db.executescript(SCHEMA)
    with store.db:
        store.db.execute("INSERT OR IGNORE INTO meta VALUES ('recall_schema','1')")
        if store.db.execute("SELECT value FROM meta WHERE key='recall_schema'").fetchone()[0]!='1':raise Invalid('Unsupported recall schema.')

def url_key(value):
    value=text(value,'Reference URL',2000)
    try:
        p=urllib.parse.urlsplit(value);host=(p.hostname or '').lower();port=p.port
        if p.scheme not in ('https','http') or not host or p.username or p.password or port not in (None,80,443):raise ValueError()
        if host=='localhost' or host.endswith(('.local','.localhost')) or '.' not in host:raise ValueError()
        try:
            if not ipaddress.ip_address(host).is_global:raise ValueError()
        except ValueError as e:
            if host.replace('.','').isdigit() or ':' in host:raise e
        query=urllib.parse.parse_qsl(p.query,keep_blank_values=True)
        query=sorted((k,v) for k,v in query if not k.lower().startswith('utm_') and k.lower() not in ('fbclid','gclid'))
        return host+(p.path or '/')+('?' + urllib.parse.urlencode(query) if query else '')
    except (ValueError,UnicodeError):raise Invalid('Use a public http or https title URL without login details or a custom port.')

def day(value):
    try:
        d=dt.date.fromisoformat(value)
        if str(d)!=value:raise ValueError()
        return d
    except (TypeError,ValueError):raise Invalid('Use dates in YYYY-MM-DD format.')

def definition(store,value):
    feed=text(value.get('feed_id'),'Feed',100)
    if feed not in {r[0] for r in store.db.execute('SELECT id FROM feed_definitions')}:raise Invalid('Choose an existing research feed.')
    start=day(value.get('start'));end=day(value.get('end'))
    if start>end:raise Invalid('The start date must come before the end date.')
    entries=value.get('entries')
    if not isinstance(entries,list) or not 1<=len(entries)<=100:raise Invalid('Add between 1 and 100 reference titles.')
    seen=set();clean=[]
    for entry in entries:
        if not isinstance(entry,dict):raise Invalid('Each title needs a name, URL and relevance reason.')
        url=text(entry.get('url'),'Reference URL',2000);key=url_key(url)
        if key in seen:raise Invalid('The reference list contains a duplicate title URL.')
        seen.add(key);clean.append(dict(id=uuid.uuid4().hex,title=text(entry.get('title'),'Title',200),url=url,
            reason=text(entry.get('reason'),'Why should discovery find this title?',500)))
    return dict(name=text(value.get('name'),'Reference list name',120),feed_id=feed,start=str(start),end=str(end),
        scope=text(value.get('scope'),'Selection criteria and how this list was assembled',1500),entries=clean)

def get(store,rid):
    row=store.db.execute('SELECT * FROM recall_checks WHERE id=?',(rid,)).fetchone()
    if not row:raise Invalid('Reference check not found or removed.')
    return dict(row)

def expire(store):
    # A missing frozen observation invalidates the whole check, not its denominator.
    cutoff=(parse_time(store.clock())-dt.timedelta(days=29)).isoformat().replace('+00:00','Z')
    with store.db:
        for row in store.db.execute("SELECT id FROM recall_checks WHERE status IN ('CHECKING','FINAL') AND (frozen_at<? OR EXISTS(SELECT 1 FROM recall_pool p LEFT JOIN observations o ON o.id=p.observation_id WHERE p.check_id=recall_checks.id AND (p.observation_id IS NULL OR p.candidate_id IS NULL OR o.observed_at<?)))",(cutoff,cutoff)).fetchall():
            store.db.execute("UPDATE recall_checks SET status='EXPIRED',revision=revision+1,coverage_note='' WHERE id=?",(row['id'],))
            store.db.execute('DELETE FROM recall_labels WHERE check_id=?',(row['id'],))
            store.db.execute('DELETE FROM recall_pool WHERE check_id=?',(row['id'],))

def pool_rows(store,rid):
    return [dict(id=r['id'],candidate_id=r['candidate_id'],observation_id=r['observation_id'],observed_at=r['observed_at'],
        title=json.loads(r['payload']).get('title','Untitled'),url=json.loads(r['payload']).get('url','')) for r in store.db.execute('''SELECT p.*,o.observed_at,o.payload FROM recall_pool p JOIN observations o ON o.id=p.observation_id WHERE p.check_id=? ORDER BY o.observed_at,p.id''',(rid,))]

def detail(store,rid):
    initialize(store);expire(store);r=get(store,rid);d=json.loads(r.pop('definition'));r['definition']=d
    pool=pool_rows(store,rid);labels={x['entry_id']:dict(x) for x in store.db.execute('SELECT * FROM recall_labels WHERE check_id=?',(rid,))}
    counts={k:0 for k in ('FOUND','MISSED','UNCHECKED')}
    r['entries']=[]
    for entry in d['entries']:
        status=labels.get(entry['id'],dict(status='UNCHECKED',reason='',actor='',pool_id=None))
        counts[status['status']]+=1;r['entries'].append(dict(entry,assessment=status))
    r.update(pool=pool,counts=counts,denominator=len(d['entries']),recall=counts['FOUND']/len(d['entries']) if r['status']=='FINAL' else None)
    r['retrospective']=bool(r['frozen_at'] and r['frozen_at'][:10]>d['end'])
    return r

def listing(store):
    initialize(store);expire(store)
    return [dict(id=r['id'],revision=r['revision'],status=r['status'],name=json.loads(r['definition'])['name'],feed_id=json.loads(r['definition'])['feed_id'],created_at=r['created_at']) for r in store.db.execute('SELECT * FROM recall_checks ORDER BY created_at DESC,rowid DESC')]

def edit(store,actor,value):
    from .feeds import initialize as initialize_feeds
    initialize(store);initialize_feeds(store);expire(store);op=value.get('operation')
    with store.db:
        store.db.execute('BEGIN IMMEDIATE')
        if op=='create':
            d=definition(store,value);rid=uuid.uuid4().hex
            store.db.execute('INSERT INTO recall_checks VALUES (?,?,1,?,?,?,?,?,NULL,NULL,NULL,?)',(rid,None,'DRAFT',store.clock(),store.clock(),actor,json.dumps(d),''))
            return dict(id=rid)
        r=get(store,value.get('id'))
        if type(value.get('revision')) is not int or value['revision']!=r['revision']:raise Invalid('This check changed. Reload it before saving.')
        rid=r['id'];d=json.loads(r['definition'])
        if op=='clone':
            newid=uuid.uuid4().hex
            store.db.execute('INSERT INTO recall_checks VALUES (?,?,1,?,?,?,?,?,NULL,NULL,NULL,?)',(newid,rid,'DRAFT',store.clock(),store.clock(),actor,json.dumps(d),''))
            return dict(id=newid)
        if op=='delete':
            store.db.execute('DELETE FROM recall_checks WHERE id=?',(rid,));return dict(deleted=True)
        if op=='save':
            if r['status']!='DRAFT':raise Invalid('The reference list is frozen. Copy it to make a new check.')
            d=definition(store,value);store.db.execute('UPDATE recall_checks SET definition=? WHERE id=?',(json.dumps(d),rid))
        elif op=='freeze':
            if r['status']!='DRAFT':raise Invalid('This reference list is already frozen.')
            today=parse_time(store.clock()).date();start=day(d['start']);end=day(d['end'])
            if end>=today or start<=today-dt.timedelta(days=29):raise Invalid('Choose completed UTC days within the last 28 days so the whole window is retained.')
            # Snapshot only actual live title observations in this feed/window.
            rows=[];seen=set()
            for o in store.db.execute("SELECT o.* FROM observations o JOIN candidates c ON c.id=o.candidate_id WHERE c.dataset='live' AND julianday(o.observed_at)>=julianday(?) AND julianday(o.observed_at)<julianday(?) ORDER BY o.observed_at,o.id",(d['start']+'T00:00:00Z',str(end+dt.timedelta(days=1))+'T00:00:00Z')):
                item=json.loads(o['payload'])
                if item.get('origin') not in ('catalog_title','youtube_api') or d['feed_id'] not in item.get('feed_ids',[]):continue
                try:key=url_key(item.get('url'))
                except Invalid:continue
                if key in seen:continue
                seen.add(key);pid=uuid.uuid4().hex
                store.db.execute('INSERT INTO recall_pool VALUES (?,?,?,?)',(pid,rid,o['id'],o['candidate_id']));rows.append((pid,key))
            if not rows:raise Invalid('No retained title observations in this feed and period. Collect data or choose another window; an empty collection is not a measured zero recall.')
            for entry in d['entries']:
                pid=next((pid for pid,key in rows if key==url_key(entry['url'])),None)
                status='FOUND' if pid else 'UNCHECKED'
                store.db.execute('INSERT INTO recall_labels VALUES (?,?,?,?,?,?,?)',(rid,entry['id'],status,pid,'Exact title URL match.' if pid else '',actor,store.clock()))
            store.db.execute("UPDATE recall_checks SET status='CHECKING',frozen_at=? WHERE id=?",(store.clock(),rid))
        elif op=='label':
            if r['status']!='CHECKING':raise Invalid('Only an open check can change matches.')
            eid=value.get('entry_id')
            if eid not in {e['id'] for e in d['entries']}:raise Invalid('Choose a reference title in this check.')
            status=value.get('status');pid=value.get('pool_id') if status=='FOUND' else None
            if status not in ('FOUND','MISSED','UNCHECKED'):raise Invalid('Choose found, missed or unchecked.')
            reason=text(value.get('reason'),'Match or missing-title explanation',1000) if status!='UNCHECKED' else ''
            if pid:
                if not store.db.execute('SELECT 1 FROM recall_pool WHERE id=? AND check_id=? AND observation_id IS NOT NULL',(pid,rid)).fetchone():raise Invalid('Choose an observation from the frozen discovery results.')
                if store.db.execute("SELECT 1 FROM recall_labels WHERE check_id=? AND pool_id=? AND entry_id!=? AND status='FOUND'",(rid,pid,eid)).fetchone():raise Invalid('That discovery title already matches another reference title.')
            elif status=='FOUND':raise Invalid('A found title needs a retained discovery observation.')
            store.db.execute('UPDATE recall_labels SET status=?,pool_id=?,reason=?,actor=?,updated_at=? WHERE check_id=? AND entry_id=?',(status,pid,reason,actor,store.clock(),rid,eid))
        elif op=='finalize':
            if r['status']!='CHECKING':raise Invalid('Only an open check can be finalized.')
            if store.db.execute("SELECT 1 FROM recall_labels WHERE check_id=? AND status='UNCHECKED'",(rid,)).fetchone():raise Invalid('Check every unmatched title before calculating recall.')
            if value.get('coverage_confirmed') is not True:raise Invalid('Confirm that you checked collection coverage for this feed and period.')
            note=text(value.get('coverage_note'),'Collection coverage and known limits',1500)
            store.db.execute("UPDATE recall_checks SET status='FINAL',coverage_note=?,finalized_at=?,finalized_by=? WHERE id=?",(note,store.clock(),actor,rid))
        else:raise Invalid('Unknown reference-check action.')
        store.db.execute('UPDATE recall_checks SET revision=revision+1,updated_at=? WHERE id=?',(store.clock(),rid))
    return dict(id=rid)
