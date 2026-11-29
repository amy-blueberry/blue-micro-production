"""Hand-counted calibration fixtures; no provider or production data."""
import copy
import unittest
from intelligence.scorecards import reviewer_consistency


class ReviewerConsistencyTests(unittest.TestCase):
    questions=[dict(key='claims',text='Supported claims?'),dict(key='fit',text='Creative fit?')]

    def pair(self,i,a='yes',b='no',reviewers=('a@example.test','b@example.test')):
        return [dict(id=f'{i}-{j}',group_id=f'g{i}',required=2,independent=1,reviewer=reviewers[j],
            finding_id=f'f{i}',candidate_id=f'c{i}',title=f'Synthetic {i}',brief_version=1,decision='PURSUE',
            answers={q['key']:dict(value=v,comment='',tags=[]) for q in self.questions}) for j,v in enumerate((a,b))]

    def test_hand_counted_kappa_and_orientation(self):
        # yy=8, yn=2, ny=4, nn=6; observed=.7, expected=.5, kappa=.4.
        rows=[]
        for i,(a,b) in enumerate([('yes','yes')]*8+[('yes','no')]*2+[('no','yes')]*4+[('no','no')]*6):
            rows+=self.pair(i,a,b)[::-1] if i%2 else self.pair(i,a,b)
        agreement,c=reviewer_consistency(rows,self.questions)
        self.assertEqual(agreement,dict(equal=28,denominator=40,pairs=20,both_na=0))
        self.assertEqual(len(c['differences']),6)
        for cohort in c['cohorts']:
            self.assertEqual(cohort['reviewers'],['a@example.test','b@example.test'])
            self.assertEqual(cohort['counts'],dict(yes_yes=8,yes_no=2,no_yes=4,no_no=6))
            self.assertEqual(cohort['status'],'available');self.assertAlmostEqual(cohort['kappa'],.4)

    def test_never_pools_questions_or_rater_pairs_to_reach_minimum(self):
        rows=sum([self.pair(i,'yes' if i%2 else 'no','no' if i%2 else 'yes') for i in range(19)],[])
        rows+=sum([self.pair(i,'yes','no',('a@example.test','c@example.test')) for i in range(19,38)],[])
        _,c=reviewer_consistency(rows,self.questions)
        self.assertEqual(len(c['cohorts']),4)
        self.assertTrue(all(r['denominator']==19 and r['kappa'] is None for r in c['cohorts']))

    def test_constant_answers_never_report_perfect_reliability(self):
        for other in ('yes','no'):
            _,c=reviewer_consistency(sum([self.pair(i,'yes',other) for i in range(20)],[]),self.questions)
            self.assertTrue(all(r['status']=='constant_answers' and r['kappa'] is None for r in c['cohorts']))

    def test_na_and_skips_are_excluded_but_coverage_differences_visible(self):
        rows=self.pair(1,'na','na')+self.pair(2,'skipped','no')+self.pair(3,'na','yes')
        agreement,c=reviewer_consistency(rows,self.questions)
        self.assertEqual(agreement,dict(equal=0,denominator=0,pairs=3,both_na=2))
        self.assertEqual(len(c['differences']),2)
        self.assertTrue(all(q['excluded']==3 and q['both_na']==1 for q in c['questions']))

    def test_filtered_half_non_independent_invalid_and_single_excluded(self):
        rows=self.pair(1)[:1]
        nonindependent=self.pair(2);nonindependent[1]['independent']=0;rows+=nonindependent
        rows+=self.pair(3,reviewers=('same','same'))
        single=self.pair(4)[:1];single[0]['required']=1;rows+=single
        agreement,c=reviewer_consistency(rows,self.questions)
        self.assertEqual(agreement['pairs'],0);self.assertFalse(c['differences']);self.assertFalse(c['cohorts'])
        self.assertEqual(c['excluded'],dict(incomplete=1,non_independent=1,invalid_pair=1))

    def test_recommendation_difference_is_separate(self):
        rows=self.pair(1,'yes','yes');rows[1]['decision']='PROMISING';original=copy.deepcopy(rows)
        agreement,c=reviewer_consistency(rows,self.questions)
        self.assertEqual(agreement['equal'],2);self.assertEqual(c['differences'][0]['questions'],[])
        self.assertTrue(c['differences'][0]['decision_difference']);self.assertEqual(rows,original)

    def test_empty_has_no_fake_metrics(self):
        agreement,c=reviewer_consistency([],self.questions)
        self.assertEqual(agreement['denominator'],0);self.assertFalse(c['cohorts']);self.assertFalse(c['differences'])
