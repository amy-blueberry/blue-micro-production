import json
import uuid
import unittest
from unittest.mock import patch
from intelligence import followups as fu, scorecards, operations, findings, research_agent
from intelligence.core import Invalid
from intelligence.tests import test_scorecards as fixtures

class FollowupTests(unittest.TestCase):
    setUp=fixtures.ScorecardTests.setUp
    tearDown=fixtures.ScorecardTests.tearDown
    payload=fixtures.ScorecardTests.payload
    finish=fixtures.ScorecardTests.finish

    def plan(self,fid=None,**overrides):
        fid=fid or self.ids[0]
        return dict(operation='save',finding_id=fid,owner='a@example.com',due_date='2026-12-12',question='Look for dated audience evidence.',request_id=uuid.uuid4().hex,**overrides)
    def create(self):
        self.finish(self.ids[0]);body=self.plan();return fu.save(self.s,'a@example.com',body),body
    def update(self,rid,**changes):
        item=fu.detail(self.s,rid,'a@example.com')['item']
        return dict(id=rid,revision=item['revision'],operation='save',owner=item['owner'],due_date=item['due_date'],question=item['question'],reason='Synthetic plan update.',request_id=uuid.uuid4().hex,**changes)

    def test_requires_completed_reviews_and_hides_pending_information(self):
        fid=next(f for f in self.ids if scorecards.group(self.s,f)['required']==2)
        p=self.payload(fid);p['answers']['q05']=dict(value='no',comment='PRIVATE pending note',tags=['Unsupported claim'])
        scorecards.save_labels(self.s,fid,'a@example.com',p,True)
        with self.assertRaisesRegex(Invalid,'Finish all'):fu.context(self.s,fid,'b@example.com')
        with self.assertRaisesRegex(Invalid,'Finish all'):fu.save(self.s,'b@example.com',self.plan(fid))
        self.assertEqual(fu.listing(self.s,'b@example.com')['items'],[])

    def test_save_idempotency_unique_open_and_no_paid_work(self):
        self.finish(self.ids[0]);body=self.plan()
        before=dict(self.s.db.execute('SELECT key,value FROM meta'))
        with patch.object(research_agent,'begin',side_effect=AssertionError('No model calls')):
            result=fu.save(self.s,'a@example.com',body)
            self.assertEqual(fu.save(self.s,'a@example.com',body)['id'],result['id'])
            with self.assertRaisesRegex(Invalid,'already has an open'):fu.save(self.s,'a@example.com',self.plan())
        self.assertEqual(self.s.db.execute('SELECT count(*) FROM research_followups').fetchone()[0],1)
        self.assertEqual(self.s.db.execute('SELECT count(*) FROM research_followup_events').fetchone()[0],1)
        self.assertTrue(all(dict(self.s.db.execute('SELECT key,value FROM meta'))[k]==v for k,v in before.items()))
        with self.assertRaisesRegex(Invalid,'already used'):fu.save(self.s,'b@example.com',body)
        with self.assertRaisesRegex(Invalid,'already used'):fu.save(self.s,'a@example.com',dict(body,question='Changed'))

    def test_dates_ownership_and_stale_edits(self):
        self.finish(self.ids[0])
        for date in ('2026-11-27','2027-01-01','2026-02-30','2026-12-27'):
            with self.assertRaises(Invalid):fu.save(self.s,'a@example.com',dict(self.plan(),due_date=date))
        with self.assertRaises(Invalid):fu.save(self.s,'a@example.com',dict(self.plan(),owner='unknown@example.com'))
        operations.configure(self.s,'a@example.com',dict(operation='member',email='b@example.com',active=True))
        result=fu.save(self.s,'a@example.com',self.plan());edit=self.update(result['id']);edit['owner']='b@example.com'
        fu.save(self.s,'a@example.com',edit)
        with self.assertRaisesRegex(Invalid,'teammate changed'):fu.save(self.s,'a@example.com',dict(edit,request_id=uuid.uuid4().hex))
        self.assertEqual(fu.detail(self.s,result['id'],'a@example.com')['item']['owner'],'b@example.com')

    def test_due_complete_cancel_reopen_and_audit_preserve_reviews(self):
        result,_=self.create();rid=result['id'];labels=[tuple(r) for r in self.s.db.execute('SELECT * FROM sc_submissions')]
        self.at='2026-12-12T12:00:00Z';self.assertTrue(fu.listing(self.s,'a@example.com')['items'][0]['due'])
        body=self.update(rid);body.update(operation='complete',outcome='No new evidence was found in the inspected source.')
        fu.save(self.s,'b@example.com',body)
        self.assertFalse(fu.listing(self.s,'a@example.com')['items'][0]['due'])
        with self.assertRaisesRegex(Invalid,'closed'):fu.save(self.s,'a@example.com',self.update(rid))
        body=self.update(rid);body.update(operation='reopen',due_date='2026-12-15');fu.save(self.s,'a@example.com',body)
        body=self.update(rid);body.update(operation='cancel',outcome='No longer a research priority.');fu.save(self.s,'a@example.com',body)
        item=fu.detail(self.s,rid,'a@example.com')['item'];self.assertEqual(item['status'],'CANCELLED')
        self.assertEqual(len(item['history']),4);self.assertEqual(item['history'][2]['actor'],'b@example.com')
        self.assertEqual([tuple(r) for r in self.s.db.execute('SELECT * FROM sc_submissions')],labels)
        self.assertEqual(item['history'][2]['snapshot']['outcome'],'No new evidence was found in the inspected source.')

    def test_original_version_preserved_newer_brief_visible_and_reopen_conflict(self):
        result,_=self.create();rid=result['id'];f=self.s.db.execute('SELECT * FROM finding_versions WHERE id=?',(self.ids[0],)).fetchone()
        body=json.loads(f['payload']);body.update(candidate_id=f['candidate_id'],base_version=f['version'],inspection_confirmed=True)
        new_id=findings.save(self.s,body);scorecards.sync_groups(self.s,'live');self.finish(new_id)
        item=fu.detail(self.s,rid,'a@example.com')['item'];self.assertEqual(item['finding_id'],self.ids[0]);self.assertEqual(item['latest_finding_id'],new_id)
        self.assertEqual(fu.context(self.s,new_id,'a@example.com')['existing']['id'],rid)
        body=self.update(rid);body.update(operation='cancel',outcome='Replace with new evidence question.');fu.save(self.s,'a@example.com',body)
        fu.save(self.s,'a@example.com',self.plan(new_id))
        body=self.update(rid);body['operation']='reopen'
        with self.assertRaisesRegex(Invalid,'already has an open'):fu.save(self.s,'a@example.com',body)

    def test_parallel_creation_produces_one_open_plan(self):
        from concurrent.futures import ThreadPoolExecutor
        from intelligence.store import Store
        import threading
        self.finish(self.ids[0]);fu.initialize(self.s);barrier=threading.Barrier(2)
        def create(_):
            store=Store(self.tmp.name,clock=lambda:self.at)
            try:
                barrier.wait()
                try:return fu.save(store,'a@example.com',self.plan())
                except Invalid:return None
            finally:store.close()
        with ThreadPoolExecutor(max_workers=2) as pool:results=list(pool.map(create,range(2)))
        self.assertEqual(sum(r is not None for r in results),1)
        self.assertEqual(self.s.db.execute('SELECT count(*) FROM research_followups').fetchone()[0],1)

    def test_retention_deadline_clamps_suggestion_and_still_allows_closure(self):
        result,_=self.create()
        self.at='2026-12-26T12:00:00Z'
        context=fu.context(self.s,self.ids[0],'a@example.com')
        self.assertEqual(context['suggested_date'],'2026-12-26')
        self.at='2026-12-27T01:00:00Z'
        with self.assertRaises(Invalid):fu.save(self.s,'a@example.com',dict(self.update(result['id']),due_date='2026-12-27'))
        body=self.update(result['id']);body.update(operation='complete',outcome='Evidence is expiring; no new conclusion.')
        fu.save(self.s,'a@example.com',body)
        self.assertEqual(fu.detail(self.s,result['id'],'a@example.com')['item']['status'],'DONE')

    def test_retention_cascades_and_repeat_initialization(self):
        result,_=self.create();before=[tuple(r) for r in self.s.db.execute('SELECT * FROM research_followups')]
        fu.initialize(self.s);fu.initialize(self.s);self.assertEqual(before,[tuple(r) for r in self.s.db.execute('SELECT * FROM research_followups')])
        self.at='2027-01-01T12:00:00Z';self.s.purge()
        for table in ('research_followups','research_followup_events'):self.assertEqual(self.s.db.execute('SELECT count(*) FROM '+table).fetchone()[0],0)
        self.assertEqual(self.s.db.execute('PRAGMA foreign_key_check').fetchall(),[])
        with self.assertRaises(Invalid):fu.detail(self.s,result['id'],'a@example.com')
