import unittest
from tempfile import TemporaryDirectory
from unittest.mock import patch
from pingdiff import probes, attempts
from pingdiff.store import Store, HOSTS
from pingdiff.selector import Selector

class RegionalTests(unittest.TestCase):
    def test_upgrade(self):
        with TemporaryDirectory() as folder:
            s = Store(folder)
            s.set("pinned", '["us-iowa"]')
            s.set("regional_probes","2")
            with s.db:
                s.db.executemany("delete from catalog where origin=?", [(k,) for k in probes.EXTRA])
            before = Selector.__new__(Selector)
            before.s = s
            before.load_catalog()
            s.db.close()
            s = Store(folder)
            try:
                after = Selector.__new__(Selector)
                after.s = s
                after.load_catalog()
                self.assertEqual(before.ips,after.ips)
                self.assertEqual(set(HOSTS.values()) - {n for n,c in after.city.values()}, set())
                self.assertEqual(s.get("pinned"),'["us-iowa"]')
                self.assertEqual(len(s.rows("select * from catalog where source='Ping target'")),len(HOSTS))
                s.measure_many([("Kyiv","217.12.210.3",[120,None,140],""),
                                ("Bogota","objectstorage.sa-bogota-1.oraclecloud.com",[100],"")],None)
                self.assertEqual(s.rows("select city,avg,method from mp order by city"),
                                 [("Bogota",100,"TCP 443"),("Kyiv",130,"ICMP")])
            finally:
                s.db.close()

    def test_echo(self):
        with patch.object(probes,"echo",return_value=[100,-1,110]),patch.object(attempts.fw,"tcp") as tcp:
            self.assertEqual(attempts.probe("217.12.210.3"),(105,"2/3"))
            tcp.assert_not_called()
        with self.assertRaises(ValueError):
            probes.echo("192.0.2.8",3)


    def test_saved_choices(self):
        from pingdiff.selector import saved_choices
        bad = dict(pinned="[",presets="null")
        self.assertEqual(saved_choices(bad),(set(),{}))
        self.assertEqual(bad["pinned"],"[")
        mixed = dict(pinned='["us-iowa",{}]', presets='{"Bad":{"us-iowa":"false"},"OK":{"us-iowa":false}}')
        self.assertEqual(saved_choices(mixed),({"us-iowa"},{"OK":{"us-iowa":False}}))
