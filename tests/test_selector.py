import unittest
from pingdiff.selector import make_plan
from pingdiff.firewall import plan


class Selection(unittest.TestCase):
    def test_clear_exact_and_keep_other_programs(self):
        old = plan([], "Block", ["192.0.2.0/24", "198.51.100.0/24"], "cod.exe")
        other = dict(old[0], program="Any", name="PingDiff legacy #1")
        old.append(other)
        result = make_plan(old, "cod.exe", {"203.0.113.0/24"}, {"192.0.2.0/24"})
        self.assertIn(other, result)
        self.assertEqual(result[0]["ips"], ["198.51.100.0/24"])
        self.assertEqual(result[-1]["ips"], ["203.0.113.0/24"])
        self.assertEqual(len(old[0]["ips"]), 2)

    def test_conflicting_locations(self):
        with self.assertRaises(ValueError):
            make_plan([], "cod.exe", {"192.0.2.0/24"}, {"192.0.2.0/24"})

    def test_rule_chunks(self):
        ips = {f"192.0.{i // 256}.{i % 256}" for i in range(501)}
        result = make_plan([], "cod.exe", ips, set())
        self.assertEqual(len(result), 2)
        self.assertEqual(len(set(x["name"] for x in result)), 2)
        self.assertTrue(
            all(x["program"] == "cod.exe" and x["action"] == "Block" for x in result)
        )
