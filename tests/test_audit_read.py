import unittest, tempfile, ctypes
from unittest.mock import Mock, patch
from pathlib import Path
from pingdiff import recorder as rec


class AuditReadTests(unittest.TestCase):
    def setUp(self):
        d = tempfile.TemporaryDirectory()
        self.addCleanup(d.cleanup)
        self.r = rec.Recorder(d.name, {"cod.exe"}, "", None)
        self.backup = Path(d.name) / "connection-audit.txt"

    def test_disabled_windows_flag(self):
        self.assertEqual([rec.normalize_flags(i) for i in range(5)], [0, 1, 2, 3, 0])
        with self.assertRaises(ValueError):
            rec.normalize_flags(7)

    def test_csv_fallback(self):
        line = (
            'machine,system,subcategory,"'
            + rec.SUBCATEGORY.lower()
            + '",disabled,, 4 ,'
        )
        with (
            patch.object(rec, "native_flags", side_effect=AttributeError()),
            patch.object(rec, "_run", return_value=Mock(returncode=0, stdout=line)),
        ):
            self.assertEqual(rec.read_flags(), 0)

    def test_denied_no_write(self):
        with (
            patch.object(rec, "native_flags", side_effect=ctypes.WinError(5)),
            patch.object(rec, "_run") as run,
        ):
            with self.assertRaisesRegex(PermissionError, "error 5"):
                self.r._enable_audit()
            run.assert_not_called()
            self.assertFalse(self.backup.exists())

    def test_bad_format_no_write(self):
        with (
            patch.object(rec, "native_flags", side_effect=ValueError()),
            patch.object(
                rec, "_run", return_value=Mock(returncode=0, stdout="bad report")
            ) as run,
        ):
            with self.assertRaisesRegex(RuntimeError, "format"):
                self.r._enable_audit()
            self.assertEqual(run.call_count, 1)
            self.assertFalse(self.backup.exists())

    def test_existing_policy_untouched(self):
        with (
            patch.object(rec, "read_flags", return_value=3),
            patch.object(rec, "_run") as run,
        ):
            self.r._enable_audit()
            self.r._restore_audit()
            run.assert_not_called()

    def test_backup_and_restore(self):
        with (
            patch.object(rec, "read_flags", return_value=0),
            patch.object(rec, "_run", return_value=Mock(returncode=0)) as run,
        ):
            self.r._enable_audit()
            self.assertEqual(self.backup.read_text(), "0")
            self.r._restore_audit()
            self.assertFalse(self.backup.exists())
            self.assertIn("/success:disable", run.call_args.args[0])
            self.assertIn("/failure:disable", run.call_args.args[0])
