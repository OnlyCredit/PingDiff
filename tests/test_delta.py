from unittest import TestCase
from unittest.mock import Mock
from types import SimpleNamespace
import sqlite3, json
from pingdiff import firewall as f
from pingdiff.selector import make_plan


class Delta(TestCase):
    def setUp(self):
        self.rows = make_plan(
            [], "cod.exe", {f"192.0.{i // 256}.{i % 256}" for i in range(1001)}, set()
        )
        self.db = sqlite3.connect(":memory:")
        self.addCleanup(self.db.close)
        self.db.execute("create table snapshots(stamp, config)")
        self.store = SimpleNamespace(db=self.db)

    def test_readback(self):
        reordered = [dict(r, ips=r["ips"][::-1]) for r in self.rows[::-1]]
        self.assertTrue(f.same_rules(reordered, self.rows))
        self.assertFalse(f.same_rules(self.rows + self.rows[:1], self.rows))
        reordered[0]["ips"].pop()
        self.assertFalse(f.same_rules(reordered, self.rows))

    def test_no_write_or_backup_for_reorder(self):
        write = Mock()
        new = [dict(r, ips=r["ips"][::-1]) for r in self.rows[::-1]]
        f.apply(self.store, self.rows, new, lambda: self.rows, write)
        write.assert_not_called()
        self.assertFalse(self.db.execute("select * from snapshots").fetchall())

    def test_only_changed_batch_and_scoped_rollback(self):
        old = self.rows
        new = make_plan(old, "cod.exe", set(old[1]["ips"]), {old[0]["ips"][0]})
        write = Mock(side_effect=[RuntimeError("simulation"), True])
        with self.assertRaisesRegex(RuntimeError, "simulation"):
            f.apply(self.store, old, new, lambda: old, write)
        first, restore = [call.args[1] for call in write.call_args_list]
        self.assertEqual(first["rules"], [new[0]])
        self.assertEqual(restore["rules"], [old[0]])
        self.assertEqual(first["changed"], restore["changed"])
        self.assertEqual(
            json.loads(self.db.execute("select config from snapshots").fetchone()[0]),
            old,
        )

    def test_duplicate_and_enable_changes(self):
        a, b, c = self.rows
        duplicate = dict(a, program="another.exe")
        changed = dict(a, enabled="False")
        self.assertEqual(
            f.changes([a, b, c, duplicate], [changed, b, c, duplicate]),
            ([a, duplicate], [changed, duplicate]),
        )
        self.assertEqual(f.changes([a, b], [a]), ([b], []))
        self.assertEqual(f.changes([a], [a, b]), ([], [b]))

    def test_powershell_without_firewall_access(self):
        script = f.WRITE[len(f.READ) :].split("'true'")[0]
        script = script.replace(
            "$delete | Remove-NetFirewallRule", "$deleted += $delete.DisplayName"
        )
        script = "\n".join(
            "$edited += $x.name"
            if "Set-NetFirewallRule" in line
            else "$created += $x.name"
            if "New-NetFirewallRule" in line
            else line
            for line in script.splitlines()
        )
        self.assertNotIn("FirewallRule", script)
        a, b, c = self.rows
        new = [a, dict(b, enabled="False"), dict(c, name="PingDiff Example #9")]
        removed, added = f.changes(self.rows, new)
        script = "$r=$d.sample; $deleted=@(); $created=@(); $edited=@(); " + script
        script += "ConvertTo-Json -InputObject @($deleted[0],$edited[0],$created[0])"
        result = f.ps(
            script,
            dict(
                sample=[dict(DisplayName=r["name"]) for r in self.rows],
                changed=[r["name"] for r in removed + added],
                rules=added,
                updateNames=f.update_names(removed, added),
            ),
        )
        self.assertEqual(result, [c["name"], b["name"], new[2]["name"]])

    def test_in_place_identity(self):
        a = self.rows[0]
        self.assertEqual(f.update_names([a], [dict(a, program="other.exe")]), [])
        self.assertEqual(f.update_names([a, a], [a]), [])
        self.assertEqual(f.update_names([a], [dict(a, ips=["192.0.2.1"])]), [a["name"]])
