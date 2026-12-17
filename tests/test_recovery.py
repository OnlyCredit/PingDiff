from uuid import uuid4
import tempfile,unittest
from pathlib import Path
from unittest.mock import patch,Mock
from pingdiff import recorder as rec

class Recovery(unittest.TestCase):
    @patch.object(rec, "LIVE_MUTEX", "PingDiffTest-" + uuid4().hex)
    def test_lock(self):
        h=rec._claim()
        try:
            with self.assertRaises(RuntimeError):
                rec._claim()
        finally:
            h.Close()
        rec._claim().Close()

    def test_access_denied(self):
        import win32api
        error = win32api.error(5, "CreateMutex", "Access is denied")
        with patch("win32event.CreateMutex", side_effect=error):
            with self.assertRaisesRegex(RuntimeError, "recording lock"):
                rec._claim()

    def test_interruption(self):
        with tempfile.TemporaryDirectory() as d,patch.object(rec,"read_flags",return_value=3),patch.object(rec,"_run",return_value=Mock(returncode=0,stdout="")) as run:
            f=Path(d)/"connection-audit.txt"
            f.write_text("1")
            r=rec.Recorder(d,{"cod.exe"},"",None)
            r._enable_audit()
            self.assertTrue(r.owns_backup)
            self.assertEqual(f.read_text(),"1")
            self.assertEqual(run.call_count,1)
            r._restore_audit()
            self.assertFalse(f.exists())
            self.assertIn("/failure:disable",run.call_args.args[0])
