"""Offline round audit tests with a synthetic split decision."""
from contextlib import closing
from pathlib import Path
import sqlite3
import tempfile
import unittest
from unittest.mock import patch

import collector as c
import round_agent as a


class RoundAuditTests(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.history = Path(tmp.name)/'all.sqlite'
        self.store = Path(tmp.name)/'audit.sqlite'
        self.db = c.connect(self.history)
        self.addCleanup(self.db.close)
        c.schema(self.db,decisions_only=False)
        self.db.row_factory = None
        result = ['Show','Blue vs. Red','W/L','Flyweight','Decision - Split','1','5:00',
                  '1 Rnd (5)','ref','details','https://ufcstats.com/fight-details/abcdef0123456789']
        rows = [['Show','Blue vs. Red','Round 1',name,'0','1 of 2','50%','3 of 4','1 of 1','100%',
                 '1','0','0:41','1 of 2','0 of 0','0 of 0','1 of 2','0 of 0','0 of 0']
                for name in ['Blue','Red']]
        self.results = a.RESULTS+'\n'+','.join(result)
        self.stats = a.STATS+'\n'+'\n'.join(','.join(row) for row in reversed(rows))
        with self.db:
            self.db.execute("INSERT INTO events(event_id,date) VALUES('event','2010-01-01')")
            c.save(self.db,'event',result,rows,'test')

    def check(self, stats):
        return list(a.audit(self.db,self.results,stats,'fixture'))

    def test_orientation_and_conflicts(self):
        rows = self.check(self.stats)
        self.assertEqual([r[3:5] for r in rows],[('Blue','matched'),('Red','matched')])
        self.assertEqual(self.check(self.stats.replace('0:41','0:31'))[0][6],'control_seconds')
        self.assertEqual(self.check(self.stats.rsplit('\n',1)[0])[0][4],
                         'missing_remote')
        self.assertEqual(self.check(self.stats.replace('Round 1,Red','Round 1,Unknown'))[0][4],
                         'invalid')
        self.assertEqual(self.check(self.stats.replace('1 of 2','3 of 2'))[0][4],'invalid')

    def test_deduplication(self):
        repeated = self.stats+'\n'+self.stats.splitlines()[-1]
        self.assertEqual(self.check(repeated)[0][4],'matched')
        self.assertEqual(self.check(repeated)[0][6],'identical duplicate collapsed')
        self.assertEqual(self.check(repeated.replace('0:41','0:02',2))[0][4],
                         'invalid')

    def test_atomic_snapshot(self):
        revision = '{"sha":"'+'a'*40+'"}'
        with patch.object(a,'fetch',side_effect=[revision,self.results,self.stats]*2):
            for _ in range(2):
                self.assertEqual(a.refresh(self.history,self.store)['counts'],{'matched':2})
        with patch.object(a,'fetch',side_effect=[revision,self.results,a.STATS]):
            with self.assertRaises(ValueError):
                a.refresh(self.history,self.store)
        with closing(sqlite3.connect(self.store)) as db:
            self.assertEqual(db.execute('SELECT count(*) FROM verified_rounds').fetchone()[0],2)
            self.assertEqual(db.execute('SELECT count(*) FROM sync_info').fetchone()[0],2)


if __name__ == '__main__':
    unittest.main()
