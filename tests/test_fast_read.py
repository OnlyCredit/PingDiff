import unittest
from unittest.mock import patch
from pingdiff import firewall as fw


class FastRead(unittest.TestCase):
    rule = r"v2.33|Action=Block|Active=TRUE|Dir=Out|Protocol=17|RA4=192.0.2.0/255.255.255.0|RA6=2001:db8::/64|App=C:\Games\cod.exe|Name=PingDiff us-east #1|EmbedCtxt=PingDiff|"

    def test_parse(self):
        r = fw.decode_saved(self.rule)
        self.assertEqual(r["ips"], ["192.0.2.0/24", "2001:db8::/64"])
        self.assertEqual(r["program"], r"C:\Games\cod.exe")
        self.assertEqual(r["enabled"], "True")
        self.assertEqual(
            fw.decode_saved(self.rule.replace("TRUE", "FALSE"))["enabled"], "False"
        )

    def test_ignore_unrelated(self):
        self.assertIsNone(fw.decode_saved(self.rule.replace("PingDiff", "Other")))

    def test_unsupported(self):
        for item in [
            self.rule.replace("Out", "In"),
            self.rule + "LPort=80|",
            self.rule.replace("17", "6"),
        ]:
            with self.assertRaises(ValueError):
                fw.decode_saved(item)

    def test_fallback(self):
        with (
            patch.object(fw, "saved_rules", side_effect=PermissionError()),
            patch.object(fw, "ps", return_value=[]) as ps,
        ):
            self.assertEqual(fw.current(), [])
            ps.assert_called_once_with(fw.GET, timeout=15)
