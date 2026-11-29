"""Research desk: loopback locally, verified Google IAP in hosted mode."""
import json
import re
import secrets
import urllib.parse
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from .core import COHORTS, Invalid, REPO, ROOT, ROUTES, WEIGHTS, config, now, text
from .store import Store
from .frameworks import listing as framework_list
from . import web_collection, findings, research_agent, editorial, scorecards, improvements, experiments, operations, followups, recall, eligibility

STATIC={'/':'index.html','/enrichment.js':'enrichment.js','/app.js':'app.js','/scorecards.js':'scorecards.js','/workspace.js':'workspace.js','/improvements.js':'improvements.js','/release2.js':'release2.js','/recall.js':'recall.js','/voice.js':'voice.js','/style.css':'style.css'}
TYPES={'.html':'text/html; charset=utf-8','.js':'text/javascript; charset=utf-8','.css':'text/css; charset=utf-8'}

def brief_markdown(brief):
    def clean(value):
        return str(value).replace('\r',' ').replace('\n',' ').replace('<','&lt;').replace('>','&gt;')
    lines=['# Bumpp Intelligence '+brief['kind']+' brief', '', '**Dataset: '+brief['dataset'].upper()+'** · '+brief['period'], '', brief['note'], '']
    if brief['dataset']=='demo':lines+=['**SYNTHETIC SOFTWARE DEMONSTRATION — not market findings.**','']
    if not brief['items']:lines+=['No new reviewed findings in this brief.','']
    for item in brief['items']:
        source=item['latest'];decision=item['decision']
        lines+=['## '+clean(source['title']),'', 'Source: '+clean(source.get('url') or 'Synthetic fixture'),
            'Observed: '+clean(source['observed_at']), 'Inspection: '+clean(source['inspection']),
            'Route: '+decision['route']+' (recommendation only; no execution authorized)',
            'Primary cohort: '+clean(decision['primary_cohort'] or 'Unassigned'),
            'Reviewer rationale: '+clean(decision['rationale']),
            'Confidence: '+clean(decision['confidence'])+'; sample: '+clean(decision['sample_size_note']),
            'Rights: '+decision['rights_status'],'']
        for kind,assessment in decision['assessment'].items():
            lines.append('- '+kind+': '+('Incomplete' if assessment['total'] is None else str(assessment['total'])+'/100')+'; '+clean(assessment['rationale']))
        lines+=['']
    lines+=['Source data may expire or change. Do not retain API-data exports beyond applicable storage limits.']
    return '\n'.join(lines)

def make_server(data_dir,port=8765):
    from .frameworks import initialize as init_frameworks
    initial=Store(data_dir);init_frameworks(initial);research_agent.initialize(initial,recover=True);experiments.initialize(initial,recover=True);operations.initialize(initial);initial.close()
    from . import cloud_auth
    hosted=cloud_auth.settings()
    token=secrets.token_urlsafe(32)
    class Handler(BaseHTTPRequestHandler):
        def log_message(self,*args):
            pass  # No URLs, notes, credentials or request bodies in access logs.

        def respond(self,status,body,ctype='application/json; charset=utf-8',download=None):
            payload=json.dumps(body,ensure_ascii=False).encode() if ctype.startswith('application/json') else body if isinstance(body,bytes) else body.encode()
            self.send_response(status)
            self.send_header('Content-Type',ctype)
            self.send_header('Content-Length',str(len(payload)))
            self.send_header('Cache-Control','no-store')
            self.send_header('X-Content-Type-Options','nosniff')
            self.send_header('Referrer-Policy','no-referrer')
            self.send_header('Content-Security-Policy',"default-src 'self'; script-src 'self'; style-src 'self'; img-src 'self' data:; connect-src 'self'; frame-ancestors 'none'; base-uri 'none'; form-action 'self'")
            if download:self.send_header('Content-Disposition','attachment; filename="'+download+'"')
            self.end_headers();self.wfile.write(payload)

        def permitted(self,mutate=False):
            allowed=urllib.parse.urlsplit(hosted[0]).netloc if hosted else '127.0.0.1:'+str(self.server.server_port)
            if hosted:
                try:
                    self.identity=cloud_auth.verify(self.headers.get('X-Goog-IAP-JWT-Assertion'), hosted[1])
                except Exception:
                    self.respond(401,{'error':'Sign in through the Bumpp Intelligence address.'});return False
            if self.headers.get('Host') != allowed:
                self.respond(403,{'error':'Open this local desk using its 127.0.0.1 address.'});return False
            origin=self.headers.get('Origin')
            if origin and origin!=(hosted[0] if hosted else 'http://'+allowed):
                self.respond(403,{'error':'Cross-origin access is blocked.'});return False
            if mutate and not secrets.compare_digest(self.headers.get('X-Desk-Token',''),token):
                self.respond(403,{'error':'Refresh the desk before submitting a change.'});return False
            return True

        def reviewer(self):
            return (getattr(self,'identity',None) or 'local:developer').casefold()

        def do_GET(self):
            if hosted and self.path=='/healthz':
                return self.respond(200,{'status':'ok'})
            if not self.permitted():return
            path=urllib.parse.urlsplit(self.path)
            if path.path in STATIC:
                file=ROOT/'static'/STATIC[path.path]
                return self.respond(200,file.read_bytes(),TYPES[file.suffix])
            store=Store(data_dir)
            try:
                store.purge()
                if path.path=='/api/state':
                    dataset=urllib.parse.parse_qs(path.query).get('dataset',['demo'])[0]
                    if dataset not in ['demo','live']:raise Invalid('Invalid dataset.')
                    cfg=config(store.dir)
                    runs=[dict(r) for r in store.db.execute('SELECT * FROM runs WHERE dataset=? ORDER BY started_at DESC,rowid DESC LIMIT 20',(dataset,))]
                    for r in runs:
                        r['counts']=json.loads(r['counts']);r['errors']=json.loads(r['errors'])
                    from .sources import listing
                    sources=listing(store)
                    from .feeds import listing as feed_list
                    registry={'feeds':feed_list(store)}
                    evaluation=scorecards.summary(store,dataset,self.reviewer()) if scorecards.enabled() else {'enabled':False}
                    body={'csrf':token,'dataset':dataset,'candidates':store.list(dataset),'runs':runs,
                        'briefs':[dict(r) for r in store.db.execute('SELECT * FROM briefs WHERE dataset=? ORDER BY created_at DESC',(dataset,))],
                        'findings':findings.listing(store,dataset),
                        'research_agent':research_agent.state(store),
                        'research_eligibility':eligibility.summary(store),
                        'editorial':editorial.listing(store),
                        'website_collection':web_collection.readiness(store),
                        'collection_previews':web_collection.history(store),
                        'frameworks':framework_list(store),
                        'registry_imports':[dict(r) for r in store.db.execute('SELECT digest,created_at,report FROM registry_imports ORDER BY created_at DESC')],
                        'performance_records':store.db.execute('SELECT count(*) FROM first_party_outcomes').fetchone()[0],
                        'sources':sources,'authority_panel':json.loads((REPO/'docs/production-engine/authority_panel.json').read_text())['panel'],'cohorts':COHORTS,'routes':ROUTES,'weights':WEIGHTS,'feeds':registry['feeds'],
                        'settings':{'live_enabled':cfg['live_collection_enabled'],'model_enabled':cfg['model']['enabled'],
                            'panel_configured':len(cfg['authority_channels']),'max_daily_requests':cfg['max_requests_per_day'],
                            'scheduler':'Not installed; explicit foreground worker available','production_authorized':False},
                        'deployment':{'hosted':bool(hosted),'identity':getattr(self,'identity',None)},'evaluations':evaluation,'now':now()}
                    self.respond(200,scorecards.protect_state(store,body) if scorecards.enabled() else body)
                elif path.path in ('/api/scorecards','/api/evaluations/context','/api/evals','/api/evals/export','/api/evals/report','/api/evals/report/export'):
                    if not scorecards.enabled():raise Invalid('Scorecards are disabled.')
                    params={k:v[0] for k,v in urllib.parse.parse_qs(path.query).items()}
                    if path.path=='/api/scorecards':result=scorecards.catalog(store)
                    elif path.path=='/api/evaluations/context':result=scorecards.context(store,params.get('finding_id'),self.reviewer())
                    else:
                        dataset=params.get('dataset','live')
                        if dataset not in ('live','demo'):raise Invalid('Invalid dataset.')
                        if path.path.startswith('/api/evals/report'):
                            result=improvements.report(store,dataset,params)
                            if path.path.endswith('/export'):
                                return self.respond(200,improvements.markdown(result),'text/markdown; charset=utf-8','bumpp-quality-review.md')
                            return self.respond(200,result)
                        result=scorecards.evals(store,dataset,params)
                        if path.path.endswith('/export'):
                            return self.respond(200,scorecards.export_csv(result),'text/csv; charset=utf-8','bumpp-evaluations.csv')
                    self.respond(200,result)
                elif path.path=='/api/research/eligibility':
                    params=urllib.parse.parse_qs(path.query)
                    self.respond(200,eligibility.context(store,params.get('candidate_id',[''])[0]))
                elif path.path in ('/api/recall','/api/recall/detail'):
                    if not scorecards.enabled():raise Invalid('Scorecards are disabled.')
                    params={k:v[0] for k,v in urllib.parse.parse_qs(path.query).items()}
                    self.respond(200,recall.detail(store,params.get('id')) if path.path.endswith('/detail') else {'checks':recall.listing(store)})
                elif path.path in ('/api/team','/api/team/report/export','/api/team/followups','/api/team/followup/context','/api/team/followup/detail','/api/experiments','/api/experiments/detail','/api/experiments/eligible'):
                    if not scorecards.enabled():raise Invalid('Scorecards are disabled.')
                    params={k:v[0] for k,v in urllib.parse.parse_qs(path.query).items()}
                    if path.path=='/api/team/report/export':return self.respond(200,operations.report_markdown(store,params.get('id')),'text/markdown; charset=utf-8','bumpp-weekly-quality.md')
                    if path.path=='/api/team':result=operations.state(store,self.reviewer())
                    elif path.path=='/api/team/followups':result=followups.listing(store,self.reviewer())
                    elif path.path=='/api/team/followup/context':result=followups.context(store,params.get('finding_id'),self.reviewer())
                    elif path.path=='/api/team/followup/detail':result=followups.detail(store,params.get('id'),self.reviewer())
                    elif path.path=='/api/experiments':result={'tests':experiments.listing(store)}
                    elif path.path=='/api/experiments/detail':result=experiments.detail(store,params.get('id'),self.reviewer())
                    else:
                        experiments.initialize(store);result={'evidence':experiments.eligible(store,params.get('feed'))}
                    self.respond(200,result)
                elif re.fullmatch(r'/api/candidate/[a-f0-9]{24}',path.path):
                    self.respond(200,store.get(path.path.rsplit('/',1)[-1]))
                elif re.fullmatch(r'/api/brief/[a-f0-9]{24}(?:/export)?',path.path):
                    bid=path.path.split('/')[3];brief=store.brief_view(bid)
                    if path.path.endswith('/export'):
                        self.respond(200,brief_markdown(brief),'text/markdown; charset=utf-8','bumpp-intelligence-'+brief['kind']+'-'+brief['period']+'.md')
                    else:self.respond(200,brief)
                else:self.respond(404,{'error':'Not found.'})
            except Invalid as exc:self.respond(400,{'error':str(exc)})
            except Exception:self.respond(500,{'error':'Local desk error. Check configuration and run the tests; no private details logged.'})
            finally:store.close()

        def do_POST(self):
            if not self.permitted(True):return
            if self.headers.get('Content-Type','').split(';')[0]!='application/json':
                return self.respond(415,{'error':'JSON required.'})
            try:length=int(self.headers.get('Content-Length','0'))
            except ValueError:return self.respond(400,{'error':'Invalid request size.'})
            if length<1 or length>65536:return self.respond(413,{'error':'Request too large or empty.'})
            store=Store(data_dir)
            try:
                value=json.loads(self.rfile.read(length));store.purge()
                if not isinstance(value,dict):raise Invalid('Expected a JSON object.')
                path=urllib.parse.urlsplit(self.path).path
                if path.startswith('/api/scorecards/') or path.startswith('/api/evaluations/'):
                    if not scorecards.enabled():raise Invalid('Scorecards are disabled.')
                    actor=self.reviewer()
                    if path=='/api/scorecards/edit':result=scorecards.edit(store,actor,value)
                    elif path=='/api/evaluations/claim':result=scorecards.context(store,value.get('finding_id'),actor,claim=True)
                    elif path=='/api/evaluations/correct':
                        result=scorecards.correct_labels(store,value.get('finding_id'),actor,value)
                    elif path=='/api/evaluations/reassign':
                        result=scorecards.release_assignment(store,value.get('finding_id'),actor,value.get('reviewer'),value.get('reason'))
                    elif path in ('/api/evaluations/draft','/api/evaluations/submit'):
                        result=scorecards.save_labels(store,value.get('finding_id'),actor,value,submit=path.endswith('/submit'))
                    elif path=='/api/evaluations/revise':
                        packet=scorecards.revision_packet(store,value.get('finding_id'),actor,value.get('reconciliation',''))
                        packet['request_id']=text(value.get('request_id'),'Revision request ID',100)
                        row=store.db.execute('SELECT candidate_id FROM finding_versions WHERE id=?',(packet['finding_id'],)).fetchone()
                        rid=research_agent.begin(store,[row['candidate_id']],revision=True,evaluation=packet)
                        research_agent.launch(data_dir,rid);result={'id':rid}
                    else:raise Invalid('Unknown scorecard action.')
                elif path=='/api/recall/edit':
                    if not scorecards.enabled():raise Invalid('Scorecards are disabled.')
                    result=recall.edit(store,self.reviewer(),value)
                elif path.startswith('/api/team/') or path.startswith('/api/experiments/'):
                    if not scorecards.enabled():raise Invalid('Scorecards are disabled.')
                    actor=self.reviewer()
                    if path=='/api/team/followup/save':result=followups.save(store,actor,value)
                    elif path=='/api/team/configure':result=operations.configure(store,actor,value,bool(hosted))
                    elif path=='/api/team/allocate':result=operations.allocate(store,actor)
                    elif path=='/api/team/report':
                        import datetime as dt
                        end=dt.date.fromisoformat(store.clock()[:10]);result=operations.generate_report(store,str(end-dt.timedelta(days=6)),str(end),actor,replace=True)
                    elif path=='/api/experiments/create':result=experiments.create(store,actor,value)
                    elif path=='/api/experiments/generate':
                        result=experiments.begin(store,value.get('id'),actor,value);experiments.launch(data_dir,result['id'])
                    elif path=='/api/experiments/review':result=experiments.review(store,actor,value)
                    elif path=='/api/experiments/decide':result=experiments.decide(store,value.get('id'),actor,value)
                    else:raise Invalid('Unknown team or comparison action.')
                elif path=='/api/editorial/feedback-revise':
                    row=store.db.execute('SELECT candidate_id FROM finding_versions WHERE id=?',(value.get('finding_id'),)).fetchone()
                    if not row:raise Invalid('Brief no longer exists. Nothing was saved.')
                    rid=research_agent.begin(store,[row['candidate_id']],revision=True,feedback=value)
                    research_agent.launch(data_dir,rid)
                    result={'id':rid,'status':'QUEUED_OR_EXISTING'}
                elif path=='/api/editorial/comment':
                    if scorecards.enabled():
                        scorecards.initialize(store)
                        if value.get('finding_id') in scorecards.pending(store):raise Invalid('Use your scorecard notes while independent reviews are pending.')
                    result={'id':editorial.comment(store,value)}
                elif path=='/api/editorial/lesson':
                    result={'id':editorial.propose(store,dict(value,author=self.reviewer()) if hosted else value)}
                elif path=='/api/editorial/lesson/decide':
                    editorial.decide(store,dict(value,author=self.reviewer()) if hosted else value);result={'saved':True}
                elif path=='/api/research/eligibility':
                    result=eligibility.save(store,self.reviewer(),value)
                elif path=='/api/research/start':
                    rid=research_agent.begin(store,value.get('candidate_ids'),revision=value.get('revision') is True,enrichment_options=value.get('enrichment'),actor=self.reviewer())
                    research_agent.launch(data_dir,rid)
                    result={'id':rid,'status':'RUNNING'}
                elif path=='/api/research/connect':
                    result=research_agent.setup(store,value)
                elif path=='/api/finding/review':
                    result=research_agent.review(store,value)
                elif path=='/api/finding':
                    result={'id':findings.save(store,value)}
                elif path=='/api/collection/extract':
                    from .title_extraction import process
                    result=process(store,value.get('candidate_id'),apply=value.get('save') is True)
                elif path=='/api/connection/firecrawl':
                    result=web_collection.save_credential(store,value.get('key'))
                elif path=='/api/collection/test':
                    result=web_collection.run(store,value.get('source_ids'))
                elif path=='/api/collection/save':
                    result=web_collection.save_preview(store,value.get('preview_id'),value.get('source_ids'))
                    from .title_extraction import process
                    titles=[]
                    for cid in result['candidate_ids']:
                        host=(urllib.parse.urlsplit(store.get(cid)['latest']['url']).hostname or '').removeprefix('www.')
                        if host in ('a24films.com','webtoons.com'):
                            titles.extend(process(store,cid,apply=True)['candidate_ids'])
                    result['title_ids']=titles
                elif path=='/api/framework':
                    from .frameworks import save
                    result={'id':save(store,value)}
                elif path=='/api/framework/approve':
                    from .frameworks import approve
                    result={'id':approve(store,value)}
                elif path=='/api/feed':
                    from .feeds import save as save_feed
                    result={'id':save_feed(store,value)}
                elif path=='/api/source':
                    from .sources import initialize, save
                    initialize(store)
                    result={'id':save(store,value)}
                elif path=='/api/demo':
                    from .demo import seed
                    result=seed(store)
                elif path=='/api/collect':
                    from .youtube import collect
                    result=collect(store)
                elif path=='/api/brief':
                    if value.get('dataset') not in ['demo','live']:raise Invalid('Invalid dataset.')
                    result=store.brief(value['dataset'],value.get('kind','daily'))
                elif path=='/api/note':result={'id':store.add_note(value.get('candidate_id'),value)}
                elif path=='/api/decision':result={'id':store.decide(value.get('candidate_id'),value)}
                elif path=='/api/analyze':
                    from .agents import analyze
                    result={'id':analyze(store,value.get('candidate_id'))}
                elif path=='/api/delete':
                    store.delete(value.get('candidate_id'));result={'deleted':True}
                else:return self.respond(404,{'error':'Not found.'})
                self.respond(200,result)
            except (Invalid,ValueError,TypeError) as exc:
                self.respond(400,{'error':str(exc) if isinstance(exc,Invalid) else 'Invalid request.'})
            except Exception:
                self.respond(500,{'error':'Operation failed. No private details logged; inspect the run status before retrying.'})
            finally:store.close()
    return ThreadingHTTPServer(('0.0.0.0' if hosted else '127.0.0.1',port),Handler)

def serve(data_dir,port):
    server=make_server(data_dir,port)
    import threading
    stop=threading.Event()
    def maintenance():
        while not stop.is_set():
            try:
                work=Store(data_dir)
                try:operations.tick(work)
                finally:work.close()
            except Exception:
                try:
                    failed=Store(data_dir)
                    with failed.db:failed.db.execute("INSERT OR REPLACE INTO meta VALUES ('review_ops_worker',?)",(json.dumps(dict(at=failed.clock(),status='error')),))
                    failed.close()
                except Exception:pass  # No source text or private configuration in logs.
            stop.wait(60)
    threading.Thread(target=maintenance,daemon=True).start()
    print('Bumpp Intelligence started; team operations follow saved settings. No collection scheduler.',flush=True)
    try:server.serve_forever()
    except KeyboardInterrupt:pass
    finally:stop.set();server.server_close()
