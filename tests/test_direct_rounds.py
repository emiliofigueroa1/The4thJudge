"""Offline UFC Record Book regression tests."""
import importlib.util
import sqlite3
import unittest

from pipeline.sources import direct_rounds as agent


class RecordBook(unittest.TestCase):
    def setUp(self):
        self.db = sqlite3.connect(':memory:')
        self.addCleanup(self.db.close)
        self.db.executescript("""
            CREATE TABLE events(event_id,date,name);
            INSERT INTO events VALUES ('a','2026-10-24','UFC 333');
            CREATE TABLE fights(event_id,fight_id,end_round);
            INSERT INTO fights VALUES ('a','f',2);
            CREATE TABLE participants(fight_id,side,fighter);
            INSERT INTO participants VALUES ('f',1,'A'),('f',2,'B');
            CREATE TABLE rounds(fight_id,side,round_no,takedowns_attempted);
            INSERT INTO rounds VALUES ('f',1,1,0), ('f',1,2,1), ('f',2,1,15), ('f',2,2,4);
        """)
        self.identity = ('2026-10-24','ufc333','b','a')

    def compare(self, page, rnd, count):
        row = (*self.identity, rnd, 'takedowns_attempted', count)
        return list(agent.compare(self.db, agent.index(self.db), page, [row,row]))

    def test_side_round_and_combined(self):
        first = self.compare('round',1,15)[0]
        self.assertEqual(first['compared'],1)
        self.assertEqual(first['observations'][0]['side'],2)
        self.assertEqual(self.compare('round-comb',2,5)[0]['status'],'matched')
        self.assertEqual(self.compare('fight-comb',None,20)[0]['status'],'matched')
        conflict = self.compare('fight',None,18)[0]
        self.assertEqual(conflict['status'],'conflict')
        self.assertEqual(conflict['disagreements'][0]['local'],19)
        self.db.execute('UPDATE rounds SET takedowns_attempted=NULL WHERE round_no=1')
        self.assertEqual(self.compare('fight',None,4)[0]['status'],'unavailable')

    def test_distinct_bouts_only(self):
        self.assertFalse(self.compare('round',3,8))
        self.db.execute("INSERT INTO fights VALUES ('a','g',2)")
        self.db.execute("INSERT INTO participants VALUES ('g',1,'A'),('g',2,'B')")
        self.assertFalse(self.compare('round',1,15))

    @unittest.skipUnless(importlib.util.find_spec('bs4'), 'Requires the feed interpreter')
    def test_record_formats(self):
        body = '<article class="results-group"><h3>Takedowns Attempted</h3>'
        for a,b in [('15','Round 1'),('R2','4')]:
            body += f"""<div class="results-table--tr"><span>1</span>
                <span><a>B</a> vs <a>A</a></span><span>{a}</span><span>{b}</span>
                <span>10-24-2026 | UFC 333</span></div>"""
        parsed = list(agent.records(body+'</article>','round'))
        self.assertEqual([(x[4],x[6]) for x in parsed],[(1,15),(2,4)])
        self.assertEqual(list(agent.records('Checking your browser','round')),[])


if __name__=='__main__':
    unittest.main()
