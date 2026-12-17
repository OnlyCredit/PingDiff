import unittest
from unittest.mock import patch
from uuid import uuid4
from pingdiff import firewall as fw


class ReadTests(unittest.TestCase):
    def test_empty_windows_group(self):
        group = "PingDiffTest" + uuid4().hex
        self.assertEqual(fw.ps(fw.GET.replace("PingDiff", group), timeout=15), [])

    def test_bad_snapshot(self):
        with patch.object(fw, "saved_rules", side_effect=ValueError()):
            for value in (None, {}, [dict(ips=[])]):
                with (
                    patch.object(fw, "ps", return_value=value),
                    self.assertRaises(ValueError),
                ):
                    fw.current()

    def test_private_error(self):
        message, detail = fw.read_error(PermissionError("private path"), False)
        self.assertNotIn("private path", message + detail)
        self.assertIn("FW-DENIED", detail)

    def test_tcp_fallback(self):
        with (
            patch(
                "socket.getaddrinfo",
                return_value=[
                    (23, 1, 6, "", ("::1", 443)),
                    (2, 1, 6, "", ("127.0.0.1", 443)),
                ],
            ),
            patch("socket.socket") as sock,
            patch("time.sleep"),
        ):
            connect = sock.return_value.__enter__.return_value.connect
            connect.side_effect = [OSError(), None, None]
            self.assertTrue(all(v >= 0 for v in fw.tcp("test", 2)))
            self.assertEqual(connect.call_count, 3)

    def test_dns_retry_and_alternate_ipv4(self):
        import socket
        answers = [(2,1,6,"",(f"192.0.2.{i}",443)) for i in range(1,4)]
        with (
            patch("socket.getaddrinfo", side_effect=[socket.gaierror(socket.EAI_AGAIN, "retry"), answers]),
            patch("socket.socket") as sock,
            patch("time.sleep"),
        ):
            connect = sock.return_value.__enter__.return_value.connect
            connect.side_effect = [TimeoutError(), TimeoutError(), None, None]
            values = fw.tcp("test", 3)
            self.assertEqual(values[0], -1)
            self.assertTrue(min(values[1:]) >= 0)
            self.assertEqual(connect.call_args.args[0], answers[2][4])
