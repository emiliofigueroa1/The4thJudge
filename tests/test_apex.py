import sqlite3
import unittest
from contextlib import closing
from pipeline.s3 import current
from pipeline.contract import RUN


class Laboratory(unittest.TestCase):
    def test_cache_matches_live_archive(self):
        path = current() / "apex.sqlite"
        with closing(sqlite3.connect(path.as_uri() + "?mode=ro", uri=True)) as db:
            db.execute(
                "attach database ? as live", ((RUN / "serving.sqlite").as_uri() + "?mode=ro",)
            )
            self.assertEqual(
                db.execute("select release from main.metadata").fetchone(),
                db.execute("select value from live.metadata where key='release_id'").fetchone(),
            )
            for phase in ["archive", "forward"]:
                self.assertEqual(
                    db.execute(
                        "select count(distinct mask) from summary where phase=?", (phase,)
                    ).fetchone()[0],
                    63,
                )
            self.assertFalse(
                db.execute("""select fight_id,winner_side from live.verdicts except
                select fight_id,side from calls where mask=63 and phase='archive'""").fetchone()
            )
            self.assertFalse(
                db.execute("""select distinct fight_id from live.round_leverage where fight_change=1 and factor!='control_seconds'
                except select fight_id from calls where mask=63 and phase='archive' and sensitive=1""").fetchone()
            )
            self.assertEqual(
                db.execute("select count(distinct fight_id) from blind").fetchone()[0], 100
            )
            self.assertFalse(
                db.execute("""select 1 from summary s join intervals i on cast(i.item as integer)=s.mask
             where i.kind='configuration' and s.phase='forward' and (abs(100.0*(s.hits-s.base)/s.n-i.gain)>1e-8 or s.n!=i.n)""").fetchone()
            )
