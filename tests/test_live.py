import tempfile, unittest
from pingdiff.store import Store


class Live(unittest.TestCase):
    def setUp(self):
        d = tempfile.TemporaryDirectory()
        self.addCleanup(d.cleanup)
        self.s = Store(d.name)
        self.addCleanup(self.s.db.close)

    def add(self, result="Allowed", app="cod.exe", ip="192.0.2.1"):
        self.s.event(
            ("2026-01-01 00:00:00", ip, "1234", "udp", result, app, "", "Unknown")
        )

    def test_session_boundary_and_process(self):
        self.add()
        self.add(app="helper.exe")
        self.assertIsNone(self.s.latest_game(1))
        self.add("Blocked", "COD.EXE")
        row = self.s.latest_game(1)
        self.assertEqual((row[4], row[-1]), ("Blocked", 2))

    def test_frequency_is_event_count(self):
        self.add()
        self.add("Blocked")
        self.add(ip="192.0.2.2")
        self.add(app="helper.exe")
        self.assertEqual(self.s.frequencies()[0][:3], ("192.0.2.1", 1, 1))
        self.assertEqual(len(self.s.frequencies()), 2)
