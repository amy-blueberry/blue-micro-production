import copy
import csv
import io
import json
import os
import threading
import unittest
import urllib.request
import urllib.error
from unittest.mock import patch
from intelligence import scorecards as sc, editorial, improvements, feeds, cloud_auth
from intelligence.core import Invalid
from intelligence.store import Store
from intelligence.server import make_server
from intelligence.tests import test_scorecards as fixtures


class ImprovementTests(unittest.TestCase):
    setUp=fixtures.ScorecardTests.setUp
    tearDown=fixtures.ScorecardTests.tearDown
    payload=fixtures.ScorecardTests.payload
    finish=fixtures.ScorecardTests.finish

    def failure(self,p):
        p['answers']['q05']=dict(value='no',comment='Synthetic claim lacks its supporting passage.',tags=['Unsupported claim'])
        return p

    def test_summary_counts_briefs_once_and_excludes_pending_peers(self):
        paired=next(fid for fid in self.ids if sc.group(self.s,fid)['required']==2)
        sc.save_labels(self.s,paired,'a@example.com',self.failure(self.payload(paired)),True)
        filters={'version_id':self.vid}
        self.assertEqual(improvements.report(self.s,'live',filters)['issues'],[])
        sc.save_labels(self.s,paired,'b@example.com',self.failure(self.payload(paired,'b@example.com')),True)
        report=improvements.report(self.s,'live',filters)
        self.assertEqual(report['issues'][0]['briefs'],1)
        self.assertEqual(report['issues'][0]['answers'],2)
        self.assertEqual(len(report['issues'][0]['source_ids']),2)
        self.assertIn(paired,improvements.markdown(report))
        self.assertIn('not a controlled model experiment',improvements.markdown(report))

    def test_model_prompt_filters_and_export_share_denominators(self):
        for i,fid in enumerate(self.ids[:2]):
            self.finish(fid)
            row=self.s.db.execute('SELECT payload FROM finding_versions WHERE id=?',(fid,)).fetchone()
            body=json.loads(row['payload']);body['agent']=dict(model='model-'+str(i),provider='fixture',prompt_hash='prompt-'+str(i))
            with self.s.db:self.s.db.execute('UPDATE finding_versions SET payload=? WHERE id=?',(json.dumps(body),fid))
        data=sc.evals(self.s,'live',dict(version_id=self.vid,model='model-1',prompt_hash='prompt-1',**{'from':'2026-11-28','to':'2026-11-28'}))
        self.assertEqual(data['counts']['briefs'],1)
        self.assertTrue(all(r['finding_id']==self.ids[1] for r in data['rows']))
        exported=list(csv.DictReader(io.StringIO(sc.export_csv(data))))
        self.assertEqual(len(exported),13*data['counts']['submissions'])
        self.assertTrue(all(r['model']=='model-1' and r['prompt_hash']=='prompt-1' for r in exported))
        self.assertEqual(sc.evals(self.s,'live',dict(version_id=self.vid,model='model-1',prompt_hash='prompt-0'))['counts']['submissions'],0)
        for f in ({'from':'bad'},{'from':'2026-12-01','to':'2026-11-01'}):
            with self.assertRaises(Invalid):sc.evals(self.s,'live',dict(version_id=self.vid,**f))

    def lesson(self):
        feeds.listing(self.s)
        fid=self.ids[0];g=self.finish(fid,self.failure)
        feed_id=self.s.db.execute('SELECT id FROM feed_definitions LIMIT 1').fetchone()[0]
        cid=self.s.db.execute('SELECT candidate_id FROM finding_versions WHERE id=?',(fid,)).fetchone()[0]
        row=self.s.db.execute('SELECT id,payload FROM observations WHERE candidate_id=?',(cid,)).fetchone()
        body=json.loads(row['payload']);body['feed_ids']=[feed_id]
        with self.s.db:self.s.db.execute('UPDATE observations SET payload=? WHERE id=?',(json.dumps(body),row['id']))
        value=dict(author='editor@example.test',kind='PREFERENCE',text='State the source scope before making a claim.',feed_id=feed_id,retention_confirmed=True,
                   evaluation_ids=[r['id'] for r in sc.submissions(self.s,g['id'])],request_id='fixture-request',expected_effect='Fewer unsupported claims',success_check='Review matching new briefs with the same scorecard.')
        return value

    def test_proposal_idempotence_approval_retirement_and_stale_decision(self):
        value=self.lesson();lid=editorial.propose(self.s,value)
        self.assertEqual(lid,editorial.propose(self.s,value));self.assertEqual(editorial.context(self.s,[value['feed_id']]),[])
        with self.assertRaises(Invalid):editorial.propose(self.s,dict(value,text='Changed text'))
        editorial.decide(self.s,dict(id=lid,status='APPROVED',author='reviewer@example.test',expected_status='DRAFT',reason='Reviewed against the source scorecards.'))
        self.assertEqual(editorial.context(self.s,[value['feed_id']])[0]['id'],lid)
        with self.assertRaises(Invalid):editorial.decide(self.s,dict(id=lid,status='RETIRED',author='other',expected_status='DRAFT'))
        editorial.decide(self.s,dict(id=lid,status='RETIRED',author='reviewer@example.test',expected_status='APPROVED',reason='Test found the instruction too broad.'))
        self.assertEqual(editorial.context(self.s,[value['feed_id']]),[])
        lesson=editorial.listing(self.s)['lessons'][0]
        self.assertEqual(len(lesson['events']),2);self.assertEqual(lesson['success_check'],value['success_check'])
        self.assertIn('too broad',lesson['events'][-1]['reason'])

    def test_summary_expires_but_original_lessons_remain_separate(self):
        value=self.lesson();editorial.propose(self.s,value)
        self.at='2027-01-01T12:00:00Z';self.s.purge()
        result=improvements.report(self.s,'live',{'version_id':self.vid})
        self.assertEqual(result['issues'],[]);self.assertEqual(result['evaluations']['counts']['briefs'],0)
        self.assertEqual(editorial.listing(self.s)['lessons'][0]['text'],value['text'])

    def test_report_http_blindness_and_feature_switch(self):
        fid=next(fid for fid in self.ids if sc.group(self.s,fid)['required']==2)
        sc.save_labels(self.s,fid,'a@example.com',self.failure(self.payload(fid)),True)
        with patch.dict(os.environ,{'BUMPP_PUBLIC_ORIGIN':'https://intelligence.bumpp.gg','BUMPP_IAP_AUDIENCE':'test'}),patch.object(cloud_auth,'verify',side_effect=lambda assertion,audience:assertion):
            server=make_server(self.tmp.name,0);thread=threading.Thread(target=server.serve_forever,daemon=True);thread.start()
            req=urllib.request.Request('http://127.0.0.1:'+str(server.server_port)+'/api/evals/report?dataset=live&version_id='+self.vid,headers={'Host':'intelligence.bumpp.gg','X-Goog-IAP-JWT-Assertion':'b@example.com'})
            try:
                with patch('intelligence.server.Store',side_effect=lambda d:Store(d,clock=lambda:self.at)):
                    data=json.load(urllib.request.urlopen(req));self.assertEqual(data['issues'],[])
                    with patch.dict(os.environ,{'BUMPP_SCORECARDS_ENABLED':'0'}):
                        with self.assertRaises(urllib.error.HTTPError):urllib.request.urlopen(req)
            finally:server.shutdown();server.server_close();thread.join()
