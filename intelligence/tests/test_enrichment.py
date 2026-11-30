import copy
import datetime as dt
import json
import unittest
from unittest.mock import patch
from intelligence import enrichment as e, research_agent as agent, findings, research_quality as quality
from intelligence.core import Invalid, parse_time
from intelligence.tests import test_research_agent as fixture

class EnrichmentTests(unittest.TestCase):
 def setUp(self):
  self.fx=fixture.ResearchTests();self.fx.setUp();self.s=self.fx.s;self.cid=self.fx.ids[0];self.tmp=self.fx.tmp
 def tearDown(self):self.fx.tearDown()
 def daily(self,url):
  pieces=url.split('/');start=dt.datetime.strptime(pieces[-2],'%Y%m%d').date();article=__import__('urllib.parse',fromlist=['unquote']).unquote(pieces[-4])
  return {'items':[dict(project='en.wikipedia',article=article,access='all-access',agent='user',granularity='daily',timestamp=(start+dt.timedelta(days=i)).strftime('%Y%m%d00'),views=10 if i<7 else 20) for i in range(14)]}
 def search(self,q,key):
  if 'site:en.wikipedia.org' in q:return [{'url':'https://en.wikipedia.org/wiki/Synthetic_title_0_(film)','title':'Synthetic title 0 (film)'}]
  return [{'url':'https://www.rogerebert.com/reviews/synthetic-title-0','title':'Synthetic title 0 review'}, {'url':'https://127.0.0.1/secret','title':'Synthetic title 0 scene'}]
 def fetch(self,url,key):
  if 'wikipedia.org' in url:return {'metadata':{'title':'Synthetic title 0 (film)','sourceURL':url},'markdown':'Synthetic title 0 is a fictional film. '+('Identity evidence. '*10)}
  if 'rogerebert' in url:return {'metadata':{'title':'Synthetic title 0 review','sourceURL':url},'markdown':'Synthetic title 0. In the scene, the character returns the key instead of revealing the secret. '+('A synthetic reviewer description of a film scene. '*10)}
  return self.fx.fetch(url,key)
 def call(self,p,cfg):
  result,usage=self.fx.call(p,cfg);ev=p['evidence'];scene=next(x for x in ev['passages'] if x.get('kind') in ('scene_report','transcript'))
  result['observations']=[{'text':'The reviewer describes returning a key.','passage_id':scene['id'],'url':'javascript:bad()'}]
  result['scene_insights']=[dict(passage_id=scene['id'],moment='A character returns the key.',mechanism='Returning access may imply sacrificing power for trust.',bumpp_application='Investigate access and loyalty in a shared social space.',alternative='The moment may matter because of prior character attachment.',disconfirming_test='Compare the choice with a version without a cost; equal interest would weaken the mechanism.')]
  return result,usage
 def run_deep(self,**kw):
  rid=agent.begin(self.s,[self.cid],enrichment_options=kw.pop('options',{'mode':'deep'}),actor='reviewer@example.com')
  caller=kw.pop('caller',self.call)
  def draft(p,cfg):
   r,u=caller(p,cfg)
   r['brief_blocks']=dict(suitability=dict(verdict='unverified',summary='No audience rubric or full inspection.',passage_ids=[]),recommendation_reason='Collect more evidence.',story_angle=dict(mechanism='Hypothesis: trust may matter.',bumpp_application='Research a show about trust.',alternative='Prior attachment may matter.',unverified='Audience interest.'))
   r['test_design']=dict(comparison_a='Unresolved choice.',comparison_b='Resolved choice.',viewer_outcome='Interest in the next episode.',supports='Higher interest in A.',weakens='Equal or lower interest in A.')
   r.setdefault('scene_insights',[])
   for obs in r['observations']:obs['text']=next(x['text'] for x in p['evidence']['passages'] if x['id']==obs['passage_id'])[:150]
   for scene in r['scene_insights']:scene['moment']=next(x['text'] for x in p['evidence']['passages'] if x['id']==scene['passage_id'])[:150]
   for scene in r.get('scene_insights',[]):scene['test_design']=dict(comparison_a='Key returned at a cost.',comparison_b='Key returned without cost.',viewer_outcome='Interest in the next episode.',supports='Higher interest in A.',weakens='Equal or lower interest in A.')
   for obs in r['observations']:obs['excerpt_id']=next(x['id'] for x in p['evidence']['excerpts'] if x['passage_id']==obs['passage_id'])
   for scene in r['scene_insights']:scene['excerpt_id']=next(x['id'] for x in p['evidence']['excerpts'] if x['passage_id']==scene['passage_id'])
   return r,u
  def review(p,cfg):return dict(covered_claims=[c['id'] for c in p['claims']],checks={k:True for k in quality.CHECKS},issues=[],claim_reviews=[dict(id=c['id'],supported=True,reason='Synthetic supported passage.') for c in p['claims']],test_reviews=[dict(id=t['id'],direction_correct=True,reason='Synthetic opposed outcomes.') for t in p['tests']]),{}
  agent.execute(self.tmp.name,rid,kw.pop('fetcher',self.fetch),draft,kw.pop('searcher',self.search),kw.pop('attention_transport',self.daily),quality_reviewer=kw.pop('quality_reviewer',review))
  return agent.state(self.s)['runs'][0]
 def test_real_series_and_source_specific_scene_citations_flow_to_brief(self):
  r=self.run_deep();self.assertEqual(r['status'],'COMPLETED',r)
  f=findings.listing(self.s,'live')[0];a=f['agent']['enrichment']['attention'];self.assertEqual((a['previous'],a['recent'],a['change_percent']),(70,140,100.0))
  c=f['agent']['citations'][0];self.assertIn('rogerebert.com',c['url']);self.assertEqual(c['source_kind'],'scene_report');self.assertNotIn('javascript',json.dumps(f))
  self.assertIn('Second-hand',f['agent']['scene_insights'][0]['basis']);self.assertIn('No video',f['coverage'])
  used=dict(self.s.db.execute('SELECT bucket,used FROM budgets'));self.assertEqual(used['research_searches'],2);self.assertEqual(used['firecrawl_pages'],3);self.assertEqual(used['attention_requests'],1);self.assertEqual(used['research_model_calls'],2)
 def test_retained_evidence_rerun_uses_no_collection_budget(self):
  self.run_deep();before=dict(self.s.db.execute('SELECT bucket,used FROM budgets'))
  eid=self.s.db.execute('SELECT id FROM research_evidence ORDER BY rowid DESC LIMIT 1').fetchone()[0]
  observed=self.s.db.execute('SELECT observed_at FROM research_evidence WHERE id=?',(eid,)).fetchone()[0]
  self.s.clock=lambda:observed
  rid=agent.begin(self.s,[self.cid],retained_evidence_id=eid)
  def no_fetch(*args):raise AssertionError('Retained evidence must not be recollected')
  def invalid(p,cfg):return {},{}
  agent.execute(self.tmp.name,rid,fetcher=no_fetch,searcher=no_fetch,attention_transport=no_fetch,caller=invalid)
  run=agent.state(self.s)['runs'][0]
  self.assertIn('comparison_a',run['jobs'][0]['error'])
  after=dict(self.s.db.execute('SELECT bucket,used FROM budgets'))
  for bucket in ('firecrawl_pages','research_searches','attention_requests'):self.assertEqual(before[bucket],after[bucket])
  self.assertEqual(after['research_model_calls'],before['research_model_calls']+2)
  with self.assertRaises(Invalid):agent.begin(self.s,[self.fx.ids[1]],retained_evidence_id=eid)
  self.s.clock=lambda:'2026-12-30T12:00:00Z'
  with self.assertRaises(Invalid):agent.begin(self.s,[self.cid],retained_evidence_id=eid)
 def test_missing_duplicate_and_wrong_population_never_become_zero(self):
  now=self.s.clock();url='https://en.wikipedia.org/wiki/Synthetic_title_0_(film)'
  for mutate in [lambda r:r['items'].pop(),lambda r:r['items'].append(r['items'][0]),lambda r:r['items'][0].update(agent='all-agents'),lambda r:r['items'][0].update(article='Other'),lambda r:r['items'][0].update(views=-1),lambda r:r['items'][0].update(views=True)]:
   def transport(u):r=self.daily(u);mutate(r);return r
   with self.assertRaises(Invalid):e.attention(url,now,transport)
  def zero(u):
   r=self.daily(u)
   for x in r['items'][:7]:x['views']=0
   return r
  self.assertIsNone(e.attention(url,now,zero)['change_percent'])
 def test_ambiguous_and_bare_article_names_need_confirmation(self):
  one={'url':'https://en.wikipedia.org/wiki/Example_(film)'};two={'url':'https://en.wikipedia.org/wiki/Example_(TV_series)'}
  self.assertEqual(e.wiki_candidate('Example: S2',[two]),two['url'])
  self.assertIsNone(e.wiki_candidate('Example',[one,two]));self.assertIsNone(e.wiki_candidate('Example',[{'url':'https://en.wikipedia.org/wiki/Example'}]))
  self.assertFalse(e.identity_match('Example: S2','Example Season 1 recap'));self.assertTrue(e.identity_match('Example: S2','Example Season 2 recap'))
 def test_network_scope_and_transcript_input_are_bounded(self):
  for u in ['http://a24films.com/films/a','https://a24films.com.evil.test/a','https://127.0.0.1/a','https://a24films.com@evil.test/a','https://a24films.com:444/a','https://a24films.com/account/a','https://a24films.com/a.pdf']:
   with self.assertRaises(Invalid):e.safe_url(u,e.SCENE_HOSTS)
  with self.assertRaises(Invalid):e.options({'mode':'deep','wikipedia_url':'https://en.wikipedia.org/wiki/Example'})
  with self.assertRaises(Invalid):e.options({'mode':'deep','transcript':{'text':'x','confirmed':False}})
  with self.assertRaises(Invalid):e.options({'mode':'deep','transcript':dict(text='x'*18001,url='https://example.com/episode',label='Episode',confirmed=True)})
 def test_supplied_excerpt_is_attributed_and_not_in_polling_payload(self):
  plan={'mode':'deep','transcript':dict(text='00:40 --> 01:10\nPERSON A: Keep the key. I choose to trust you.\n',label='Episode 1 · original timecode',url='https://example.com/episode-1',confirmed=True)}
  self.run_deep(options=plan,searcher=lambda q,k:[])
  f=findings.listing(self.s,'live')[0];self.assertEqual(f['agent']['citations'][0]['source_kind'],'transcript');self.assertIn('reviewer@example.com',f['agent']['citations'][0]['source_label'])
  self.assertNotIn('Keep the key',json.dumps(agent.state(self.s)['runs']))
  self.assertIn('00:40',f['agent']['citations'][0]['quote'])
 def test_search_failure_preserves_title_brief_and_explicit_gaps(self):
  def fail(q,k):raise Invalid('Unavailable search service')
  def call(p,c):
   r,u=self.fx.call(p,c);r['observations']=[dict(text='The premise describes belonging.',passage_id='p001')];return r,u
  r=self.run_deep(searcher=fail,caller=call);self.assertEqual(r['status'],'COMPLETED',r)
  f=findings.listing(self.s,'live')[0];self.assertEqual(f['agent']['enrichment']['attention']['status'],'unavailable');self.assertEqual(f['agent']['scene_insights'],[]);self.assertIn('Unavailable search',f['gaps'])
 def test_synopsis_or_invented_passage_cannot_be_scene_evidence(self):
  ev={'id':'e','text':'A premise.','url':'https://a24films.com/films/a','observed_at':self.s.clock(),'passages':[{'id':'p001','text':'A premise.','kind':'title_page'}]}
  for pid in ['p001','invented']:
   with self.assertRaises(Invalid):e.scene_insights([dict(passage_id=pid)],ev)
 def test_budget_and_spending_hold_reject_before_any_request(self):
  with self.assertRaises(Invalid):agent.begin(self.s,self.fx.ids+[self.cid],enrichment_options={'mode':'deep'})
  for _ in range(e.DAILY_SEARCHES-1):self.s.consume('research_searches',e.DAILY_SEARCHES)
  with self.assertRaises(Invalid):agent.begin(self.s,[self.cid],enrichment_options={'mode':'deep'})
  self.assertEqual(self.s.db.execute('SELECT count(*) FROM research_runs').fetchone()[0],0)
 def test_redirect_and_title_mismatch_are_rejected(self):
  called=[]
  def bad(url,key):
   called.append(url)
   if 'rogerebert' in url:return {'metadata':{'url':'https://evil.test/a'},'markdown':'Wrong content '*50}
   return self.fetch(url,key)
  def call(p,c):
   self.assertFalse(any(x.get('kind')=='scene_report' for x in p['evidence']['passages']))
   r,u=self.fx.call(p,c);r['observations']=[dict(text='Premise',passage_id='p001')];return r,u
  r=self.run_deep(fetcher=bad,caller=call);self.assertEqual(r['status'],'COMPLETED',r)
  self.assertFalse(any('127.0.0.1' in u for u in called))
 def test_revision_preserves_deep_collection_mode(self):
  self.run_deep();old=findings.listing(self.s,'live')[0]
  from intelligence import editorial
  editorial.comment(self.s,dict(finding_id=old['id'],section='meaning',kind='PREFERENCE',author='Editor',text='Explain the cost of the choice.'))
  rid=agent.begin(self.s,[self.cid],revision=True)
  run=agent.state(self.s)['runs'][0]
  self.assertEqual(run['jobs'][0]['enrichment']['mode'],'deep')
 def test_purge_removes_enriched_sources_and_briefs(self):
  self.run_deep();self.s.clock=lambda:'2026-12-25T12:00:00Z';self.s.purge()
  for table in ('research_evidence','research_runs','finding_versions'):self.assertEqual(self.s.db.execute('SELECT count(*) FROM '+table).fetchone()[0],0)

if __name__=='__main__':unittest.main()

class InputLifecycleTests(unittest.TestCase):
 setUp=EnrichmentTests.setUp
 tearDown=EnrichmentTests.tearDown
 def test_pending_transcript_cascades_on_deletion_and_restart(self):
  plan={'mode':'deep','transcript':dict(text='PRIVATE SYNTHETIC EXCERPT',label='Opening',url='https://example.com/episode',confirmed=True)}
  rid=agent.begin(self.s,[self.cid],enrichment_options=plan)
  self.assertEqual(self.s.db.execute('SELECT count(*) FROM research_inputs').fetchone()[0],1)
  self.assertNotIn('PRIVATE SYNTHETIC',self.s.db.execute('SELECT payload FROM research_runs WHERE id=?',(rid,)).fetchone()[0])
  self.s.delete(self.cid)
  self.assertEqual(self.s.db.execute('SELECT count(*) FROM research_inputs').fetchone()[0],0)
  agent.initialize(self.s,recover=True)
  rid=agent.begin(self.s,[self.fx.ids[1]],enrichment_options=plan)
  agent.initialize(self.s,recover=True)
  self.assertEqual(self.s.db.execute('SELECT count(*) FROM research_inputs').fetchone()[0],0)
