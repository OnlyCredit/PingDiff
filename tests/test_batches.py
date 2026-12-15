import tempfile, unittest, copy
from unittest.mock import patch
from pingdiff.store import Store
from pingdiff.recorder import Recorder


class RecordingTests(unittest.TestCase):
    def setUp(self):
        d = tempfile.TemporaryDirectory()
        self.addCleanup(d.cleanup)
        self.store = Store(d.name)
        self.addCleanup(self.store.db.close)
        self.rec = Recorder(d.name, {"cod.exe"}, "", self.store)
        self.event = {
            "Application": "cod.exe",
            "Direction": "%%14592",
            "SourceAddress": "8.8.8.8",
            "SourcePort": "123",
            "Protocol": "17",
            "id": "5156",
            "record": 1,
        }

    def test_batch_retry(self):
        r = self.rec
        r._ingest([self.event])
        original = copy.deepcopy(r.servers)
        more = [
            dict(self.event, SourcePort="321", record=2),
            dict(self.event, record=3, SourceAddress="8.8.4.4", id="5157"),
        ]
        with (
            patch.object(
                self.store, "record_events", side_effect=OSError("Test write error")
            ),
            self.assertRaises(OSError),
        ):
            r._ingest(more)
        self.assertEqual(r.servers, original)
        self.assertEqual(r._last, 1)
        r._ingest(more)
        self.assertEqual(r._last, 3)
        self.assertEqual(
            self.store.rows("select result from events order by rowid"),
            [("Allowed",), ("Allowed",), ("Blocked",)],
        )
        self.assertEqual(len(self.store.search(status="Observed")), 2)

    def test_networks(self):
        rows = [
            ("192.0.2.0/24", "Region", "US", "", "", "Test", "Community", "one"),
            ("192.0.2.8/29", "City", "US", "", "", "Test", "Community", "two"),
            ("2001:db8::/32", "Site", "US", "", "", "Test", "Community", "three"),
        ]
        self.store.insert(rows)
        self.assertEqual(self.store.find("192.0.2.10"), "City Test")
        self.assertEqual(self.store.find("192.0.2.90"), "Region Test")
        self.assertEqual(self.store.find("2001:db8::1"), "Site Test")

    def test_catalog_revision(self):
        s = self.store
        before = s.catalog_revision()
        s.measure("Test", "local", [2, 3, 4])
        s.set("pinned", "[]")
        self.assertEqual(before, s.catalog_revision())
        with s.db:
            s.insert(
                [("192.0.2.7", "Test", "US", "", "", "Example", "Community", "revtest")]
            )
        self.assertNotEqual(before, s.catalog_revision())
        self.assertFalse(
            s.rows("select name from main.sqlite_master where name like 'revision_%'")
        )
