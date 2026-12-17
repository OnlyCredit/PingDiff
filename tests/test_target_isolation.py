"""Check the catalog-to-firewall boundary using a temporary database."""
import ipaddress
import unittest
from tempfile import TemporaryDirectory
from types import SimpleNamespace
from unittest.mock import Mock
from pingdiff import firewall as fw
from pingdiff.store import Store, HOSTS, is_ping_target
from pingdiff.selector import Selector

class TargetIsolation(unittest.TestCase):
    def test_mixed_staging(self):
        targets = [h.upper() + "." for h in HOSTS]
        rows = fw.plan([], "Block", [*targets, *HOSTS, "192.0.2.5", "2001:db8::1"], "cod.exe")
        self.assertEqual(rows[0]["ips"], ["192.0.2.5", "2001:db8::1"])
        with self.assertRaises(ValueError):
            fw.plan([], "Block", targets, "cod.exe")
        with self.assertRaises(ValueError):
            fw.plan([], "Block", ["0.0.0.0/0"], "cod.exe")
        with self.assertRaises(ValueError):
            fw.plan([], "Block", ["broken.invalid"], "cod.exe")

    def test_catalog_apply(self):
        with TemporaryDirectory() as d:
            s=Store(d)
            try:
                p=Selector.__new__(Selector)
                p.s=s
                p.load_catalog()
                original=p.ips
                s.insert([(host,"Bogota","CO","South America","Test",src,"Infrastructure",host)
                          for host,src in [("OBJECTSTORAGE.SA-BOGOTA-1.ORACLECLOUD.COM.","Imported"),
                                           ("retired.invalid","Ping target"),("192.0.2.7","Ping target")]])
                p.load_catalog()
                self.assertEqual(original,p.ips)
                self.assertTrue(p.ips["Bogota","CO"])
                p.path="cod.exe"
                p.a=SimpleNamespace(rules=[])
                p.current=dict.fromkeys(p.city,"off")
                p.batches={}
                def simulate(edits):
                    p.edits=edits
                    new,_=p.plan()
                    writer=Mock()
                    fw.apply(s,p.a.rules,new,read=lambda:p.a.rules,write=writer)
                    if new!=p.a.rules:
                        writer.assert_called_once()
                    return new
                for key in p.city:
                    rows=simulate({key:True})
                    for rule in rows:
                        for addr in rule["ips"]:
                            self.assertGreater(ipaddress.ip_network(addr).prefixlen,0)
                            self.assertFalse(is_ping_target(addr))
                p.a.rules=simulate(dict.fromkeys(p.city,True))
                self.assertEqual(len(p.city),121)
                self.assertEqual(sum(len(r["ips"]) for r in p.a.rules),len(p.owners))
                p.current=dict.fromkeys(p.city,"on")
                self.assertEqual(simulate(dict.fromkeys(p.city,False)),[])
                rows=simulate({"co-bogota":False})
                self.assertFalse(p.ips["Bogota","CO"].intersection(ip for r in rows for ip in r["ips"]))
            finally:
                s.db.close()
