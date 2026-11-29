import copy
import json
import tempfile
import unittest
from intelligence import recall, feeds
from intelligence.store import Store
from intelligence.core import Invalid

class RecallTests(unittest.TestCase):
    def setUp(self):
        self.tmp=tempfile.TemporaryDirectory();self.at='2026-11-29T12:00:00Z'
        self.s=Store(self.tmp.name,clock=lambda:self.at);feeds.initialize(self.s);recall.initialize(self.s)
        self.body=dict(name='Synthetic independent shortlist',feed_id='F06',start='2026-11-27',end='2026-11-28',scope='Synthetic independently curated relevant titles for this period.',entries=[dict(title='Reference '+str(i),url='https://example.com/title/'+str(i),reason='Synthetic independently established relevance.') for i in range(3)])
        self.cid=self.ingest('one','https://example.com/title/0?utm_source=test')
        self.ingest('two','https://example.com/alternate/1')
    def tearDown(self):self.s.close();self.tmp.cleanup()
    def ingest(self,sid,url,**extra):
        item=dict(source_id=sid,origin='catalog_title',title='Synthetic '+sid,feed_ids=['F06'],url=url,observed_at='2026-11-28T12:00:00Z',published_at=None);item.update(extra)
        return self.s.ingest('live',item)
    def create(self,**extra):return recall.edit(self.s,'curator@example.com',dict(self.body,operation='create',**extra))['id']
    def action(self,rid,operation,**extra):
        return recall.edit(self.s,'reviewer@example.com',dict(id=rid,revision=recall.get(self.s,rid)['revision'],operation=operation,**extra))
    def frozen(self):
        rid=self.create();self.action(rid,'freeze');return rid
    def complete(self,rid):
        r=recall.detail(self.s,rid)
        self.action(rid,'label',entry_id=r['entries'][1]['id'],status='FOUND',pool_id=next(p['id'] for p in r['pool'] if '/alternate/' in p['url']),reason='Inspected title page: alternate URL for the same work.')
        self.action(rid,'label',entry_id=r['entries'][2]['id'],status='MISSED',reason='Checked alternate names and title URLs in the frozen results.')
        self.action(rid,'finalize',coverage_confirmed=True,coverage_note='Synthetic completed collection, limited to these two URLs.')
    def test_hand_counted_recall_fixed_denominator_and_no_paid_work(self):
        rid=self.frozen();r=recall.detail(self.s,rid)
        self.assertEqual(r['counts'],dict(FOUND=1,MISSED=0,UNCHECKED=2));self.assertIsNone(r['recall']);self.assertEqual(r['denominator'],3)
        with self.assertRaises(Invalid):self.action(rid,'finalize',coverage_confirmed=True,coverage_note='Premature.')
        self.complete(rid);r=recall.detail(self.s,rid)
        self.assertEqual(r['recall'],2/3);self.assertEqual(r['counts'],dict(FOUND=2,MISSED=1,UNCHECKED=0));self.assertEqual(r['finalized_by'],'reviewer@example.com')
        self.assertEqual(self.s.db.execute('SELECT count(*) FROM budgets').fetchone()[0],0)
        self.assertEqual(self.s.db.execute('SELECT count(*) FROM runs').fetchone()[0],0)
    def test_scope_origins_dates_duplicates_and_frozen_pool(self):
        self.ingest('duplicate','https://example.com/title/0?utm_medium=mail')
        self.ingest('outside','https://example.com/title/2',observed_at='2026-11-26T12:00:00Z')
        self.ingest('wrongfeed','https://example.com/title/2',feed_ids=['F02'])
        self.ingest('homepage','https://example.com/title/2',origin='firecrawl')
        self.s.ingest('demo',dict(source_id='demo',origin='synthetic',url='https://example.com/title/2',title='Synthetic',feed_ids=['F06'],observed_at='2026-11-28T12:00:00Z'))
        rid=self.frozen();r=recall.detail(self.s,rid);self.assertEqual(len(r['pool']),2)
        self.ingest('late-ingest','https://example.com/title/2')
        self.assertEqual(len(recall.detail(self.s,rid)['pool']),2)
        self.assertEqual(recall.detail(self.s,rid)['counts']['UNCHECKED'],2)
    def test_empty_collection_is_unmeasured_and_atomic(self):
        rid=self.create(feed_id='F01')
        with self.assertRaisesRegex(Invalid,'No retained'):self.action(rid,'freeze')
        r=recall.detail(self.s,rid);self.assertEqual(r['status'],'DRAFT');self.assertIsNone(r['recall']);self.assertEqual(r['pool'],[])
    def test_url_identity_and_input_validation(self):
        self.assertEqual(recall.url_key('https://example.com/title?a=1&utm_source=x#fragment'),recall.url_key('http://example.com/title?a=1'))
        self.assertNotEqual(recall.url_key('https://example.com/list?title_no=1'),recall.url_key('https://example.com/list?title_no=2'))
        self.assertNotEqual(recall.url_key('https://example.com/Title'),recall.url_key('https://example.com/title'))
        for url in ('javascript:alert(1)','https://localhost/','https://127.0.0.1/a','https://user:password@example.com','https://example.com:8000/a'):
            with self.assertRaises(Invalid):recall.url_key(url)
        entries=copy.deepcopy(self.body['entries']);entries[1]['url']=entries[0]['url']+'?utm_source=x'
        with self.assertRaisesRegex(Invalid,'duplicate'):self.create(entries=entries)
        with self.assertRaises(Invalid):self.create(feed_id='UNKNOWN')
        with self.assertRaises(Invalid):self.create(start='2026-11-29',end='2026-11-28')
        with self.assertRaises(Invalid):self.create(entries=[])
    def test_closed_retained_window_and_timezone_boundary(self):
        for start,end in [('2026-11-28','2026-11-29'),('2026-10-31','2026-11-28')]:
            rid=self.create(start=start,end=end)
            with self.assertRaisesRegex(Invalid,'completed UTC'):self.action(rid,'freeze')
        # UTC is Nov 29, outside the completed Nov 28 window.
        self.ingest('timezone','https://example.com/title/2',observed_at='2026-11-28T23:30:00-02:00')
        self.assertEqual(len(recall.detail(self.s,self.frozen())['pool']),2)
    def test_manual_matches_one_to_one_scoped_and_explained(self):
        rid=self.frozen();r=recall.detail(self.s,rid);eid=r['entries'][1]['id'];used=r['entries'][0]['assessment']['pool_id']
        other=self.frozen();foreign=recall.detail(self.s,other)['pool'][0]['id']
        for pid in (used,foreign,None):
            with self.assertRaises(Invalid):self.action(rid,'label',entry_id=eid,status='FOUND',pool_id=pid,reason='Attempt')
        with self.assertRaises(Invalid):self.action(rid,'label',entry_id=eid,status='MISSED',reason='')
        with self.assertRaises(Invalid):self.action(rid,'label',entry_id='unknown',status='MISSED',reason='Attempt')
        self.assertEqual(recall.detail(self.s,rid)['counts']['UNCHECKED'],2)
    def test_final_immutable_clone_stale_and_delete_preserves_discovery(self):
        rid=self.frozen();self.complete(rid);r=recall.detail(self.s,rid)
        with self.assertRaises(Invalid):self.action(rid,'save',**self.body)
        with self.assertRaises(Invalid):self.action(rid,'label',entry_id=r['entries'][0]['id'],status='UNCHECKED')
        clone=self.action(rid,'clone')['id'];c=recall.detail(self.s,clone)
        self.assertEqual(c['parent_id'],rid);self.assertEqual(c['status'],'DRAFT');self.assertIsNone(c['recall']);self.assertEqual(c['pool'],[])
        self.action(clone,'save',**dict(self.body,name='New name'))
        with self.assertRaisesRegex(Invalid,'changed'):recall.edit(self.s,'other',dict(id=clone,revision=1,operation='freeze'))
        self.assertEqual(recall.detail(self.s,rid)['definition']['name'],self.body['name'])
        self.action(rid,'delete');self.assertEqual(len(self.s.db.execute('SELECT * FROM observations').fetchall()),2)
        self.assertEqual(self.s.db.execute('SELECT count(*) FROM recall_pool WHERE check_id=?',(rid,)).fetchone()[0],0)
        self.assertEqual(recall.detail(self.s,clone)['status'],'DRAFT')
    def test_deleted_evidence_invalidates_whole_result_and_erases_annotations(self):
        rid=self.frozen();self.complete(rid)
        with self.s.db:self.s.db.execute('DELETE FROM candidates WHERE id=?',(self.cid,))
        self.s.purge();r=recall.detail(self.s,rid)
        self.assertEqual(r['status'],'EXPIRED');self.assertIsNone(r['recall']);self.assertEqual(r['coverage_note'],'');self.assertEqual(r['pool'],[])
        self.assertEqual(r['denominator'],3);self.assertEqual(r['definition'],recall.detail(self.s,rid)['definition'])
        self.assertEqual(self.s.db.execute('SELECT count(*) FROM recall_labels').fetchone()[0],0)
    def test_retention_and_repeat_initialization(self):
        rid=self.frozen();self.complete(rid)
        before=[tuple(r) for r in self.s.db.execute('SELECT * FROM recall_checks')]
        recall.initialize(self.s);recall.initialize(self.s)
        self.assertEqual(before,[tuple(r) for r in self.s.db.execute('SELECT * FROM recall_checks')])
        self.at='2026-12-28T12:00:01Z';self.s.purge()
        self.assertEqual(recall.detail(self.s,rid)['status'],'EXPIRED');self.assertIsNone(recall.detail(self.s,rid)['recall'])
        self.assertEqual(self.s.db.execute('PRAGMA foreign_key_check').fetchall(),[])
    def test_confirmed_zero_is_measured_only_after_all_misses_reviewed(self):
        rid=self.frozen()
        for entry in recall.detail(self.s,rid)['entries']:
            self.action(rid,'label',entry_id=entry['id'],status='MISSED',reason='Synthetic human correction: these are different works.')
        self.assertIsNone(recall.detail(self.s,rid)['recall'])
        self.action(rid,'finalize',coverage_confirmed=True,coverage_note='Synthetic collection checked; none of the expected works found.')
        self.assertEqual(recall.detail(self.s,rid)['recall'],0)
        self.assertEqual(recall.detail(self.s,rid)['denominator'],3)

    def test_finalization_requires_coverage_confirmation(self):
        rid=self.frozen();r=recall.detail(self.s,rid)
        for entry in r['entries'][1:]:self.action(rid,'label',entry_id=entry['id'],status='MISSED',reason='Synthetic alias check.')
        with self.assertRaises(Invalid):self.action(rid,'finalize',coverage_confirmed=False,coverage_note='Checked.')
        with self.assertRaises(Invalid):self.action(rid,'finalize',coverage_confirmed=True,coverage_note='')
        self.assertIsNone(recall.detail(self.s,rid)['recall'])

if __name__=='__main__':unittest.main()
