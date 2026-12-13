import unittest, tempfile, sqlite3
from pathlib import Path
from pingdiff.store import Store


class MapTests(unittest.TestCase):
    def test_upgrade_and_separation(self):
        with tempfile.TemporaryDirectory() as path:
            db = sqlite3.connect(Path(path) / "studio.db")
            db.executescript("""create table dmz(city,country,region,provider,players integer,stamp);
            insert into dmz values('London','GB','Europe','',0,'2026-01-01');""")
            db.close()
            s = Store(path)
            self.assertEqual(s.rows("select map_name from dmz"), [("Unassigned",)])
            self.assertFalse(s.rank())
            with s.db:
                for name, n in [("Hajin", 1), ("X01", 12)]:
                    s.db.execute(
                        "insert into dmz values('London','GB','Europe','',?,'2026-01-02',?)",
                        (n, name),
                    )
            self.assertEqual(s.rank()[0][7], 100)
            s.set("dmzmap", "X01")
            s.db.close()
            s = Store(path)
            self.assertEqual(s.map_name(), "X01")
            self.assertEqual(s.rank()[0][7], 0)
            self.assertEqual(len(s.rows("select * from dmz")), 3)
            s.db.close()
