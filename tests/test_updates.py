import hashlib
import unittest
from unittest.mock import patch
from pathlib import Path
from tempfile import TemporaryDirectory

from pingdiff import updates as u


class UpdateTests(unittest.TestCase):
    def setUp(self):
        self.url = "https://github.com/OnlyCredit/PingDiff/releases/download/windows-3.10.0/PingDiff.exe"
        self.asset = dict(name="PingDiff.exe", size=4, browser_download_url=self.url,
                          digest="sha256:" + hashlib.sha256(b"test").hexdigest())
        self.data = dict(tag_name="windows-3.10.0", assets=[self.asset])

    def test_versions(self):
        self.assertEqual(u.release(self.data, "3.9.0")[0], "3.10.0")
        for version in ["3.10.0", "4.0.0"]:
            self.assertIsNone(u.release(self.data, version))
        self.assertIsNone(u.release(dict(self.data, prerelease=True), "3.0.0"))

    def test_invalid_asset(self):
        self.asset["browser_download_url"] = "https://example.com"
        with self.assertRaises(ValueError):
            u.release(self.data, "3.0.0")

    def test_download(self):
        with TemporaryDirectory() as d:
            path = Path(d) / "test.exe"
            info = u.release(self.data, "3.0.0")
            with patch.object(u, "fetch", return_value=b"fail"), self.assertRaises(ValueError):
                u.download(info, path)
            self.assertFalse(path.exists())
            with patch.object(u, "fetch", return_value=b"test"):
                self.assertEqual(u.download(info, path).read_bytes(), b"test")
                with self.assertRaises(FileExistsError):
                    u.download(info, path)

