import copy
import csv
import io
import json
import os
import tempfile
import threading
import unittest
import urllib.request
import urllib.error
from unittest.mock import patch
from intelligence.store import Store
from intelligence import scorecards as sc, findings, research_agent, editorial, cloud_auth
from intelligence.core import Invalid
from intelligence.server import make_server


class ScorecardTests(unittest.TestCase):
    def setUp(self):
        self.tmp=tempfile.TemporaryDirectory();self.at='2026-11-28T12:00:00Z'
        self.s=Store(self.tmp.name,clock=lambda:self.at);research_agent.initialize(self.s);sc.initialize(self.s)
        self.ids=[]
        for i in range(10):
            cid=self.s.ingest('live',dict(source_id='scorecard-test-'+str(i),origin='catalog_title',title='Synthetic title '+str(i),channel_name='Synthetic publisher',feed_ids=['F11'],url='https://a24films.com/films/test-'+str(i),observed_at=self.at,published_at=None))
            body=dict(candidate_id=cid,author='Fixture',headline='Synthetic brief',source_url='https://a24films.com/films/test-'+str(i),coverage='Synthetic synopsis',observed='Synthetic conflict',meaning='A research hypothesis',action='WATCH',rationale='Need more evidence',confidence='Low',gaps='No audience data',next_step='Inspect source',owner='Fixture',inspection_confirmed=True)
            self.ids.append(findings.save(self.s,body))
        sc.sync_groups(self.s,'live')
        self.vid=sc.group(self.s,self.ids[0])['version_id']
        self.card=sc.version(self.s,self.vid)['definition']
    def tearDown(self):self.s.close();self.tmp.cleanup()
    def payload(self,fid,actor='a@example.com'):
        c=sc.context(self.s,fid,actor,claim=True)
        return dict(version_id=c['group']['version_id'],draft_revision=c['draft_revision'],answers={q['key']:dict(value='yes',comment='',tags=[]) for q in c['scorecard']['definition']['questions']},decision='PURSUE')
    def finish(self,fid,first=None):
        g=sc.group(self.s,fid)
        actors=['a@example.com','b@example.com'][:g['required']]
        for actor in actors:
            p=self.payload(fid,actor)
            if first:p=first(p)
            sc.save_labels(self.s,fid,actor,p,submit=True)
        return g
    def test_withdrawal_preserves_history_and_does_not_reassign(self):
        fid=self.ids[0];old=self.s.db.execute('SELECT payload FROM finding_versions WHERE id=?',(fid,)).fetchone()[0]
        editorial.comment(self.s,dict(finding_id=fid,section='general',kind='PREFERENCE',author='QA',text='Repair before team review.'))
        comments=self.s.db.execute('SELECT count(*) FROM finding_comments').fetchone()[0]
        sc.withdraw_unstarted(self.s,fid,'Requested by editor','Unsupported claim; replacing draft.')
        sc.sync_groups(self.s,'live')
        self.assertFalse(self.s.db.execute('SELECT 1 FROM sc_groups WHERE finding_id=?',(fid,)).fetchone())
        self.assertEqual(self.s.db.execute('SELECT payload FROM finding_versions WHERE id=?',(fid,)).fetchone()[0],old)
        self.assertEqual(self.s.db.execute('SELECT count(*) FROM finding_comments').fetchone()[0],comments)
        self.assertTrue(next(f for f in findings.listing(self.s,'live') if f['id']==fid)['withdrawal'])
        self.assertEqual(self.s.db.execute('SELECT count(*) FROM sc_submissions').fetchone()[0],0)
    def test_withdrawal_rejects_claimed_review_without_deleting_work(self):
        fid=self.ids[0];p=self.payload(fid);sc.save_labels(self.s,fid,'a@example.com',p)
        with self.assertRaises(Invalid):sc.withdraw_unstarted(self.s,fid,'Editor','Replace flawed draft.')
        self.assertEqual(sc.context(self.s,fid,'a@example.com')['draft_revision'],1)
        self.assertFalse(self.s.db.execute('SELECT 1 FROM finding_withdrawals WHERE finding_id=?',(fid,)).fetchone())
    def test_twenty_percent_persisted_and_versions_pin_on_publish(self):
        groups=sc.summary(self.s,'live','a@example.com')['groups']
        self.assertEqual(sum(g['required']==2 for g in groups),2)
        self.assertEqual([g['required'] for g in groups],[g['required'] for g in sc.summary(self.s,'live','b@example.com')['groups']])
        v=sc.version(self.s,self.vid)
        draft=sc.edit(self.s,'b@example.com',dict(operation='clone',id=self.vid))['id']
        self.assertEqual(sc.edit(self.s,'a@example.com',dict(operation='clone',id=self.vid))['id'],draft)
        body=copy.deepcopy(v['definition']);body['questions'][0]['text']='Changed question'
        sc.edit(self.s,'b@example.com',dict(operation='publish',id=draft,revision=1,definition=body))
        self.assertEqual(sc.version(self.s,self.vid)['status'],'retired')
        c=sc.context(self.s,self.ids[0],'a@example.com')
        self.assertEqual(c['scorecard']['definition']['questions'][0]['text'],v['definition']['questions'][0]['text'])
        with self.assertRaises(Invalid):sc.edit(self.s,'a@example.com',dict(operation='save',id=draft,revision=2,definition=body))
        self.assertEqual(sc.version(self.s,draft)['published_by'],'b@example.com')
    def test_draft_conflicts_and_invalid_metric_mappings(self):
        draft=sc.edit(self.s,'a',dict(operation='clone',id=self.vid))['id']
        sc.edit(self.s,'a',dict(operation='save',id=draft,revision=1,definition=self.card))
        with self.assertRaises(Invalid):sc.edit(self.s,'b',dict(operation='save',id=draft,revision=1,definition=self.card))
        bad=copy.deepcopy(self.card);bad['questions'][1]['metric_key']='suitability_label'
        with self.assertRaises(Invalid):sc.edit(self.s,'b',dict(operation='publish',id=draft,revision=2,definition=bad))
        self.assertEqual(sc.version(self.s,self.vid)['status'],'live')
    def test_no_validation_gate_canonicalization_and_idempotence(self):
        fid=self.ids[0];p=self.payload(fid)
        p['answers']['q02']['value']='no'
        with self.assertRaises(Invalid):sc.save_labels(self.s,fid,'a@example.com',p,True)
        p['answers']['q02'].update(comment='Requires the mature theme.',tags=['Unsuitable content'])
        p['answers']['q03']={'value':'forged value'}
        r=sc.save_labels(self.s,fid,'a@example.com',p,True)
        self.assertEqual(r,sc.save_labels(self.s,fid,'a@example.com',p,True))
        body=sc.context(self.s,fid,'a@example.com')['submission']['answers']
        self.assertEqual(body['decision'],'DROP');self.assertEqual(body['answers']['q03']['value'],'skipped')
        self.assertEqual(body['answers']['q13']['value'],'skipped')
        p['answers']['q01']['value']='no'
        with self.assertRaises(Invalid):sc.save_labels(self.s,fid,'a@example.com',p,True)
    def test_stale_drafts_unknown_tags_and_forged_skips(self):
        fid=self.ids[0];p=self.payload(fid)
        self.assertEqual(sc.save_labels(self.s,fid,'a@example.com',p)['draft_revision'],1)
        with self.assertRaises(Invalid):sc.save_labels(self.s,fid,'a@example.com',p)
        p['draft_revision']=1;p['answers']['q01']['value']='skipped'
        with self.assertRaises(Invalid):sc.save_labels(self.s,fid,'a@example.com',p,True)
        p['answers']['q01']=dict(value='no',comment='Incorrect rating',tags=['invented'])
        with self.assertRaises(Invalid):sc.save_labels(self.s,fid,'a@example.com',p,True)
        p['answers']['q01']=dict(value='na',comment='',tags=[])
        with self.assertRaises(Invalid):sc.save_labels(self.s,fid,'a@example.com',p,True)
    def test_independent_reviews_and_pending_groups_absent_from_evals(self):
        fid=next(fid for fid in self.ids if sc.group(self.s,fid)['required']==2)
        p=self.payload(fid);p['answers']['q05']=dict(value='no',comment='PRIVATE FIRST REVIEW',tags=['Unsupported claim'])
        sc.save_labels(self.s,fid,'a@example.com',p,True)
        c=sc.context(self.s,fid,'b@example.com',claim=True)
        self.assertNotIn('PRIVATE FIRST REVIEW',json.dumps(c));self.assertEqual(c['reviews'],[])
        self.assertEqual(sc.evals(self.s,'live',{'version_id':self.vid})['counts']['submissions'],0)
        with self.assertRaises(Invalid):sc.context(self.s,fid,'c@example.com',claim=True)
        p=self.payload(fid,'b@example.com');sc.save_labels(self.s,fid,'b@example.com',p,True)
        self.assertIn('PRIVATE FIRST REVIEW',json.dumps(sc.context(self.s,fid,'b@example.com')))
        with self.assertRaises(Invalid):sc.revision_packet(self.s,fid,'a@example.com')
        packet=sc.revision_packet(self.s,fid,'a@example.com','Check claim five against its passage.')
        self.assertEqual(len(packet['submissions']),2)
    def test_consistency_filters_privacy_and_current_corrections(self):
        fid=next(fid for fid in self.ids if sc.group(self.s,fid)['required']==2)
        self.finish(fid)
        data=sc.evals(self.s,'live',{'version_id':self.vid})
        self.assertEqual(data['consistency']['pairs'],1)
        self.assertEqual(data['consistency']['differences'],[])
        body=self.payload(fid)
        old=sc.context(self.s,fid,'a@example.com')['submission']
        body.update(submission_id=old['id'],correction_reason='Correct the synthetic claim judgment.')
        body['answers']['q05']=dict(value='no',comment='Synthetic private correction',tags=['Unsupported claim'])
        sc.correct_labels(self.s,fid,'a@example.com',body)
        # Corrected labels mark the group non-independent and cannot inflate reliability.
        data=sc.evals(self.s,'live',{'version_id':self.vid})
        self.assertEqual(data['consistency']['pairs'],0)
        self.assertEqual(data['consistency']['excluded']['non_independent'],1)

    def test_consistency_date_filter_requires_both_submissions(self):
        fid=next(fid for fid in self.ids if sc.group(self.s,fid)['required']==2)
        p=self.payload(fid);sc.save_labels(self.s,fid,'a@example.com',p,True)
        pending=sc.evals(self.s,'live',{'version_id':self.vid})
        self.assertEqual(pending['consistency']['differences'],[])
        self.assertEqual(pending['consistency']['pairs'],0)
        self.at='2026-11-29T12:00:00Z'
        p=self.payload(fid,'b@example.com');p['answers']['q05']=dict(value='no',comment='Synthetic disagreement',tags=['Unsupported claim'])
        sc.save_labels(self.s,fid,'b@example.com',p,True)
        full=sc.evals(self.s,'live',{'version_id':self.vid})
        self.assertEqual(full['consistency']['differences'][0]['questions'],[dict(key='q05',values=['yes','no'])])
        filtered=sc.evals(self.s,'live',{'version_id':self.vid,'to':'2026-11-28'})
        self.assertEqual(filtered['consistency']['excluded']['incomplete'],1)
        self.assertEqual(filtered['consistency']['differences'],[])
        self.assertNotIn('Synthetic disagreement',json.dumps(filtered))

    def test_workspace_summary_exposes_only_own_assignment_state(self):
        fid=next(fid for fid in self.ids if sc.group(self.s,fid)['required']==2)
        p=self.payload(fid)
        p['answers']['q05']=dict(value='no',comment='PRIVATE DRAFT',tags=['Unsupported claim'])
        sc.save_labels(self.s,fid,'a@example.com',p)
        a=next(g for g in sc.summary(self.s,'live','a@example.com')['groups'] if g['finding_id']==fid)
        b=next(g for g in sc.summary(self.s,'live','b@example.com')['groups'] if g['finding_id']==fid)
        self.assertTrue(a['claimed']);self.assertFalse(a['mine'])
        self.assertFalse(b['claimed']);self.assertFalse(b['mine']);self.assertEqual(b['assigned'],1)
        self.assertNotIn('PRIVATE DRAFT',json.dumps(b))
        p['draft_revision']=1
        sc.save_labels(self.s,fid,'a@example.com',p,True)
        a=next(g for g in sc.summary(self.s,'live','a@example.com')['groups'] if g['finding_id']==fid)
        self.assertTrue(a['mine']);self.assertEqual(a['completed'],1)

    def test_hand_counted_ten_submission_metrics_and_csv(self):
        # 6 single-review + 2 paired-review briefs = ten submissions.
        singles=[f for f in self.ids if sc.group(self.s,f)['required']==1][:6]
        pairs=[f for f in self.ids if sc.group(self.s,f)['required']==2]
        def gate(p):p['answers']['q02']=dict(value='no',comment='Unsuitable',tags=['Unsuitable content']);return p
        self.finish(singles[0],gate)
        for f in singles[1:]+pairs:self.finish(f)
        data=sc.evals(self.s,'live',{'version_id':self.vid})
        self.assertEqual(data['counts'],dict(submissions=10,briefs=8,titles=8,gated=1))
        self.assertEqual(data['metrics']['overall_pass']['denominator'],9)
        self.assertEqual(data['metrics']['claims_supported']['yes'],9)
        self.assertEqual(data['metrics']['creative_fit'],dict(yes=9,denominator=9))
        self.assertEqual(data['agreement']['denominator'],26);self.assertEqual(data['agreement']['equal'],26)
        self.assertEqual(len(list(csv.reader(io.StringIO(sc.export_csv(data))))),131)
        filtered=sc.evals(self.s,'live',{'version_id':self.vid,'reviewer':'b@example.com'})
        self.assertEqual(filtered['counts']['submissions'],2);self.assertEqual(filtered['agreement']['pairs'],0)
        self.assertEqual(sc.evals(self.s,'live',{'version_id':self.vid,'feed':'F01'})['rows'],[])
        self.assertEqual(sc.evals(self.s,'live',{'version_id':self.vid,'from':'2026-11-29'})['rows'],[])
        data['rows'][0]['answers']['q01']['comment']='=1+1'
        self.assertIn("'=1+1",sc.export_csv(data))
    def test_expiry_deletes_dependent_labels_and_preserves_definitions(self):
        fid=self.ids[0];self.finish(fid)
        self.at='2027-01-01T12:00:00Z';self.s.purge()
        for table in ('sc_groups','sc_assignments','sc_submissions'):self.assertEqual(self.s.db.execute('SELECT count(*) FROM '+table).fetchone()[0],0)
        self.assertEqual(sc.version(self.s,self.vid)['status'],'live')
    def test_revision_keeps_labels_on_budget_failure_and_records_provenance(self):
        fid=self.ids[0];g=self.finish(fid);packet=sc.revision_packet(self.s,fid,'a@example.com')
        cid=self.s.db.execute('SELECT candidate_id FROM finding_versions WHERE id=?',(fid,)).fetchone()[0]
        with patch.dict(os.environ,{'ANTHROPIC_API_KEY':'fixture','FIRECRAWL_API_KEY':'fixture'}):
            with patch.object(research_agent,'check_allowance',side_effect=Invalid('Budget exhausted')):
                with self.assertRaises(Invalid):research_agent.begin(self.s,[cid],revision=True,evaluation=packet)
            self.assertEqual(len(sc.submissions(self.s,g['id'])),g['required'])
            rid=research_agent.begin(self.s,[cid],revision=True,evaluation=packet)
            self.assertEqual(rid,research_agent.begin(self.s,[cid],revision=True,evaluation=packet))
            def fetch(url,key):return {'markdown':'A fictional protagonist struggles to belong. '+('Synthetic story evidence. '*10),'metadata':{'url':url}}
            def call(p,cfg):
                self.assertEqual(p['revision']['evaluations']['submissions'],packet['submissions'])
                return dict(headline='Revised synthetic brief',observations=[dict(text='The page describes belonging.',passage_id=p['evidence']['passages'][0]['id'])],meaning='Hypothesis only',rationale='Needs scene inspection',gaps='No audience evidence',next_step='Inspect scene',action='WATCH',feedback_response='Addressed the reviewer labels.'),{}
            research_agent.execute(self.tmp.name,rid,fetch,call)
            result=max(findings.listing(self.s,'live'),key=lambda x:(x['candidate_id']==cid,x['version']))
            self.assertEqual(result['version'],2);self.assertEqual(result['agent']['evaluation_ids'],[r['id'] for r in packet['submissions']])
        self.assertEqual(len(sc.submissions(self.s,g['id'])),g['required'])
    def test_pending_reviews_block_legacy_revision_routes(self):
        cid=self.s.db.execute('SELECT candidate_id FROM finding_versions WHERE id=?',(self.ids[0],)).fetchone()[0]
        with self.assertRaisesRegex(Invalid,'scorecard reviews'):research_agent.begin(self.s,[cid])
    def test_correction_is_append_only_and_does_not_inflate_counts(self):
        fid=self.ids[0];g=self.finish(fid)
        old=sc.context(self.s,fid,'a@example.com')['submission']
        p=self.payload(fid);p.update(submission_id=old['id'],correction_reason='Misread the cited passage.')
        p['answers']['q05']=dict(value='no',comment='The passage does not support this claim.',tags=['Unsupported claim'])
        r=sc.correct_labels(self.s,fid,'a@example.com',p)
        self.assertNotEqual(r['id'],old['id']);self.assertEqual(r,sc.correct_labels(self.s,fid,'a@example.com',p))
        c=sc.context(self.s,fid,'a@example.com')
        self.assertEqual(c['corrections'][0]['answers']['answers']['q05']['value'],'yes')
        self.assertEqual(c['submission']['answers']['answers']['q05']['value'],'no')
        self.assertEqual(c['group']['independent'],0)
        self.assertEqual(len(sc.submissions(self.s,g['id'])),g['required'])
        with self.assertRaises(Invalid):sc.correct_labels(self.s,fid,'someone-else@example.com',p)

    def test_reassignment_releases_place_and_preserves_audit(self):
        fid=self.ids[0];p=self.payload(fid)
        sc.save_labels(self.s,fid,'a@example.com',p)
        sc.release_assignment(self.s,fid,'coordinator@example.com','a@example.com','Reviewer unavailable')
        c=sc.context(self.s,fid,'b@example.com',claim=True)
        self.assertEqual(c['draft'],{})
        self.assertEqual(self.s.db.execute('SELECT count(*) FROM sc_assignment_events').fetchone()[0],1)
        sc.save_labels(self.s,fid,'b@example.com',self.payload(fid,'b@example.com'),True)
        with self.assertRaises(Invalid):sc.release_assignment(self.s,fid,'coordinator','b@example.com','Cannot release submitted review')
    def test_concurrent_publish_and_submit_are_atomic(self):
        draft=sc.edit(self.s,'a',dict(operation='clone',id=self.vid))['id']
        results=[];barrier=threading.Barrier(2)
        def publish():
            db=Store(self.tmp.name,clock=lambda:self.at)
            try:
                barrier.wait();sc.edit(db,'publisher',dict(operation='publish',id=draft,revision=1,definition=self.card));results.append('ok')
            except Invalid:results.append('conflict')
            finally:db.close()
        ts=[threading.Thread(target=publish) for _ in range(2)]
        for t in ts:t.start()
        for t in ts:t.join()
        self.assertEqual(sorted(results),['conflict','ok'])
        self.assertEqual(self.s.db.execute("SELECT COUNT(*) FROM sc_versions WHERE status='live'").fetchone()[0],1)
        fid=self.ids[0];p=self.payload(fid);results.clear();barrier=threading.Barrier(2)
        def submit():
            db=Store(self.tmp.name,clock=lambda:self.at)
            try:barrier.wait();results.append(sc.save_labels(db,fid,'a@example.com',p,True)['id'])
            finally:db.close()
        ts=[threading.Thread(target=submit) for _ in range(2)]
        for t in ts:t.start()
        for t in ts:t.join()
        self.assertEqual(len(results),2);self.assertEqual(len(set(results)),1)
    def test_completed_labels_can_support_a_separately_approved_lesson(self):
        from intelligence import feeds
        feeds.listing(self.s)
        # This synthetic feed isolates the proposal from seeded feed availability.
        feed_id=self.s.db.execute('SELECT id FROM feed_definitions LIMIT 1').fetchone()[0]
        fid=self.ids[0];g=self.finish(fid)
        cid=self.s.db.execute('SELECT candidate_id FROM finding_versions WHERE id=?',(fid,)).fetchone()[0]
        row=self.s.db.execute('SELECT id,payload FROM observations WHERE candidate_id=?',(cid,)).fetchone()
        payload=json.loads(row['payload']);payload['feed_ids']=[feed_id]
        with self.s.db:self.s.db.execute('UPDATE observations SET payload=? WHERE id=?',(json.dumps(payload),row['id']))
        ids=[r['id'] for r in sc.submissions(self.s,g['id'])]
        lid=editorial.propose(self.s,dict(author='Editor',kind='PREFERENCE',text='Ask for concrete character choices.',feed_id=feed_id,retention_confirmed=True,evaluation_ids=ids))
        lesson=next(l for l in editorial.listing(self.s)['lessons'] if l['id']==lid)
        self.assertEqual(lesson['status'],'DRAFT');self.assertEqual(lesson['evaluation_ids'],ids)
        self.assertEqual(editorial.context(self.s,[feed_id]),[])
        editorial.decide(self.s,dict(id=lid,status='APPROVED',author='Editor'))
        self.assertEqual(editorial.context(self.s,[feed_id])[0]['id'],lid)

    def test_compact_blocks_reject_invented_citations(self):
        from intelligence.brief_format import validate
        e=dict(url='https://example.com',observed_at=self.at,passages=[dict(id='p001',text='A school story.')])
        v=dict(suitability=dict(verdict='unverified',summary='No source rating available.',passage_ids=[]),recommendation_reason='Investigate further.',story_angle={k:'Hypothesis requiring further evidence.' for k in ('mechanism','bumpp_application','alternative','unverified')})
        self.assertEqual(validate(v,e,'WATCH')['trend_evidence']['video_views']['status'],'not_collected')
        v['suitability']['verdict']='clear'
        with self.assertRaises(Invalid):validate(v,e,'WATCH')
        v['suitability']['passage_ids']=['invented']
        with self.assertRaises(Invalid):validate(v,e,'WATCH')


class ScorecardHTTPTests(unittest.TestCase):
    setUp=ScorecardTests.setUp
    tearDown=ScorecardTests.tearDown
    payload=ScorecardTests.payload
    # Run one route-level test with identities supplied by the verified-auth seam.
    def test_hosted_identity_and_blindness_at_http_boundary(self):
        fid=next(fid for fid in self.ids if sc.group(self.s,fid)['required']==2)
        with patch.dict(os.environ,{'BUMPP_PUBLIC_ORIGIN':'https://intelligence.bumpp.gg','BUMPP_IAP_AUDIENCE':'test'}),patch.object(cloud_auth,'verify',side_effect=lambda assertion,audience:assertion):
            server=make_server(self.tmp.name,0);t=threading.Thread(target=server.serve_forever,daemon=True);t.start()
            base='http://127.0.0.1:'+str(server.server_port)
            def request(path,actor,body=None):
                headers={'Host':'intelligence.bumpp.gg','X-Goog-IAP-JWT-Assertion':actor}
                if body is not None:headers.update({'Content-Type':'application/json','X-Desk-Token':token})
                req=urllib.request.Request(base+path,data=json.dumps(body).encode() if body is not None else None,headers=headers)
                return json.load(urllib.request.urlopen(req))
            try:
                # Use the server's actual clock so synthetic records are not expired.
                with patch('intelligence.server.Store',side_effect=lambda d:Store(d,clock=lambda:self.at)):
                    token=request('/api/state?dataset=live','a@example.com')['csrf']
                    request('/api/evaluations/claim','a@example.com',{'finding_id':fid,'reviewer':'forged@example.com'})
                    p=self.payload(fid);p.update(finding_id=fid,reviewer='forged@example.com');p['answers']['q05']=dict(value='no',comment='HTTP PRIVATE REVIEW',tags=['Unsupported claim'])
                    request('/api/evaluations/submit','a@example.com',p)
                    second=request('/api/evaluations/context?finding_id='+fid,'b@example.com')
                    self.assertNotIn('HTTP PRIVATE REVIEW',json.dumps(second))
                    self.assertNotIn('HTTP PRIVATE REVIEW',json.dumps(request('/api/state?dataset=live','b@example.com')))
                    self.assertNotIn('HTTP PRIVATE REVIEW',json.dumps(request('/api/evals?dataset=live&version_id='+self.vid,'b@example.com')))
                    self.assertEqual(sc.submissions(self.s,sc.group(self.s,fid)['id'])[0]['reviewer'],'a@example.com')
                    with self.assertRaises(urllib.error.HTTPError):request('/api/team/followup/context?finding_id='+fid,'b@example.com')
                    request('/api/evaluations/claim','b@example.com',{'finding_id':fid})
                    request('/api/evaluations/submit','b@example.com',dict(self.payload(fid,'b@example.com'),finding_id=fid))
                    planned=request('/api/team/followup/save','b@example.com',dict(operation='save',finding_id=fid,owner='b@example.com',due_date='2026-12-12',question='Inspect synthetic new evidence.',request_id='http-followup',actor='forged@example.com'))
                    detail=request('/api/team/followup/detail?id='+planned['id'],'a@example.com')
                    self.assertEqual(detail['item']['history'][0]['actor'],'b@example.com')
                    self.assertEqual(request('/api/team','a@example.com')['followups']['items'][0]['id'],planned['id'])
                    cid=sc.context(self.s,fid,'b@example.com')['group']['finding_id']
                    cid=self.s.db.execute('SELECT candidate_id FROM finding_versions WHERE id=?',(cid,)).fetchone()[0]
                    spending=request('/api/research/eligibility?candidate_id='+cid,'b@example.com')
                    request('/api/research/eligibility','b@example.com',dict(candidate_id=cid,revision=0,observation_id=spending['observation_id'],finding_id=fid,status='HOLD',reason='Synthetic internal spending decision.',actor='forged@example.com'))
                    spending=request('/api/research/eligibility?candidate_id='+cid,'a@example.com')
                    self.assertEqual(spending['decision']['actor'],'b@example.com')
                    self.assertEqual(spending['history'][0]['actor'],'b@example.com')
                    with self.assertRaises(urllib.error.HTTPError):request('/api/research/start','a@example.com',dict(candidate_ids=[cid]))
                    reference=request('/api/recall/edit','b@example.com',dict(operation='create',actor='forged@example.com',name='HTTP reference',feed_id='F06',start='2026-11-26',end='2026-11-27',scope='Independent synthetic fixture.',entries=[dict(title='Synthetic reference',url='https://example.com/title',reason='Synthetic relevance.')]))
                    reference_detail=request('/api/recall/detail?id='+reference['id'],'a@example.com')
                    self.assertEqual(reference_detail['created_by'],'b@example.com')
                    self.assertIsNone(reference_detail['recall'])
                    self.assertEqual(request('/api/recall','a@example.com')['checks'][0]['id'],reference['id'])
                    with patch.object(sc,'enabled',return_value=False):
                        with self.assertRaises(urllib.error.HTTPError):request('/api/team/followups','a@example.com')
                        with self.assertRaises(urllib.error.HTTPError):request('/api/recall','a@example.com')
                        with self.assertRaises(urllib.error.HTTPError):request('/api/recall/edit','a@example.com',dict(operation='delete',id=reference['id'],revision=1))

            finally:server.shutdown();server.server_close();t.join()
