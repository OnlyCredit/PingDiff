from uuid import uuid4
from pingdiff.store import Store, SEED, FIELDS, json, csv, export, now, Path
from pingdiff import firewall as fw, recorder
from unittest.mock import Mock, patch
import tempfile, unittest, collections


class Studio(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.tmp = tempfile.TemporaryDirectory()
        cls.s = Store(cls.tmp.name)

    @classmethod
    def tearDownClass(cls):
        cls.s.db.close()
        cls.tmp.cleanup()

    def test_inventory(self):
        d = json.loads(SEED.read_text())
        for k in d["sources"]:
            self.assertCountEqual(
                d[k + "_cidrs"],
                [r[1] for r in self.s.search(source=k, status="Community")],
            )
        self.assertTrue(self.s.search("Chicago", status="Infrastructure"))
        self.assertTrue(self.s.search("il-us-ping.vultr.com"))

    def test_independence(self):
        s = self.s
        with s.db:
            for n in (0, 3, 7):
                s.db.execute(
                    "insert into dmz values(?,?,?,?,?,?,'Hajin')",
                    ("Example", "XX", "R", "P", n, now()),
                )
        d = s.rank()
        self.assertEqual(d[0][4:8], (3, 1, 2, 66.7))
        self.assertFalse(s.rank(("elsewhere", "", "")))
        s.measure("Example", "127.0.0.1", [10, 12, None, 16])
        s.measure("Other", "127.0.0.1", [None, None])
        s.measure("Example", "127.0.0.1", [1, 1], method="TCP 443")
        self.assertEqual(s.rank(), d)
        re = Store(self.tmp.name)
        self.assertEqual(re.rank(), d)
        self.assertEqual(
            re.rows("select * from latency where method='ICMP'")[0][1:6],
            (12.67, 10, 16, 3, 25),
        )
        self.assertIsNone(re.rows("select * from latency where city='Other'")[0][7])
        re.db.close()

    def test_import_export(self):
        s = self.s
        item = dict(address="192.0.2.5", favorite=1, team="Demo", status="Observed")
        s.add([item])
        rows = [r[1:] for r in s.search(team="Demo", fav=True, status="Candidate")]
        self.assertEqual(len(rows), 1)
        for ext in [".csv", ".json"]:
            p = s.path / ("roundtrip" + ext)
            export(p, FIELDS, rows)
            with p.open(encoding="utf8") as f:
                data = json.load(f) if ext == ".json" else list(csv.DictReader(f))
            self.assertEqual(data[0]["address"], item["address"])
            s.add(data)
        with self.assertRaises(ValueError):
            s.add([item, dict(address="invalid")])
        self.assertEqual(len(s.search(team="Demo")), 3)

    def test_firewall(self):
        ips = ["192.0.2.0/24", "198.51.100.0/24"]
        old = fw.plan([], "Block", ips, "cod.exe")
        new = fw.plan(old, "Allow", ips[:1], "cod.exe")
        self.assertEqual(new[0]["ips"], ips[1:])
        self.assertEqual(new[1]["action"], "Allow")
        write = Mock(side_effect=[RuntimeError(), True])
        with self.assertRaises(RuntimeError):
            fw.apply(self.s, old, new, lambda: old, write)
        self.assertEqual(write.call_args.args[1]["rules"], old)
        self.assertEqual(
            json.loads(self.s.rows("select config from snapshots")[0][0]), old
        )
        self.assertIn("-Direction Outbound", fw.WRITE)
        self.assertIn("Group -eq 'PingDiff'", fw.WRITE)
        with self.assertRaises(ValueError):
            fw.plan([], "Block", ["0.0.0.0/0"], "cod.exe")
        with self.assertRaises(RuntimeError):
            fw.apply(self.s, old, new, lambda: [], write)

    def test_events(self):
        s = self.s
        rec = recorder.Recorder(str(s.path), {"cod.exe"}, "", s)
        xml = (
            '<Events><Event xmlns="'
            + recorder.NS[1:-1]
            + '"><System><EventRecordID>2</EventRecordID><EventID>5157</EventID><TimeCreated SystemTime="2026-01-01T01:00:00Z"/></System><EventData><Data Name="Application">cod.exe</Data><Data Name="Direction">%%14592</Data><Data Name="SourceAddress">8.8.8.8</Data><Data Name="SourcePort">1234</Data><Data Name="Protocol">17</Data></EventData></Event></Events>'
        )
        event = recorder.parse_events(xml)[0]
        rec._add(event)
        rec._add(dict(event, id="5156"))
        rows = s.rows("select * from events")
        self.assertEqual(rows[0][1:6], ("8.8.8.8", "1234", "udp", "Blocked", "cod.exe"))
        self.assertEqual(rows[1][4], "Allowed")
        self.assertEqual(len(s.search(status="Observed")), 1)
        for ext in [".json", ".csv"]:
            p = s.path / ("events" + ext)
            export(p, list("abcdefgh"), rows)
            self.assertIn("Blocked", p.read_text())

    @patch.object(recorder, "LIVE_MUTEX", "PingDiffTest-" + uuid4().hex)
    def test_audit_recovery(self):
        f = self.s.path / "connection-audit.txt"
        f.write_text("2")
        with patch.object(recorder, "_run", return_value=Mock(returncode=1)):
            with self.assertRaises(RuntimeError):
                recorder.restore_stale(str(self.s.path))
        self.assertTrue(f.exists())
        with patch.object(recorder, "_run", return_value=Mock(returncode=0, stdout="")) as run:
            recorder.restore_stale(str(self.s.path))
            self.assertIn("/failure:enable", run.call_args.args[0])
            self.assertIn("/success:disable", run.call_args.args[0])
