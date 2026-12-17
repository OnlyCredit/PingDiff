import tempfile,unittest
from unittest.mock import patch
from pingdiff import attempts as a
from pingdiff.store import Store

class Attempts(unittest.TestCase):
    def check(self,city="Honolulu",path="cod.exe"):
        rules=[dict(name='PingDiff Test #1',action='Block',program='cod.exe',enabled='True',ips=['192.0.2.0/24'])]
        events=[('','192.0.2.1','','udp','Blocked'),('','192.0.2.2','','udp','Allowed'),('','198.51.100.1','','udp','Blocked')]
        with patch.object(a.fw,'current',return_value=rules),patch.object(a,'probe',return_value=(111,'3/3')):
            return a.check(city,{'192.0.2.0/24'},path,events)
    def test_overlap(self):
        d=self.check()
        self.assertEqual((d['matched'],d['blocked'],d['allowed'],d['blocked_ranges']),(1,2,1,1))
        self.assertEqual(self.check(path="another.exe")['matched'],0)
    def test_no_target(self):
        self.assertEqual(self.check("Bogota")["ping"],111)
        d=self.check("Rio de Janeiro",'')
        self.assertIsNone(d['ping'])
        self.assertIsNone(d['matched'])
    def test_persistence(self):
        with tempfile.TemporaryDirectory() as folder:
            s=Store(folder)
            for outcome,city,ping in [('Connected','Honolulu',95),('COD error','Honolulu',121),('Connected','Santiago',167)]:
                a.save(s,'2026-12-13 00:00:00',outcome,city,ping,200,'Off',self.check(city))
            s.db.close()
            s=Store(folder)
            data=a.history(s)
            detail=a.describe(data[1],data)
            self.assertIn("95 ms connected",detail)
            self.assertIn("121 ms failed",detail)
            self.assertNotIn("167 ms",detail)
            self.assertIn("Search ceiling   200 ms",detail)
            s.db.close()
    def test_probe_failure(self):
        with patch.object(a.fw,'tcp',side_effect=a.socket.gaierror()):
            self.assertEqual(a.probe('example.invalid'),(None,'DNS error'))

