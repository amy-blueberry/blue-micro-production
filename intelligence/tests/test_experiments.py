import json
import os
import tempfile
import unittest
from unittest.mock import patch
from intelligence import experiments as ex, research_agent as research, scorecards, feeds
from intelligence.core import Invalid
from intelligence.store import Store

class ExperimentTests(unittest.TestCase):
    def setUp(self):
        self.tmp=tempfile.TemporaryDirectory();self.at='2026-11-28T12:00:00Z';self.s=Store(self.tmp.name,clock=lambda:self.at)
        feeds.listing(self.s);ex.initialize(self.s)
        self.env=patch.dict(os.environ,{'ANTHROPIC_API_KEY':'synthetic-key'});self.env.start();self.limit=patch.object(research,'DAILY_CALLS',100);self.limit.start()
        self.vid=scorecards.catalog(self.s)['versions'][0]['id'];self.ids=[]
        for i in range(20):
            cid=self.s.ingest('live',dict(source_id='title:comparison-'+str(i),origin='catalog_title',url='https://a24films.com/films/synthetic-'+str(i),title='Synthetic '+str(i),feed_ids=['F01'],published_at=None,observed_at=self.at))
            eid='evidence-'+str(i);e=dict(id=eid,url='https://a24films.com/films/synthetic-'+str(i),observed_at=self.at,text='Synthetic passage about a consequential choice.',passages=[dict(id='p001',text='Synthetic passage about a consequential choice.')])
            with self.s.db:self.s.db.execute('INSERT INTO research_evidence VALUES (?,?,?,?)',(eid,cid,self.at,json.dumps(e)))
            self.ids.append(eid)
    def tearDown(self):self.limit.stop();self.env.stop();self.s.close();self.tmp.cleanup()
    def value(self,n=20):return dict(request_id='test-create',feed_id='F01',name='Synthetic instruction comparison',instruction='Name the consequential choice.',hypothesis='Improve supported claims.',target_metric='claims_supported',min_gain=1,rehearsal=n!=20,evidence_ids=self.ids[:n],scorecard_version=self.vid,holdout_confirmed=True)
    def create(self,n=20):return ex.create(self.s,'author@example.test',self.value(n))['id']
    def call(self,packet,cfg):
        return dict(headline='Synthetic output',meaning='Hypothesis only',rationale='Investigate further',gaps='No scene inspected',next_step='Inspect evidence',action='WATCH',observations=[dict(text='A consequential choice',passage_id='p001')]),dict(input_tokens=30,output_tokens=40)
    def generate(self,eid):
        for i in range(20):
            if not self.s.db.execute("SELECT 1 FROM exp_outputs o JOIN exp_cases c ON c.id=o.case_id WHERE c.test_id=? AND status='PENDING'",(eid,)).fetchone():break
            bid=ex.begin(self.s,eid,'author@example.test',dict(request_id='batch-'+str(i)))['id'];ex.execute(self.tmp.name,bid,self.call,clock=lambda:self.at)
    def payload(self,oid,no=False):
        card=scorecards.version(self.s,self.vid)['definition'];a={q['key']:dict(value='yes',comment='',tags=[]) for q in card['questions']}
        if no:a['q05']=dict(value='no',comment='Synthetic missing support',tags=['Unsupported claim'])
        return dict(output_id=oid,answers=a,decision='PURSUE',revision=0,submit=True)
    def finish(self,eid):
        for r in self.s.db.execute('SELECT o.* FROM exp_outputs o JOIN exp_cases c ON c.id=o.case_id WHERE c.test_id=?',(eid,)).fetchall():ex.review(self.s,'reviewer-'+r['slot']+'@example.test',self.payload(r['id'],r['arm']=='baseline'))
    def test_frozen_pair_blindness_budget_idempotence_and_immutable_labels(self):
        eid=self.create(2);self.assertEqual(eid,ex.create(self.s,'author@example.test',self.value(2))['id'])
        with patch.object(research,'DAILY_CALLS',1):
            with self.assertRaises(Invalid):ex.begin(self.s,eid,'author',dict(request_id='blocked'))
        self.assertEqual(self.s.db.execute('SELECT count(*) FROM exp_batches').fetchone()[0],0)
        bid=ex.begin(self.s,eid,'author',dict(request_id='once'))['id'];self.assertEqual(bid,ex.begin(self.s,eid,'author',dict(request_id='once'))['id'])
        calls=[]
        def call(p,c):calls.append((p,c['prompt']));return self.call(p,c)
        ex.execute(self.tmp.name,bid,call,clock=lambda:self.at);ex.execute(self.tmp.name,bid,call,clock=lambda:self.at)
        self.assertEqual(len(calls),2);self.assertEqual(calls[0][0],calls[1][0]);self.assertNotEqual(calls[0][1],calls[1][1])
        detail=ex.detail(self.s,eid,'one@example.test');outputs=detail['cases'][0]['outputs'];self.assertNotIn('arm',outputs[0]);self.assertNotIn('holdout',detail['cases'][0])
        first=outputs[0]['id'];ex.review(self.s,'one@example.test',self.payload(first))
        hidden=ex.detail(self.s,eid,'two@example.test')['cases'][0]['outputs'][0];self.assertIsNone(hidden['own_review']);self.assertNotIn('review',hidden)
        with self.assertRaises(Invalid):ex.review(self.s,'one@example.test',self.payload(outputs[1]['id']))
        with self.assertRaises(Invalid):ex.review(self.s,'one@example.test',self.payload(first,True))
        self.assertEqual(self.s.db.execute('SELECT count(*) FROM finding_versions').fetchone()[0],0)
    def test_full_decision_requires_independent_labels_and_guarded_adoption_rollback(self):
        eid=self.create();self.generate(eid)
        first=self.s.db.execute('SELECT id FROM exp_outputs LIMIT 1').fetchone()[0]
        with self.assertRaises(Invalid):ex.review(self.s,'author@example.test',self.payload(first))
        with self.assertRaises(Invalid):ex.decide(self.s,eid,'lead',dict(action='ACCEPT',reason='Too early'))
        self.finish(eid);detail=ex.detail(self.s,eid,'lead');self.assertTrue(detail['results']['criteria_pass']);self.assertEqual(sum(c['holdout'] for c in detail['cases']),5)
        self.assertEqual(detail['results']['gain'],20);self.assertIn('attempts',detail['cases'][0]['outputs'][0])
        ex.decide(self.s,eid,'lead',dict(action='ACCEPT',reason='The frozen criteria passed.'));self.assertEqual(ex.active(self.s,'F01')['id'],eid)
        ex.decide(self.s,eid,'lead',dict(action='ROLLBACK',reason='Return to baseline.'));self.assertIsNone(ex.active(self.s,'F01')['id'])
        with self.assertRaises(Invalid):ex.decide(self.s,eid,'lead',dict(action='ROLLBACK',reason='Stale rollback'))
    def test_rehearsal_never_adopts_and_expiry_cascades_source_outputs_reviews(self):
        eid=self.create(1);self.generate(eid);self.finish(eid)
        self.assertFalse(ex.detail(self.s,eid,'lead')['results']['criteria_pass'])
        with self.assertRaises(Invalid):ex.decide(self.s,eid,'lead',dict(action='ACCEPT',reason='Not a valid decision test'))
        self.at='2027-01-01T12:00:00Z';self.s.purge();detail=ex.detail(self.s,eid,'lead')
        self.assertEqual(detail['status'],'EXPIRED');self.assertEqual(detail['cases'],[])
        for table in ('exp_outputs','exp_reviews','exp_attempts','exp_batches'):self.assertEqual(self.s.db.execute('SELECT count(*) FROM '+table).fetchone()[0],0)
    def test_failed_attempts_record_usage_and_explicit_retry(self):
        eid=self.create(1);bid=ex.begin(self.s,eid,'author',dict(request_id='failing'))['id']
        def bad(p,c):v,u=self.call(p,c);v['observations'][0]['passage_id']='missing';return v,u
        ex.execute(self.tmp.name,bid,bad,clock=lambda:self.at)
        self.assertEqual(self.s.db.execute("SELECT count(*) FROM exp_outputs WHERE status='FAILED'").fetchone()[0],2)
        attempts=[json.loads(r[0]) for r in self.s.db.execute('SELECT payload FROM exp_attempts')];self.assertTrue(all(a['usage']['output_tokens']==40 for a in attempts))
        oid=self.s.db.execute('SELECT id FROM exp_outputs LIMIT 1').fetchone()[0];bid=ex.begin(self.s,eid,'author',dict(request_id='retry',retry_id=oid))['id'];ex.execute(self.tmp.name,bid,self.call,clock=lambda:self.at)
        self.assertEqual(self.s.db.execute('SELECT count(*) FROM exp_attempts WHERE output_id=?',(oid,)).fetchone()[0],2)
    def test_restart_no_automatic_paid_retry_and_frozen_evidence_change_rejected(self):
        eid=self.create(1);ex.begin(self.s,eid,'author',dict(request_id='interrupted'));ex.initialize(self.s,recover=True)
        self.assertEqual(self.s.db.execute("SELECT count(*) FROM exp_outputs WHERE status='FAILED'").fetchone()[0],2)
        oid=self.s.db.execute('SELECT id FROM exp_outputs LIMIT 1').fetchone()[0]
        with self.s.db:self.s.db.execute("UPDATE research_evidence SET payload=json_set(payload,'$.text','changed') WHERE id=?",(self.ids[0],))
        bid=ex.begin(self.s,eid,'author',dict(request_id='retry-changed',retry_id=oid))['id']
        def never(*args):raise AssertionError('Provider must not be called')
        ex.execute(self.tmp.name,bid,never,clock=lambda:self.at)
        self.assertIn('Evidence changed',self.s.db.execute('SELECT payload FROM exp_outputs WHERE id=?',(oid,)).fetchone()[0])
        self.assertEqual(self.s.db.execute('SELECT count(*) FROM exp_attempts').fetchone()[0],0)

    def test_target_gain_cannot_hide_a_holdout_or_suitability_regression(self):
        eid=self.create();self.generate(eid)
        rows=self.s.db.execute('SELECT o.*,c.holdout FROM exp_outputs o JOIN exp_cases c ON c.id=o.case_id WHERE c.test_id=?',(eid,)).fetchall()
        weakened=False
        for r in rows:
            value=self.payload(r['id'],r['arm']=='baseline')
            if r['arm']=='candidate' and r['holdout'] and not weakened:
                value['answers']['q01']=dict(value='no',comment='Synthetic unsupported suitability.',tags=['Unsupported claim']);weakened=True
            ex.review(self.s,'reviewer-'+r['slot']+'@example.test',value)
        outcome=ex.detail(self.s,eid,'lead')['results']
        self.assertEqual(outcome['gain'],20);self.assertFalse(outcome['guards_pass']);self.assertFalse(outcome['criteria_pass'])
        with self.assertRaises(Invalid):ex.decide(self.s,eid,'lead',dict(action='ACCEPT',reason='Target gain cannot override regression'))

    def test_stale_baseline_or_prompt_blocks_adoption_and_draft_conflicts(self):
        eid=self.create();self.generate(eid)
        oid=self.s.db.execute('SELECT id FROM exp_outputs LIMIT 1').fetchone()[0]
        draft=self.payload(oid);draft['submit']=False
        ex.review(self.s,'draft-reviewer@example.test',draft)
        with self.assertRaises(Invalid):ex.review(self.s,'draft-reviewer@example.test',draft)
        with self.s.db:self.s.db.execute('DELETE FROM exp_reviews WHERE output_id=?',(oid,))
        self.finish(eid)
        with patch.object(ex,'core_prompt',return_value='Changed output contract'):
            with self.assertRaises(Invalid):ex.decide(self.s,eid,'lead',dict(action='ACCEPT',reason='Stale core contract'))
        with patch.object(research,'credentials',return_value=dict(provider='openai',model='different-model')):
            with self.assertRaises(Invalid):ex.decide(self.s,eid,'lead',dict(action='ACCEPT',reason='Changed production model'))
        with self.s.db:self.s.db.execute("INSERT OR REPLACE INTO meta VALUES ('tested_instruction_F01',?)",(json.dumps(dict(id='newer',text='Newer instruction.')),))
        with self.assertRaises(Invalid):ex.decide(self.s,eid,'lead',dict(action='ACCEPT',reason='Stale baseline'))
        self.assertEqual(ex.active(self.s,'F01')['id'],'newer')
