"""Offline checks for scorecard orientation, completeness and publication."""
import sqlite3
import tempfile
import unittest
from contextlib import closing
from pathlib import Path
from unittest.mock import patch

import scorecard_agent as agent


class Scorecards(unittest.TestCase):
    def setUp(self):
        self.bout = ('2025-01-01',3,'alice','bob','W','Judge X 27 - 30.Y 27 - 30.Z 27 - 30.')
        self.cards = [(self.bout[0],fighter,judge,n,points,'mmadecisions')
                      for judge in ('X','Y','Z') for n in range(1,4)
                      for fighter,points in [('bob',9),('alice',10)]]

    def test_orientation_and_vote(self):
        self.assertEqual(agent.validate(self.bout,self.cards)[0],('X',1,10,9,'mmadecisions'))
        wrong = (*self.bout[:4],'L',self.bout[-1])
        with self.assertRaisesRegex(ValueError,'vote'):
            agent.validate(wrong,self.cards)

    def test_invalid_panels(self):
        for rows in [self.cards[:-1],self.cards*2,self.cards[6:],
                     [('2025-01-02',*self.cards[0][1:])]+self.cards[1:],
                     [(self.bout[0],'outsider',*self.cards[0][2:])]+self.cards[1:]]:
            with self.assertRaises(ValueError):
                agent.validate(self.bout,rows)
        with self.assertRaisesRegex(ValueError,'totals'):
            agent.validate((*self.bout[:-1],'X 28-29.Y 28-29.Z 28-29.'),self.cards)

    def test_refresh_and_failure_preserve_complete_snapshot(self):
        with tempfile.TemporaryDirectory() as tmp:
            decisions = Path(tmp)/'source.sqlite'
            store = Path(tmp)/'cards.sqlite'
            with closing(sqlite3.connect(decisions)) as db, db:
                db.executescript("""
                    CREATE TABLE events(event_id,date);
                    INSERT INTO events VALUES(1,'2025-01-01');
                    CREATE TABLE fights(fight_id,event_id,end_round,details);
                    INSERT INTO fights VALUES('id',1,3,'X 27-30.Y 27-30.Z 27-30.');
                    CREATE TABLE participants(fight_id,side,fighter_id,result);
                    INSERT INTO participants VALUES('id',1,'alice','W'),('id',2,'bob','L');
                """)
            with patch.object(agent,'read_release',return_value=('v1',[('id',*row) for row in self.cards])):
                agent.sync(decisions=decisions,store=store)
                agent.sync(decisions=decisions,store=store)
            with patch.object(agent,'read_release',return_value=('v2',[])), self.assertRaises(ValueError):
                agent.sync(decisions=decisions,store=store)
            with closing(sqlite3.connect(store)) as db:
                self.assertEqual(db.execute('SELECT count(*) FROM judge_rounds').fetchone()[0],9)
                self.assertEqual(db.execute('SELECT build FROM release').fetchone()[0],'v1')
