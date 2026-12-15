import unittest
from unittest.mock import patch, Mock
from types import SimpleNamespace as Obj
import sqlite3
from pingdiff import firewall as fw, native
from pingdiff.selector import make_plan


class Rules(list):
    def Item(self, name):
        return next(x for x in self if x.Name == name)

    def Add(self, obj):
        self.append(obj)

    def Remove(self, name):
        self.remove(self.Item(name))


class NativeTests(unittest.TestCase):
    def setUp(self):
        self.a = dict(
            name="PingDiff Locations #1",
            program=r"C:\Games\cod.exe",
            action="Block",
            enabled="True",
            ips=["192.0.2.1"],
        )
        self.b = dict(self.a, name="PingDiff Locations #2", ips=["198.51.100.1"])
        self.c = dict(self.a, name="PingDiff Locations #3", ips=["203.0.113.1"])
        self.rules = Rules(
            Obj(
                Name=r["name"],
                Grouping="PingDiff",
                Protocol=17,
                Direction=2,
                Action=0,
                Profiles=2147483647,
                Enabled=True,
                LocalPorts="*",
                RemotePorts="*",
                LocalAddresses="*",
                RemoteAddresses=r["ips"][0],
                ApplicationName=r["program"],
            )
            for r in (self.a, self.b)
        )

    def test_add_edit_remove(self):
        commit = native.prepare(
            self.rules, Obj, [self.a, self.b], [dict(self.a, ips=["192.0.2.2"]), self.c]
        )
        self.assertEqual(self.rules[0].RemoteAddresses, "192.0.2.1")
        commit()
        self.assertEqual([r.Name for r in self.rules], [self.a["name"], self.c["name"]])
        self.assertEqual(self.rules[0].RemoteAddresses, "192.0.2.2")
        self.assertEqual(self.rules[1].Grouping, "PingDiff")
        self.assertEqual(self.rules[1].Protocol, 17)

    def test_no_ambiguous_edits(self):
        self.rules.append(self.rules[0])
        self.assertIsNone(native.prepare(self.rules, Obj, [self.a], []))
        self.rules.pop()
        self.rules[0].Grouping = "Other"
        self.assertIsNone(native.prepare(self.rules, Obj, [self.a], []))
        self.assertIsNone(native.prepare(self.rules, Obj, [], [self.b]))
        self.assertIsNone(
            native.prepare(self.rules, Obj, [], [dict(self.c, program="Any")])
        )

    def test_fallback_and_rollback(self):
        db = sqlite3.connect(":memory:")
        self.addCleanup(db.close)
        db.execute("create table snapshots(stamp,config)")
        with (
            patch.object(fw, "ps") as ps,
            patch.object(native, "apply_native", return_value=False) as apply,
        ):
            args = Obj(db=db), [self.a], [self.b], lambda: [self.a]
            self.assertEqual(fw.apply(*args), "PowerShell")
            self.assertEqual(ps.call_args.args[1]["rules"], [self.b])
            apply.side_effect = RuntimeError("simulated failure")
            with self.assertRaises(RuntimeError):
                fw.apply(*args)
            self.assertEqual(ps.call_count, 2)
            self.assertEqual(ps.call_args.args[1]["rules"], [self.a])

    def test_country_batches(self):
        ips = {"192.0.2.1": "CA", "198.51.100.1": "US", "203.0.113.1": "US"}
        rows = make_plan([], self.a["program"], set(ips), set(), ips)
        self.assertEqual(len(rows), 2)
        self.assertEqual(len(rows[1]["ips"]), 2)
        new = make_plan(rows, self.a["program"], set(), {"192.0.2.1"}, ips)
        self.assertEqual(fw.changes(rows, new), ([rows[0]], []))
