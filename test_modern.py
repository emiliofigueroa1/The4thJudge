from collector import METRICS
import unittest
from pathlib import Path
import subprocess
import tempfile

import modern
import ingestion
import ranking_monitor as rm


class ModernTests(unittest.TestCase):
    def test_votes_never_guess_from_fight_winner(self):
        votes=[dict(judge=i,first=a,second=b) for i,(a,b) in enumerate([(9,10),(10,9),(9,9)])]
        self.assertIsNone(modern.majority(votes))
        votes[2]['first']=10
        self.assertEqual(modern.majority(votes),1)
        self.assertIsNone(modern.majority(votes[:2]))
        self.assertIsNone(modern.majority([votes[0],votes[2],votes[2]]))

    def test_ratios_and_pace(self):
        counts=dict(knockdowns=1,submission_attempts=1,reversals=0,takedowns_landed=2,takedowns_attempted=5)
        opp=dict(zip(modern.ATTACK,[15,30,1,2]))
        stats=modern.extra(counts,opp)
        self.assertEqual(stats['opponentAttackFailureRate'],0.5)
        self.assertEqual(stats['takedownAccuracy'],0.4)
        self.assertIsNone(modern.defense(dict.fromkeys(modern.ATTACK,0)))
        self.assertIsNone(modern.extra(dict(counts,takedowns_attempted=0,takedowns_landed=0),opp)['takedownAccuracy'])
        self.assertEqual(modern.pace('knockdowns',1,300),3)
        self.assertEqual(modern.pace('opponentAttackFailureRate',0.5,300),0.5)

    def test_java_models_and_cutoff(self):
        base=rm.compile_scorer()
        lines=subprocess.check_output(rm.JAVA+['--expanded'],text=True).splitlines()
        for line,n in zip(lines,[34,27]):
            fields=line.split('\t')
            self.assertEqual(len(fields),n)
            self.assertEqual(fields[-6:],modern.EXTRA)
            if n==34:self.assertEqual(fields[:28],base)
            if n==27:self.assertFalse(any(k.startswith('prior') or k.endswith('Cm') or k=='ageAtFightYears' for k in fields))
            scale=[dict(points=100/n,low=0,high=1,preferred='Higher') for _ in fields]
            results=list(rm.java_scores([rm.model_line('x',scale),rm.sample_line('x',[1]*n,True)]))
            self.assertAlmostEqual(results[0][0],100)
        pair=[dict(dict.fromkeys(METRICS,0),
                 fighter_id=None,dob=None,height=None,reach=None,date='2024-01-01',method=modern.DECISIONS[0],fight_id='a') for _ in range(2)]
        model=modern.Model('hughes',fields,'2024-01-01')
        model.observe(pair,300,1,{},1)
        self.assertEqual(model.cal.decisions,0)
        self.assertEqual(len(model.samples),1)

    def test_gsp_preserves_relative_weights_and_thresholds(self):
        original=[dict(variable=k,points=p,position=i,high=h,low=0,preferred='Higher')
                  for i,(k,p,h) in enumerate([('knockdowns',20,1.875),('heightCm',10,190),
                                             ('significantStrikesLanded',70,200)])]
        weights=modern.transfer_weights(original,['significantStrikesLanded','knockdowns'])
        self.assertEqual([r['position'] for r in weights],[0,1])
        self.assertEqual([r['high'] for r in weights],[200,1.875])
        self.assertAlmostEqual(sum(r['points'] for r in weights),100)
        self.assertAlmostEqual(weights[0]['points']/weights[1]['points'],3.5)
        self.assertEqual(original[0]['points'],20)
        self.assertEqual(modern.pace('significantStrikesLanded',30,300),90)

    def test_gsp_needs_no_judge_round_labels(self):
        whole=modern.Model('couture',['knockdowns','heightCm'],'2024-01-01')
        whole.cal.observe([[1,185],[0,180]],[[1,185],[0,180]],[900,900],1,True)
        rounds=modern.Model('hughes',['knockdowns'],'2024-01-01')
        gsp=modern.GSP(whole,rounds)
        self.assertEqual(rounds.cal.decisions,0)
        self.assertAlmostEqual(gsp.scales()[0]['points'],100)
        self.assertEqual(gsp.scales()[0]['high'],whole.scales()[0]['high'])
        self.assertEqual(gsp.cutoff,whole.cutoff)
        self.assertIs(gsp.samples,rounds.samples)

    def test_third_bucket_separate_pointer(self):
        with tempfile.TemporaryDirectory() as tmp:
            files={(ingestion.ROUND,'v1/example'):b'example'}
            manifest=ingestion.encode({'datasets':{ingestion.ROUND:{}}})
            root=Path(tmp)
            local=ingestion.Local(root,ingestion.ROUND)
            self.assertEqual(ingestion.publish(local,files,manifest),3)
            self.assertEqual(ingestion.publish(local,files,manifest),0)
            self.assertIsNone(ingestion.Local(root).latest())
            self.assertEqual(local.latest(),manifest)
            with self.assertRaises(ValueError):
                ingestion.S3(None,'full','dec',evidence='full')
            target=ingestion.S3(None,'full','dec',evidence='rounds')
            self.assertEqual(target.names[target.primary],'rounds')
