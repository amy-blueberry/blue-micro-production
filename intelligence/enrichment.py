"""Bounded multi-source research. Measured attention is not viewing or audience demand."""
import datetime as dt
import json
import os
import re
import unicodedata
import urllib.parse
import urllib.request
import urllib.error
from .core import Invalid, text, parse_time
from . import web_collection, eligibility

DAILY_SEARCHES=int(os.environ.get('BUMPP_RESEARCH_DAILY_SEARCHES','6'))
DAILY_ATTENTION=int(os.environ.get('BUMPP_ATTENTION_DAILY_REQUESTS','10'))
# Public editorial pages only; no arbitrary-host fetching, login, video or PDF downloads.
SCENE_HOSTS={'a24films.com','netflix.com','bbc.com','bbc.co.uk','npr.org','rogerebert.com','vulture.com','avclub.com','dramabeans.com','soompi.com','variety.com','hollywoodreporter.com','theguardian.com','webtoons.com'}
LIMITATION='English Wikipedia article attention, all access methods, user traffic, worldwide. Not show views, search volume, target-audience demand, demographics or causal retention. Work-wide attention may include other seasons and news.'

def norm(s):return ' '.join(re.findall(r'\w+',unicodedata.normalize('NFKC',str(s)).casefold().replace('_',' ')))
def base_title(title):return re.sub(r'\s*:?\s*(?:s|season\s*)\d+\s*$','',title,flags=re.I).strip()
def safe_url(value,hosts=None):
    try:
        u=urllib.parse.urlsplit(value);host=(u.hostname or '').removeprefix('www.')
        if u.scheme!='https' or not host or u.username or u.password or u.port not in (None,443) or u.fragment or len(value)>2000:raise ValueError()
        if hosts is not None and host not in hosts:raise ValueError()
        if hosts is None and ('.' not in host or re.fullmatch(r'[\d.]+',host) or ':' in host):raise ValueError()
        if any(x in u.path.lower().split('/') for x in ('login','account','signin','settings','checkout')) or re.search(r'\.(pdf|mp4|mp3|zip)$',u.path,re.I):raise ValueError()
        return urllib.parse.urlunsplit((u.scheme,u.netloc,u.path,u.query,''))
    except (ValueError,TypeError):raise Invalid('Use a supported public HTTPS content link.') from None

def options(value,actor='Team'):
    if value is None:return {'mode':'basic'}
    if not isinstance(value,dict) or value.get('mode') not in ('basic','deep'):raise Invalid('Choose title-page research or deeper research.')
    if value['mode']=='basic':return {'mode':'basic'}
    result={'mode':'deep'}
    wiki=text(value.get('wikipedia_url',''),'Wikipedia URL',2000,optional=True)
    if wiki:
        wiki=safe_url(wiki,{'en.wikipedia.org'})
        if not urllib.parse.urlsplit(wiki).path.startswith('/wiki/') or urllib.parse.urlsplit(wiki).query:raise Invalid('Use an English Wikipedia article link.')
        article=urllib.parse.unquote(urllib.parse.urlsplit(wiki).path[6:])
        if not article or ':' in article or '/' in article:raise Invalid('Choose a title article, not a Wikipedia special page.')
        if value.get('wikipedia_confirmed') is not True:raise Invalid('Confirm the Wikipedia article represents this work; attention may cover the whole series.')
        result.update(wikipedia_url=wiki,wikipedia_confirmed_by=actor)
    t=value.get('transcript')
    if t:
        if not isinstance(t,dict) or t.get('confirmed') is not True:raise Invalid('Confirm the supplied transcript is for this title and can be used for internal research.')
        result['transcript']={'text':text(t.get('text'),'Transcript excerpt',18000),'url':safe_url(text(t.get('url'),'Transcript source URL',2000)),
            'label':text(t.get('label'),'Episode / excerpt description',180),'supplied_by':actor,'basis':'team_supplied_transcript'}
    return result

def remaining(store,bucket,limit):
    r=store.db.execute('SELECT used FROM budgets WHERE day=? AND bucket=?',(store.clock()[:10],bucket)).fetchone()
    return max(0,limit-(r[0] if r else 0))
def preflight(store,plans):
    deep=sum(p.get('mode')=='deep' for p in plans)
    pages=len(plans)+3*deep
    if remaining(store,'firecrawl_pages',web_collection.DAILY_PAGES)<pages:raise Invalid('Deeper research needs room for up to four page requests per title. Reduce the batch or wait for the daily reset. No request started.')
    if remaining(store,'research_searches',DAILY_SEARCHES)<deep*2:raise Invalid('Not enough deeper-research searches remain today. No request started.')
    if remaining(store,'attention_requests',DAILY_ATTENTION)<deep:raise Invalid('Not enough attention-data requests remain today. No request started.')

def request_json(url,body=None,key=None):
    headers={'Accept':'application/json','User-Agent':'BumppIntelligence/1.0 (https://intelligence.bumpp.gg; internal research)'}
    if body is not None:headers.update({'Content-Type':'application/json','Authorization':'Bearer '+key})
    req=urllib.request.Request(url,data=json.dumps(body).encode() if body is not None else None,headers=headers)
    class NoRedirect(urllib.request.HTTPRedirectHandler):
        def redirect_request(self,*args,**kwargs):return None
    try:
        with urllib.request.build_opener(NoRedirect).open(req,timeout=45) as r:raw=r.read(500001)
        if len(raw)>500000:raise Invalid('Evidence service response exceeded the size limit.')
        return json.loads(raw)
    except urllib.error.HTTPError as exc:raise Invalid('Evidence service returned HTTP %s; no automatic retry.'%exc.code) from None
    except (ValueError,urllib.error.URLError,OSError):raise Invalid('Evidence service did not return usable data; no automatic retry.') from None

def search(query,key):
    r=request_json('https://api.firecrawl.dev/v2/search',{'query':query,'limit':5,'sources':[{'type':'web'}],'timeout':30000},key)
    if not isinstance(r,dict) or r.get('success') is not True or not isinstance(r.get('data'),dict) or not isinstance(r['data'].get('web'),list):raise Invalid('Search returned no usable results.')
    return [x for x in r['data']['web'][:5] if isinstance(x,dict)]

def wiki_candidate(title,rows):
    found={}
    for r in rows:
        if not isinstance(r,dict):continue
        try:u=safe_url(r.get('url',''),{'en.wikipedia.org'})
        except Invalid:continue
        p=urllib.parse.urlsplit(u)
        if p.query or not p.path.startswith('/wiki/'):continue
        article=urllib.parse.unquote(p.path[6:]).replace('_',' ')
        # Exact work name plus an explicit media disambiguator. Bare names and multiple matches require confirmation.
        m=re.fullmatch(r'(.+?) \((?:\d{4} )?(film|TV series|television series|webcomic|web series)\)',article)
        if m and norm(m[1])==norm(base_title(title)):found[u]=article
    return next(iter(found)) if len(found)==1 else None

def attention(url,now,transport=None):
    end=parse_time(now).date()-dt.timedelta(days=2);start=end-dt.timedelta(days=13)
    article=urllib.parse.unquote(urllib.parse.urlsplit(url).path[6:])
    endpoint='https://wikimedia.org/api/rest_v1/metrics/pageviews/per-article/en.wikipedia.org/all-access/user/'+urllib.parse.quote(article,safe='')+'/daily/'+start.strftime('%Y%m%d')+'/'+end.strftime('%Y%m%d')
    data=(transport or request_json)(endpoint);items=data.get('items') if isinstance(data,dict) else None
    if not isinstance(items,list):raise Invalid('Article attention data is unavailable.')
    expected=[(start+dt.timedelta(days=i)).isoformat() for i in range(14)];points={}
    for row in items:
        if not isinstance(row,dict):raise Invalid('Attention data contains an invalid daily record.')
        stamp=row.get('timestamp','');v=row.get('views')
        if not isinstance(stamp,str) or not re.fullmatch(r'\d{8}00',stamp) or type(v) is not int or v<0:raise Invalid('Attention data contains an invalid daily count.')
        day=stamp[:4]+'-'+stamp[4:6]+'-'+stamp[6:8]
        if day in points or day not in expected or row.get('project') not in ('en.wikipedia','en.wikipedia.org') or row.get('access')!='all-access' or row.get('agent')!='user' or row.get('granularity')!='daily' or norm(row.get('article',''))!=norm(article):raise Invalid('Attention data does not match the requested article, window or population.')
        points[day]=v
    if sorted(points)!=expected:raise Invalid('Attention window is incomplete. Missing days are not zero views.')
    previous=sum(points[d] for d in expected[:7]);recent=sum(points[d] for d in expected[7:])
    return dict(status='collected',metric='Wikipedia article pageviews',article=article,url=url,api_url=endpoint,retrieved_at=now,
        start=expected[0],end=expected[-1],previous=previous,recent=recent,change_percent=round((recent-previous)*100/previous,1) if previous else None,
        series=[dict(date=d,views=points[d]) for d in expected],limitation=LIMITATION)

def identity_match(title,heading):
    season=lambda s:re.sub(r'\bs(\d+)\b',r'season \1',norm(s))
    n=season(title);h=season(heading)
    if n and (' '+n+' ') in (' '+h+' '):return True
    # A season-specific title must retain season identity for scene reports.
    return False

def add_source(evidence,body,url,kind,label,observed,limit=12000):
    from .research_agent import source_passages
    source_id='s'+str(len(evidence['sources'])+1)
    body=body[:limit]
    evidence['sources'].append(dict(id=source_id,url=url,kind=kind,label=label[:180],observed_at=observed,truncated=len(body)>=limit))
    for p in source_passages(body):
        p.update(id=source_id+'-'+p['id'],source_id=source_id,url=url,kind=kind,label=label[:180],observed_at=observed)
        evidence['passages'].append(p)
    evidence['text']+='\n\n'+body
    return source_id

def page_parts(page,url):
    if not isinstance(page,dict):raise Invalid('Source response is not a page.')
    meta=page.get('metadata') or {};body=page.get('markdown')
    if not isinstance(meta,dict) or not isinstance(body,str) or type(meta.get('statusCode',200)) is not int:raise Invalid('Source metadata or text is invalid.')
    if meta.get('statusCode',200)>=400:raise Invalid('Source returned an error page.')
    return meta,body,meta.get('url') or meta.get('sourceURL') or url

def enrich(store,cid,title,evidence,plan,fetcher=None,searcher=None,attention_transport=None):
    now=store.clock();key=web_collection.credential(store);searcher=searcher or search;fetcher=fetcher or web_collection.fetch_page
    evidence['sources']=[dict(id='s1',url=evidence['url'],kind='title_page',label=title,observed_at=evidence['observed_at'],truncated=evidence['truncated'])]
    for p in evidence['passages']:p.update(source_id='s1',url=evidence['url'],kind='title_page',label=title,observed_at=evidence['observed_at'])
    evidence.update(enrichment_version=1,collection_notes=[],attention=dict(status='unavailable',reason='No unambiguous title article found. Add a confirmed Wikipedia link in Research deeper.'))
    def query(q):
        eligibility.guard(store,cid);store.consume('research_searches',DAILY_SEARCHES)
        return searcher(q,key)
    wiki=plan.get('wikipedia_url')
    if not wiki:
        try:wiki=wiki_candidate(title,query('"'+base_title(title).replace('"','')+'" site:en.wikipedia.org (film OR "TV series" OR webcomic)'))
        except Invalid as exc:evidence['collection_notes'].append('Attention lookup: '+str(exc))
    if wiki:
        try:
            eligibility.guard(store,cid);store.consume('firecrawl_pages',web_collection.DAILY_PAGES)
            meta,body,final=page_parts(fetcher(wiki,key),wiki)
            if final.rstrip('/')!=wiki.rstrip('/') or meta.get('statusCode',200)>=400 or not isinstance(body,str) or len(body)<120:raise Invalid('Article identity page could not be verified.')
            if not identity_match(base_title(title),str(meta.get('title',''))+' '+body[:1000]):raise Invalid('Article text does not identify this title.')
            eligibility.guard(store,cid);store.consume('attention_requests',DAILY_ATTENTION)
            signal=attention(wiki,now,attention_transport)
            signal['identity_basis']='Team-confirmed work link' if plan.get('wikipedia_url') else 'Exact work title and media disambiguator; editorial verification still required'
            evidence['attention']=signal
            facts=json.dumps(signal,ensure_ascii=False)
            add_source(evidence,facts,signal['api_url'],'attention_series','Dated article attention · '+signal['article'],now,5000)
        except Invalid as exc:evidence['attention']=dict(status='unavailable',reason=str(exc))
    try:
        rows=query('"'+title.replace('"','')+'" (recap OR scene OR review) ('+' OR '.join('site:'+h for h in sorted(SCENE_HOSTS))+')')
        seen=set();attempts=0
        for r in rows:
            if attempts>=2:break
            if not isinstance(r,dict):continue
            try:url=safe_url(r.get('url',''),SCENE_HOSTS)
            except Invalid:continue
            if url in seen or url.rstrip('/')==evidence['url'].rstrip('/') or not identity_match(title,r.get('title','')):continue
            seen.add(url);attempts+=1
            try:
                eligibility.guard(store,cid);store.consume('firecrawl_pages',web_collection.DAILY_PAGES)
                meta,body,final=page_parts(fetcher(url,key),url)
                if safe_url(final,SCENE_HOSTS).rstrip('/')!=url.rstrip('/'):raise Invalid('Scene source redirected; identity needs review.')
                if meta.get('statusCode',200)>=400 or not isinstance(body,str) or len(body)<200 or not identity_match(title,str(meta.get('title',''))+' '+body[:700]):raise Invalid('Scene source did not return matching readable text.')
                if any(x in body[:1500].lower() for x in ('access denied','verify you are human','subscribe to continue','captcha')):raise Invalid('Scene source returned an access wall.')
                if not re.search(r'\b(episode|character|film|series|scene|dialogue|drama)\b',body[:12000],re.I):raise Invalid('Page does not identify narrative material.')
                # Search results and headings never prove transcript provenance. Public pages stay second-hand reports.
                add_source(evidence,body,url,'scene_report',str(meta.get('title') or r.get('title')),now)
            except Invalid as exc:evidence['collection_notes'].append('Scene source: '+str(exc))
    except Invalid as exc:evidence['collection_notes'].append('Scene search: '+str(exc))
    if plan.get('transcript'):
        t=plan['transcript'];add_source(evidence,t['text'],t['url'],'transcript',t['label']+' · supplied by '+t['supplied_by'],now,18000)
    if not any(p['kind'] in ('transcript','scene_report') for p in evidence['passages']):evidence['collection_notes'].append('No scene material retrieved. Add a transcript excerpt to examine actual dialogue and turns; no episode was watched.')
    return evidence

def citation(evidence,passage_id):
    p=next((p for p in evidence.get('passages',[]) if p['id']==passage_id),None)
    if not p or p['text'] not in evidence['text']:raise Invalid('Citation check failed: invalid source passage selection. No brief saved.')
    return dict(passage_id=p['id'],quote=p['text'],evidence_id=evidence['id'],url=p.get('url',evidence.get('url','')),retrieved_at=p.get('observed_at',evidence.get('observed_at')),source_kind=p.get('kind','title_page'),source_label=p.get('label','Title page'))

def scene_insights(value,evidence):
    if not isinstance(value,list) or len(value)>3:raise Invalid('Provide up to three cited scene insights.')
    result=[]
    for x in value:
        if not isinstance(x,dict):raise Invalid('Scene insight must be structured.')
        c=citation(evidence,x.get('passage_id'))
        if c['source_kind'] not in ('transcript','scene_report'):raise Invalid('Scene insights need transcript or scene-report evidence, not a title synopsis or attention count.')
        design={}
        if evidence.get('quality_contract'):
            if not isinstance(x.get('moment'),str) or x['moment'].strip() not in c['quote']:raise Invalid('Scene moment must be an exact source excerpt from one documented encounter. Put interpretations in mechanism, not moment.')
            from .research_quality import test_design
            design={'test_design':test_design(x.get('test_design'))}
            d=design['test_design'];x['disconfirming_test']='Proposed: '+d['comparison_a']+' versus '+d['comparison_b']+'. Observe: '+d['viewer_outcome']+'. Weakens: '+d['weakens']
        result.append(dict(source_excerpt=bool(evidence.get('quality_contract')),**design,**{k:text(x.get(k),k,650) for k in ('moment','mechanism','bumpp_application','alternative')},disconfirming_test=text(x.get('disconfirming_test'),'disconfirming test',1800 if design else 650),citation=c,
            basis='Transcript excerpt; text analysis only' if c['source_kind']=='transcript' else 'Second-hand scene report; verify against the episode'))
    return result

def coverage(e):
    if not e.get('enrichment_version'):return 'Title-page text only. No episodes or audiovisual material inspected.'
    kinds=[s['kind'] for s in e['sources']]
    return 'Title page plus %s scene report(s), %s supplied transcript excerpt(s); article attention %s. No video or audio inspected.'%(kinds.count('scene_report'),kinds.count('transcript'),e['attention']['status'])
