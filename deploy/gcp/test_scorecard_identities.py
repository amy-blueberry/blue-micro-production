"""Two distinct signed test identities against HTTP routes in an isolated database.

Uses the real signature verifier with an ephemeral test certificate, never real
user credentials. Run in the deployment venv; no external provider calls.
"""
import json
import os
import threading
import urllib.request
import unittest
from unittest.mock import patch
from deploy.gcp.test_iap_verification import IAPSignatureTests
from intelligence.tests.test_scorecards import ScorecardTests
from intelligence import scorecards as sc
from intelligence.server import make_server
from intelligence.store import Store


class SignedReviewerTests(unittest.TestCase):
    def setUp(self):
        self.fixture = ScorecardTests()
        self.fixture.setUp()
        self.signatures = IAPSignatureTests()
        self.signatures.setUp()

    def tearDown(self):
        self.fixture.tearDown()

    def test_two_signed_reviewers_and_feature_rollback(self):
        f = self.fixture
        fid = next(fid for fid in f.ids if sc.group(f.s, fid)['required'] == 2)
        env = {'BUMPP_PUBLIC_ORIGIN':'https://intelligence.bumpp.gg',
               'BUMPP_IAP_AUDIENCE':self.signatures.audience,'BUMPP_SCORECARDS_ENABLED':'1'}
        with patch.dict(os.environ, env), patch('google.oauth2.id_token._fetch_certs', return_value=self.signatures.certs):
            server = make_server(f.tmp.name, 0)
            thread = threading.Thread(target=server.serve_forever, daemon=True); thread.start()
            base = 'http://127.0.0.1:'+str(server.server_port)
            def request(path, identity, body=None):
                assertion = self.signatures.token(email=identity, sub=identity)
                headers = {'Host':'intelligence.bumpp.gg','X-Goog-IAP-JWT-Assertion':assertion}
                if body is not None:
                    headers.update({'Content-Type':'application/json','X-Desk-Token':csrf})
                req = urllib.request.Request(base+path, headers=headers,
                    data=json.dumps(body).encode() if body is not None else None)
                return json.load(urllib.request.urlopen(req))
            try:
                with patch('intelligence.server.Store', side_effect=lambda d:Store(d, clock=lambda:f.at)):
                    a,b = 'reviewer-a@example.com','reviewer-b@example.com'
                    csrf = request('/api/state?dataset=live', a)['csrf']
                    for identity in (a,b):
                        ctx = request('/api/evaluations/claim', identity, {'finding_id':fid,'reviewer':'forged@example.com'})
                        self.assertEqual(ctx['identity'], identity)
                        if identity == b:
                            self.assertNotIn('private reviewer A comment', json.dumps(ctx))
                            self.assertEqual(request('/api/evals?version_id='+f.vid, b)['counts']['submissions'], 0)
                        payload = f.payload(fid, identity)
                        payload.update(finding_id=fid, reviewer='forged@example.com')
                        if identity == a:
                            payload['answers']['q05']['comment'] = 'private reviewer A comment'
                        request('/api/evaluations/submit', identity, payload)
                    completed = request('/api/evaluations/context?finding_id='+fid,b)
                    self.assertTrue(completed['complete'])
                    self.assertEqual({r['reviewer'] for r in completed['reviews']}, {a,b})
                    self.assertEqual(request('/api/evals?version_id='+f.vid,b)['counts']['submissions'], 2)
                    with patch.dict(os.environ, {'BUMPP_SCORECARDS_ENABLED':'0'}):
                        self.assertFalse(request('/api/state?dataset=live', b)['evaluations']['enabled'])
                    self.assertEqual(len(sc.submissions(f.s, sc.group(f.s,fid)['id'])), 2)
            finally:
                server.shutdown(); server.server_close(); thread.join()


    def test_signed_comparison_review_identity_and_blindness(self):
        from intelligence.tests.test_experiments import ExperimentTests
        from intelligence import experiments as ex
        fixture=ExperimentTests();fixture.setUp()
        try:
            eid=fixture.create(1);fixture.generate(eid)
            env={'BUMPP_PUBLIC_ORIGIN':'https://intelligence.bumpp.gg','BUMPP_IAP_AUDIENCE':self.signatures.audience}
            with patch.dict(os.environ,env), patch('google.oauth2.id_token._fetch_certs',return_value=self.signatures.certs):
                server=make_server(fixture.tmp.name,0);thread=threading.Thread(target=server.serve_forever,daemon=True);thread.start()
                base='http://127.0.0.1:'+str(server.server_port)
                def request(path,identity,body=None):
                    headers={'Host':'intelligence.bumpp.gg','X-Goog-IAP-JWT-Assertion':self.signatures.token(email=identity,sub=identity)}
                    if body is not None:headers.update({'Content-Type':'application/json','X-Desk-Token':csrf})
                    req=urllib.request.Request(base+path,headers=headers,data=json.dumps(body).encode() if body is not None else None)
                    return json.load(urllib.request.urlopen(req))
                try:
                    with patch('intelligence.server.Store',side_effect=lambda d:Store(d,clock=lambda:fixture.at)):
                        a,b='reviewer-a@example.com','reviewer-b@example.com'
                        csrf=request('/api/state?dataset=live',a)['csrf']
                        before=request('/api/experiments/detail?id='+eid,a);outputs=before['cases'][0]['outputs']
                        self.assertNotIn('arm',outputs[0])
                        payload=fixture.payload(outputs[0]['id']);payload['answers']['q05']['comment']='Private blinded comment';payload['reviewer']=b
                        request('/api/experiments/review',a,payload)
                        peer=request('/api/experiments/detail?id='+eid,b)
                        self.assertNotIn('Private blinded comment',json.dumps(peer));self.assertEqual(peer['cases'][0]['outputs'][0]['reviewer'],a)
                        payload=fixture.payload(outputs[1]['id']);payload['reviewer']=a
                        request('/api/experiments/review',b,payload)
                        revealed=request('/api/experiments/detail?id='+eid,b)
                        self.assertIn('Private blinded comment',json.dumps(revealed));self.assertFalse(revealed['results']['criteria_pass'])
                        self.assertEqual({o['reviewer'] for o in revealed['cases'][0]['outputs']},{a,b})
                        self.assertEqual(request('/api/team',a)['identity'],a)
                finally:server.shutdown();server.server_close();thread.join()
        finally:fixture.tearDown()


if __name__ == '__main__':
    unittest.main()
