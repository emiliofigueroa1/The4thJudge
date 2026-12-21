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
