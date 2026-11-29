import json
import unittest
from intelligence import operations as ops, scorecards
from intelligence.core import Invalid
from intelligence.tests import test_scorecards as fixtures

class OperationsTests(unittest.TestCase):
    setUp=fixtures.ScorecardTests.setUp
    tearDown=fixtures.ScorecardTests.tearDown
    payload=fixtures.ScorecardTests.payload
    finish=fixtures.ScorecardTests.finish
    def configure(self,**overrides):return ops.configure(self.s,'lead@example.test',dict(operation='settings',auto_assign=True,weekly_reports=False,due_days=3,max_open=5,**overrides))
    def test_balanced_assignments_respect_caps_existing_claims_and_pause(self):
        ops.initialize(self.s)
        for email in ('a@example.test','b@example.test'):ops.configure(self.s,'lead',dict(operation='member',email=email,active=True))
        scorecards.context(self.s,self.ids[0],'manual@example.test',claim=True)
        ops.configure(self.s,'lead',dict(operation='settings',auto_assign=True,weekly_reports=False,due_days=3,max_open=2))
        result=ops.allocate(self.s);self.assertGreater(result['assigned'],0);self.assertEqual(ops.allocate(self.s)['assigned'],0)
        self.assertTrue(self.s.db.execute("SELECT 1 FROM sc_assignments WHERE reviewer='manual@example.test'").fetchone())
        for email in ('a@example.test','b@example.test'):self.assertLessEqual(self.s.db.execute('SELECT count(*) FROM sc_assignments WHERE reviewer=?',(email,)).fetchone()[0],2)
        for row in self.s.db.execute('SELECT g.required,count(a.reviewer) AS assigned FROM sc_groups g LEFT JOIN sc_assignments a ON a.group_id=g.id GROUP BY g.id'):self.assertLessEqual(row['assigned'],row['required'])
        ops.configure(self.s,'lead',dict(operation='member',email='a@example.test',active=False))
        self.at='2026-12-02T12:00:00Z';state=ops.state(self.s,'a@example.test');self.assertTrue(any(a['overdue'] for q in state['queue'] for a in q['assignments']))
        self.assertNotIn('answers',json.dumps(state['queue']))
    def test_reports_are_idempotent_aggregates_and_expire_with_source_reviews(self):
        self.finish(self.ids[0]);ops.initialize(self.s)
        first=ops.generate_report(self.s,'2026-11-23','2026-11-29');again=ops.generate_report(self.s,'2026-11-23','2026-11-29');self.assertEqual(first['id'],again['id']);self.assertTrue(again['existing'])
        body=json.loads(self.s.db.execute('SELECT payload FROM quality_reports').fetchone()[0]);self.assertNotIn('rows',body);self.assertEqual(body['counts']['briefs'],1)
        self.assertIn('Team quality summary',ops.report_markdown(self.s,first['id']))
        refreshed=ops.generate_report(self.s,'2026-11-23','2026-11-29',replace=True);self.assertEqual(first['id'],refreshed['id']);self.assertFalse(refreshed['existing'])
        self.assertEqual(self.s.db.execute('SELECT count(*) FROM quality_reports').fetchone()[0],1)
        self.at='2027-01-01T12:00:00Z';self.s.purge();ops.purge_reports(self.s)
        self.assertEqual(self.s.db.execute('SELECT count(*) FROM quality_reports').fetchone()[0],0)
    def test_scheduler_disabled_by_default_and_creates_one_completed_week(self):
        ops.initialize(self.s);ops.tick(self.s);self.assertEqual(self.s.db.execute('SELECT count(*) FROM quality_reports').fetchone()[0],0)
        ops.configure(self.s,'lead',dict(operation='settings',auto_assign=False,weekly_reports=True,due_days=3,max_open=5))
        ops.tick(self.s);ops.tick(self.s);self.assertEqual(self.s.db.execute('SELECT count(*) FROM quality_reports').fetchone()[0],1)
        r=json.loads(self.s.db.execute('SELECT payload FROM quality_reports').fetchone()[0]);self.assertEqual((r['start'],r['end']),('2026-11-16','2026-11-22'))
    def test_hosted_roster_requires_team_domain_and_valid_settings(self):
        with self.assertRaises(Invalid):ops.configure(self.s,'lead',dict(operation='member',email='person@example.com',active=True),hosted=True)
        ops.configure(self.s,'lead',dict(operation='member',email='Teammate@houseofblueberry.com',active=True),hosted=True)
        self.assertEqual(ops.state(self.s,'lead')['roster'][0]['email'],'teammate@houseofblueberry.com')
        with self.assertRaises(Invalid):ops.configure(self.s,'lead',dict(operation='settings',auto_assign=True,weekly_reports=False,due_days=0,max_open=5))
