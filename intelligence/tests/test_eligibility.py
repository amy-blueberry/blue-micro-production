import json
import unittest
from unittest.mock import patch
from intelligence import eligibility as el, research_agent as research, experiments as ex, scorecards as sc
from intelligence.core import Invalid
from intelligence.store import Store
from intelligence.tests import test_research_agent as research_fixture
from intelligence.tests import test_scorecards as scorecard_fixture
from intelligence.tests import test_experiments as experiment_fixture


def decision(store,cid,status='HOLD',reason='Synthetic decision: pause pending an editorial question.',**changes):
    r=el.context(store,cid)
    return dict(candidate_id=cid,status=status,reason=reason,observation_id=r['observation_id'],finding_id=r['reviews']['finding_id'] if r['reviews'] else None,revision=(r['decision'] or {}).get('revision',0),**changes)

class EligibilityTests(unittest.TestCase):
    setUp=research_fixture.ResearchTests.setUp
    tearDown=research_fixture.ResearchTests.tearDown
    fetch=research_fixture.ResearchTests.fetch
    call=research_fixture.ResearchTests.call
    def test_pause_blocks_whole_batch_before_any_budget_or_run(self):
        el.save(self.s,'editor@example.com',decision(self.s,self.ids[0]))
        with self.assertRaisesRegex(Invalid,'paused'):research.begin(self.s,self.ids)
        self.assertEqual(self.s.db.execute('SELECT count(*) FROM budgets').fetchone()[0],0)
        self.assertEqual(self.s.db.execute('SELECT count(*) FROM research_runs').fetchone()[0],0)
        self.assertEqual(el.summary(self.s)[0]['status'],'HOLD');self.assertNotIn('reason',el.summary(self.s)[0])
        self.assertEqual(el.context(self.s,self.ids[0])['history'][0]['actor'],'editor@example.com')
    def test_allow_is_explicit_reversible_and_does_not_launch(self):
        cid=self.ids[0];el.save(self.s,'a',decision(self.s,cid))
        el.save(self.s,'b',decision(self.s,cid,'REFERENCE','Internal reference research about a specific mechanism.'))
        r=el.context(self.s,cid);self.assertEqual(r['decision']['status'],'REFERENCE');self.assertEqual(len(r['history']),2)
        self.assertEqual(r['decision']['revision'],2)
        self.assertEqual(self.s.db.execute('SELECT count(*) FROM research_runs').fetchone()[0],0)
        el.guard(self.s,cid);research.begin(self.s,[cid])
    def test_stale_edit_blank_reason_changed_evidence_and_validation(self):
        cid=self.ids[0];body=decision(self.s,cid);el.save(self.s,'a',body)
        with self.assertRaisesRegex(Invalid,'changed'):el.save(self.s,'b',body)
        with self.assertRaises(Invalid):el.save(self.s,'b',decision(self.s,cid,reason=''))
        with self.assertRaises(Invalid):el.save(self.s,'b',decision(self.s,cid,status='FAKE'))
        body=decision(self.s,cid)
        item=dict(self.s.get(cid)['latest'],observed_at='2026-11-23T12:01:00Z');self.s.ingest('live',item)
        with self.assertRaisesRegex(Invalid,'evidence changed'):el.save(self.s,'b',body)
    def test_active_batch_prevents_policy_race_and_worker_rechecks(self):
        cid=self.ids[0];body=decision(self.s,cid);rid=research.begin(self.s,[cid])
        with self.assertRaisesRegex(Invalid,'running'):el.save(self.s,'a',body)
        # Simulate a queued run restored with a held title: worker must still reject it.
        with self.s.db:self.s.db.execute('INSERT INTO research_eligibility VALUES (?,?,?,?,?,?,?)',(cid,body['observation_id'],1,'HOLD','Synthetic restored hold','a',self.s.clock()))
        calls=[]
        def fetch(*args):calls.append('fetch');return self.fetch(*args)
        research.execute(self.tmp.name,rid,fetch,self.call)
        self.assertEqual(calls,[]);self.assertEqual(self.s.db.execute('SELECT count(*) FROM budgets').fetchone()[0],0)
        self.assertIn('paused',research.state(self.s)['runs'][0]['jobs'][0]['error'])
    def test_mature_label_alone_is_not_a_spending_rule(self):
        cid=self.ids[0]
        item=dict(self.s.get(cid)['latest'],observed_at='2026-11-23T12:01:00Z',age_status='MATURE_LABEL_REVIEW_REQUIRED');self.s.ingest('live',item)
        self.assertIsNone(el.context(self.s,cid)['decision']);research.begin(self.s,[cid])
    def test_retention_removes_decision_and_history_with_its_evidence(self):
        cid=self.ids[0];el.save(self.s,'a',decision(self.s,cid))
        self.s.clock=lambda:'2026-12-23T12:00:00Z';self.s.purge()
        for table in ('research_eligibility','research_eligibility_events'):self.assertEqual(self.s.db.execute('SELECT count(*) FROM '+table).fetchone()[0],0)
        self.assertEqual(self.s.db.execute('PRAGMA foreign_key_check').fetchall(),[])
    def test_repeat_initialization_preserves_original_decision(self):
        cid=self.ids[0];el.save(self.s,'a',decision(self.s,cid));before=el.context(self.s,cid)
        el.initialize(self.s);el.initialize(self.s);self.assertEqual(before,el.context(self.s,cid))

class EligibilityReviewTests(unittest.TestCase):
    setUp=scorecard_fixture.ScorecardTests.setUp
    tearDown=scorecard_fixture.ScorecardTests.tearDown
    payload=scorecard_fixture.ScorecardTests.payload
    finish=scorecard_fixture.ScorecardTests.finish
    def test_incomplete_reviews_hidden_and_cannot_change_spending(self):
        fid=next(f for f in self.ids if sc.group(self.s,f)['required']==2)
        cid=self.s.db.execute('SELECT candidate_id FROM finding_versions WHERE id=?',(fid,)).fetchone()[0]
        p=self.payload(fid);p['answers']['q02'].update(value='no',comment='PRIVATE GATE REASON',tags=['Unsuitable content']);sc.save_labels(self.s,fid,'a@example.com',p,True)
        r=el.context(self.s,cid);self.assertIsNone(r['reviews']);self.assertTrue(r['blocked']);self.assertNotIn('PRIVATE GATE REASON',json.dumps(r))
        with patch.object(sc,'enabled',return_value=False):
            with self.assertRaisesRegex(Invalid,'assigned scorecard'):el.save(self.s,'b',decision(self.s,cid))
        self.assertEqual(el.summary(self.s),[])
        p=self.payload(fid,'b@example.com');sc.save_labels(self.s,fid,'b@example.com',p,True)
        r=el.context(self.s,cid);self.assertEqual(r['reviews']['gate_failures'],1);self.assertIsNone(r['decision'])
        el.save(self.s,'b@example.com',decision(self.s,cid))
        self.assertEqual(el.context(self.s,cid)['history'][0]['review_context']['finding_id'],fid)
        with self.assertRaisesRegex(Invalid,'paused'):research.begin(self.s,[cid],revision=True,evaluation={'group_id':sc.group(self.s,fid)['id']})

class EligibilityExperimentTests(unittest.TestCase):
    setUp=experiment_fixture.ExperimentTests.setUp
    tearDown=experiment_fixture.ExperimentTests.tearDown
    value=experiment_fixture.ExperimentTests.value
    create=experiment_fixture.ExperimentTests.create
    call=experiment_fixture.ExperimentTests.call
    def test_frozen_comparison_cannot_bypass_later_hold(self):
        eid=self.create(1);cid=self.s.db.execute('SELECT candidate_id FROM research_evidence WHERE id=?',(self.ids[0],)).fetchone()[0]
        el.save(self.s,'a',decision(self.s,cid))
        self.assertNotIn(cid,[r['candidate_id'] for r in ex.eligible(self.s,'F01')])
        with self.assertRaisesRegex(Invalid,'paused'):ex.begin(self.s,eid,'a',dict(request_id='held'))
        self.assertEqual(self.s.db.execute('SELECT count(*) FROM exp_batches').fetchone()[0],0)
        self.assertEqual(self.s.db.execute('SELECT count(*) FROM budgets').fetchone()[0],0)
        el.save(self.s,'a',decision(self.s,cid,'REFERENCE','Scoped internal reference comparison.'))
        bid=ex.begin(self.s,eid,'a',dict(request_id='allowed'))['id']
        with self.assertRaisesRegex(Invalid,'running'):el.save(self.s,'a',decision(self.s,cid))
        # Worker also checks held titles even if a batch was already queued externally.
        with self.s.db:self.s.db.execute("UPDATE research_eligibility SET status='HOLD' WHERE candidate_id=?",(cid,))
        calls=[]
        def call(p,c):calls.append(p);return self.call(p,c)
        ex.execute(self.tmp.name,bid,call,clock=lambda:self.at)
        self.assertEqual(calls,[]);self.assertEqual(self.s.db.execute('SELECT count(*) FROM budgets').fetchone()[0],0)

if __name__=='__main__':unittest.main()
