"""Offline regression tests for the two fight databases."""
import sqlite3
import tempfile
import unittest
from contextlib import closing
from pathlib import Path
from unittest.mock import patch

import collector as c
import dashboard
import predictor


class SplitTests(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        root = Path(tmp.name)
        self.full = root/'all_fights.sqlite'
        self.db = c.connect(root/'ufc.sqlite')
        self.addCleanup(self.db.close)
        self.enter_patch(patch.object(predictor,'ALL_DB',self.full))
        self.enter_patch(patch.object(predictor,'score_matchup'))
        self.enter_patch(patch.object(predictor,'STORE',root/'scores.sqlite'))
        with closing(sqlite3.connect(predictor.STORE)) as store, store:
            store.execute('CREATE TABLE current_weights(position, points, win_percent)')
            store.execute('CREATE TABLE leaderboard(fighter_id)')
            store.executemany("INSERT INTO current_weights VALUES (?,1,70)",[(str(i),) for i in range(28)])
        c.schema(self.db)
        with closing(c.connect(self.full)) as h, h:
            c.schema(h,decisions_only=False)
            for key in ('a','b','c'):
                h.execute('INSERT INTO profiles(fighter_id,name) VALUES(?,?)',(key,key))
            for n,method,opponent,clock,k in [(1,c.DECISIONS[0],'b','5:00',4),(2,'KO/TKO','c','1:00',8)]:
                h.execute("INSERT INTO events(event_id,name,date) VALUES(?,?,?)",(n,str(n),f'2025-01-0{n}'))
                h.execute("""INSERT INTO fights(fight_id,event_id,method,end_time,time_format,end_round,division)
                    VALUES(?,?,?,?,'3 Rnd (5-5-5)',1,'Lightweight Bout')""",(n,n,method,clock))
                for side,fighter in enumerate(('a',opponent),1):
                    result=('W','L')[side-1] if n==1 else ('L','W')[side-1]
                    h.execute("INSERT INTO participants VALUES(?,?,?,?,?)",(n,side,fighter,result,fighter))
                    h.execute("""INSERT INTO rounds(fight_id,side,round_no,control_seconds,takedowns_attempted)
                        VALUES(?,?,1,?,?)""",(n,side,k,k))
        self.assertEqual(c.project_decisions(self.db,self.full),1)

    def enter_patch(self,patcher):
        patcher.start()
        self.addCleanup(patcher.stop)

    def test_outcomes_and_history(self):
        self.assertEqual(c.project_decisions(self.db,self.full),0)
        self.assertEqual(len(dashboard.query(self.db,'/list')),1)
        with self.assertRaises(ValueError):
            dashboard.query(self.db,'/scale?id=2')
        with self.assertRaises(sqlite3.IntegrityError):
            self.db.execute("INSERT INTO fights(fight_id,method) VALUES('3','Submission')")
        self.db.rollback()
        m=predictor.matchup(self.db,'Lightweight','a','c',0)
        a,b=m['fighters']
        self.assertEqual(m['meetings'],[])
        self.assertEqual(a['seconds'],360)
        self.assertEqual(a['record'],[1,0,0])
        self.assertEqual(a['values']['takedownsAttempted'],30)
        self.assertEqual(a['values']['controlTimeSeconds'],30)
        self.assertIsNone(b['values']['priorDecisionWinRate()'])
        self.assertEqual(b['values']['controlTimeSeconds'],120)
        with self.db:
            self.db.execute("UPDATE rounds SET control_seconds=8 WHERE fight_id='1' AND side=1")
        self.assertEqual(predictor.matchup(self.db,'Lightweight','a','b',0)['fighters'][0]['values']['controlTimeSeconds'],40)

    def test_career_includes_other_divisions_and_keeps_roster_eligibility(self):
        with closing(c.connect(self.full)) as h, h:
            h.execute("UPDATE fights SET division='Featherweight Bout' WHERE fight_id='2'")
        groups = {g['name']:g['fighters'] for g in predictor.roster(self.db)}
        for group,opponent in [('Lightweight','b'),('Featherweight','c')]:
            profile = next(f for f in groups[group] if f['id']=='a')
            self.assertEqual(profile['count'],2)
            self.assertEqual(profile['last'],'2025-01-02')
            m = predictor.matchup(self.db,group,'a',opponent,0)
            fighter = m['fighters'][0]
            self.assertEqual((fighter['used'],fighter['measured'],fighter['seconds']),(2,2,360))
            self.assertEqual(fighter['values']['takedownsAttempted'],30)
            self.assertEqual(fighter['record'],[1,0,0])
        with self.assertRaises(ValueError):
            predictor.matchup(self.db,'Lightweight','a','c',0)

    def test_partial_round_time(self):
        self.assertEqual(predictor.seconds(dict(end_time='1:07',end_round=3,time_format='3 Rnd (5-5-5)')),667)

if __name__=='__main__':
    unittest.main()
