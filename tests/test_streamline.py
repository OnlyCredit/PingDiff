import hashlib, unittest
from pathlib import Path
from tempfile import TemporaryDirectory
from unittest.mock import patch, Mock
from types import SimpleNamespace
from pingdiff import game, updates
from pingdiff.app import App
from pingdiff.store import HOSTS, Store


class Streamline(unittest.TestCase):
    def test_install(self):
        data = b"new"
        info = ("4.0.0", "fake", hashlib.sha256(data).hexdigest(), 3)
        with (
            TemporaryDirectory() as d,
            patch.object(updates, "fetch", return_value=data),
        ):
            old = Path(d) / "PingDiff.exe"
            old.write_bytes(b"old")
            with patch.object(Path, "rename", side_effect=PermissionError()):
                saved = updates.install(info, old)
                self.assertEqual(saved.read_bytes(), data)
                self.assertEqual(old.read_bytes(), b"old")
            self.assertEqual(updates.install(info, old), old)
            self.assertEqual(old.read_bytes(), data)
            self.assertEqual(next(Path(d).glob("*.bak")).read_bytes(), b"old")

    def test_game_detection(self):
        with (
            patch.object(game, "find", side_effect=[OSError(), "cod.exe"]),
            patch.object(game.os.path, "isfile", return_value=True),
        ):
            self.assertEqual(game.discover(), ("Battle.net", "cod.exe"))
        with patch.object(
            game.subprocess,
            "run",
            return_value=SimpleNamespace(returncode=0, stdout=b'"cod.exe","100"'),
        ):
            self.assertTrue(game.running())

    def test_auto_live(self):
        a = SimpleNamespace(
            watch_busy=True,
            s={"auto_live": "1"},
            manual_pause=False,
            busy=False,
            writing=False,
            rec=None,
            auto_session=False,
            toggle=Mock(),
        )
        App.game_state(a, True)
        App.game_state(a, True)
        a.toggle.assert_called_once_with(automatic=True)
        a.rec = True
        App.game_state(a, False)
        self.assertEqual(a.toggle.call_count, 1)
        a.auto_session = True
        App.game_state(a, None)
        self.assertEqual(a.toggle.call_count, 1)
        App.game_state(a, False)
        self.assertEqual(a.toggle.call_count, 2)
        a.s["auto_live"] = "0"
        a.rec = None
        App.game_state(a, True)
        self.assertEqual(a.toggle.call_count, 2)

    def test_targets(self):
        self.assertEqual(len(set(HOSTS.values())), 87)
        self.assertEqual(HOSTS["compute.us-central1.rep.googleapis.com"], "Iowa")
        with TemporaryDirectory() as d:
            for _ in range(2):
                s = Store(d)
                self.assertEqual(
                    len(
                        s.rows("select address from catalog where source='Ping target'")
                    ),
                    len(HOSTS),
                )
                s.db.close()
