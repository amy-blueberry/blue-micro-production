"""Synthetic regression cases for pre-publication failures, not model accuracy claims."""
import copy
import unittest
from intelligence import research_quality as q, findings
from intelligence.core import Invalid
from intelligence.tests import test_enrichment as enrichment_fixture

class QualityTests(unittest.TestCase):
 def setUp(self):
  self.cfg=dict(provider='openai',model='synthetic');self.calls=[];self.stages=[]
  self.result=dict(observations=[dict(text='A returns a key.',quote='A returns a key.')],brief_blocks=dict(suitability=dict(verdict='unverified')),scene_insights=[],test_design=dict(comparison_a='A',comparison_b='B',viewer_outcome='Continuation',supports='A higher',weakens='A lower'))
 def review(self,p,cfg):
  self.assertIn('independent pre-publication',cfg['prompt'])
  return dict(covered_claims=[c['id'] for c in p['claims']],checks={k:True for k in q.CHECKS},issues=[],claim_reviews=[dict(id=c['id'],supported=True,reason='Synthetic supported claim.') for c in p['claims']],test_reviews=[dict(id=t['id'],direction_correct=True,reason='Synthetic opposed outcomes.') for t in p['tests']]),{'output_tokens':10}
 def failed(self,p,cfg):
  r,u=self.review(p,cfg);r['checks']['citations_supported']=False;r['issues']=[dict(location='observation:0',problem='The selected passage does not contain the claimed emigration.',correction='Remove the unsupported clause.')];return r,u
 def run_gate(self,reviewer,draft=None):
  def call(p,cfg):
   self.calls.append(p)
   return copy.deepcopy(self.result if draft is None else draft(p)),{'output_tokens':20}
  self.spent=0
  def spend():self.spent+=1
  return q.generate({'evidence':{}},self.cfg,call,spend,self.stages.append,lambda r,e:r,reviewer)
 def test_semantic_failure_is_repaired_once_with_issue_and_prior_draft(self):
  count=[0]
  def critic(p,cfg):count[0]+=1;return self.failed(p,cfg) if count[0]==1 else self.review(p,cfg)
  result,meta=self.run_gate(critic)
  self.assertEqual(self.spent,4);self.assertTrue(meta['quality']['corrected']);self.assertFalse(meta['quality']['human_approval'])
  self.assertIn('emigration',self.calls[1]['quality_feedback']['issues'][0]['problem'])
  self.assertEqual(self.stages,['DRAFTING','VERIFYING','REVISING','VERIFYING'])
 def test_repeated_semantic_failure_never_returns_a_publishable_result(self):
  with self.assertRaisesRegex(Invalid,'No brief published'):self.run_gate(self.failed)
  self.assertEqual(self.spent,4);self.assertEqual(len(self.calls),2)
 def test_audit_must_cover_every_claim_and_all_checks(self):
  for mutate in [lambda r:r.update(covered_claims=[]),lambda r:r['checks'].pop('tests_falsifiable'),lambda r:r['checks'].update(show_fit='true')]:
   def bad(p,cfg):r,u=self.review(p,cfg);mutate(r);return r,u
   with self.assertRaises(Invalid):q.audit(self.result,self.cfg,bad)
 def test_suitability_cannot_be_cleared_even_by_passing_critic(self):
  self.result['brief_blocks']['suitability']['verdict']='clear'
  with self.assertRaisesRegex(Invalid,'Suitability must remain unverified'):self.run_gate(self.review)
  self.assertEqual(self.spent,2);self.assertNotIn('VERIFYING',self.stages)
 def test_missing_revision_explanation_is_corrected_before_audit(self):
  calls=[]
  def draft(p,c):
   calls.append(p);r=copy.deepcopy(self.result)
   if p.get('quality_feedback'):r['feedback_response']='Removed unsupported facts; suitability remains unverified.'
   return r,{}
  r,meta=q.generate({'evidence':{},'revision':{'finding_id':'old'}},self.cfg,draft,lambda:None,lambda s:None,lambda r,e:r,self.review)
  self.assertEqual(len(calls),2);self.assertTrue(meta['quality']['corrected']);self.assertIn('feedback_response',meta['attempts'][0]['validation_error'])
 def test_blanket_pass_without_detailed_checks_is_rejected(self):
  def brief(p,cfg):r,u=self.review(p,cfg);r.pop('test_reviews');return r,u
  with self.assertRaisesRegex(Invalid,'detailed test_reviews'):q.audit(self.result,self.cfg,brief)
 def test_openai_wire_contract_requires_each_scene_test_and_revision_response(self):
  from unittest.mock import MagicMock,patch
  from intelligence import research_agent as agent
  import json
  response=MagicMock();response.__enter__.return_value=response
  response.read.return_value=json.dumps(dict(status='completed',output=[dict(type='message',content=[dict(type='output_text',text='{}')])])).encode()
  for packet in [dict(evidence=dict(quality_contract=1)),q.audit_packet(self.result)]:
   with patch('urllib.request.urlopen',return_value=response) as request:
    agent.openai_call(packet,dict(model='gpt-4.1',key='synthetic'))
    wire=json.loads(request.call_args.args[0].data)['text']['format']
    self.assertTrue(wire['strict']);self.assertEqual(wire['type'],'json_schema')
    schema=wire['schema'];self.assertEqual(set(schema['required']),set(schema['properties']))
    if 'evidence' in packet:
     self.assertIn('feedback_response',schema['required']);scene=schema['properties']['scene_insights']['items']
     self.assertIn('test_design',scene['required']);self.assertFalse(scene['additionalProperties'])
    else:self.assertIn('test_reviews',schema['required'])
 def test_invented_clause_and_scene_narration_fail_before_model_audit(self):
  from intelligence import research_agent as agent,enrichment
  ev=dict(id='e',url='https://example.com',observed_at='2026-11-30T12:00:00Z',text='She returns the key.',quality_contract=1,enrichment_version=1,passages=[dict(id='p001',text='She returns the key.',kind='scene_report')])
  raw=dict(headline='Synthetic',meaning='Hypothesis.',rationale='Investigate.',gaps='Unknown.',next_step='Review.',action='WATCH',observations=[dict(text='She returns the key to save her friend.',passage_id='p001')],scene_insights=[])
  with self.assertRaisesRegex(Invalid,'exact excerpt'):agent.validate(raw,ev)
  with self.assertRaisesRegex(Invalid,'exact source excerpt'):enrichment.scene_insights([dict(passage_id='p001',moment='She confronts her friend.')],ev)
 def test_reversed_freeform_test_is_replaced_by_one_consistent_design(self):
  raw=copy.deepcopy(self.result);raw['next_step']='Less interest without the mechanism disproves it.';raw['creative_notes']={'smallest_test':raw['next_step']}
  fixed=q.prepare(raw)
  self.assertEqual(fixed['next_step'],fixed['creative_notes']['smallest_test'])
  self.assertNotIn('disproves',fixed['next_step'])
  self.assertIn('Higher continuation interest for A than B supports',fixed['next_step'])
  self.assertIn('Equal or lower continuation interest for A than B weakens',fixed['next_step'])
 def test_server_supplies_facts_from_selected_excerpt_and_rejects_invented_ids(self):
  ev={'passages':[dict(id='p1',kind='scene_report',text='The character returns the key without answering the question.')]}
  ev['excerpts']=q.source_excerpts(ev)
  raw=copy.deepcopy(self.result);raw['observations']=[dict(excerpt_id='p1:e0',text='Invented reunion.')]
  selected=q.prepare(raw,ev)
  self.assertEqual(selected['observations'][0]['text'],ev['passages'][0]['text'])
  raw['observations'][0]['excerpt_id']='invented'
  with self.assertRaises(Invalid):q.prepare(raw,ev)
 def test_test_design_needs_different_conditions_and_opposed_results(self):
  d=dict(comparison_a='A',comparison_b='B',viewer_outcome='Continuation interest',supports='A higher',weakens='A equal or lower')
  self.assertEqual(q.test_design(d),d)
  for a,b in [('comparison_b','comparison_a'),('weakens','supports')]:
   bad=dict(d);bad[a]=bad[b]
   with self.assertRaises(Invalid):q.test_design(bad)

class WorkerQualityTests(unittest.TestCase):
 def test_failed_checks_publish_no_brief_and_keep_attempt_history(self):
  fx=enrichment_fixture.EnrichmentTests();fx.setUp()
  try:
   def fail(p,cfg):return dict(covered_claims=[c['id'] for c in p['claims']],checks={k:k!='tests_falsifiable' for k in q.CHECKS},issues=[dict(location='test',problem='Supporting result is labelled weakening.',correction='Reverse the interpretation.')],claim_reviews=[dict(id=c['id'],supported=True,reason='Synthetic support.') for c in p['claims']],test_reviews=[dict(id=t['id'],direction_correct=False,reason='Reversed support and weakening.') for t in p['tests']]),{'output_tokens':10}
   run=fx.run_deep(quality_reviewer=fail)
   self.assertEqual(run['status'],'FAILED');self.assertEqual(findings.listing(fx.s,'live'),[])
   self.assertEqual(len(run['jobs'][0]['quality_attempts']),4)
   self.assertIn('Supporting result',run['jobs'][0]['error'])
  finally:fx.tearDown()
