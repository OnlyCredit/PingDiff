"""Exercise slow, cancelled and completed provider tests without using the network."""

from pathlib import Path
import sys, tempfile, threading, time
from types import SimpleNamespace
from unittest.mock import patch

sys.path.insert(0, ".")
from pingdiff.app import App, tk, fw, HOSTS

with tempfile.TemporaryDirectory() as profile:
    root = tk.Tk()
    a = App(root, profile, True)
    errors = []
    root.report_callback_exception = lambda typ, e, tb: errors.append(e)
    a.rules = []
    a.s.set("game", "cod.exe")
    a.times = {"Iowa": 62}
    a.go(7)
    p = a.picker
    p.country_filter.set("United States")
    p.q.set("Iowa")
    p.toggle("us-iowa")
    root.update()

    def wait_for(condition):
        end = time.monotonic() + 5
        while not condition() and time.monotonic() < end:
            root.update()
            time.sleep(0.01)
        assert not errors, errors
        assert condition()

    gate = threading.Event()

    def probe(host, n):
        if HOSTS[host] == "Iowa":
            return [11, 12, 13]
        gate.wait(5)
        return [30, 30, 30]

    with patch("pingdiff.probes.echo", side_effect=probe), patch.object(fw, "tcp", side_effect=probe):
        p.ping_button.invoke()
        wait_for(lambda: p.tree.set("us-iowa", "ping") == "12.0 ms")
        assert a.busy
        p.ping_button.invoke()
        assert not a.busy and a.times == {"Iowa": 62}
        assert not a.s.rows("select * from mp")
        gate.set()
        p.ping_button.invoke()
        wait_for(lambda: not a.busy)
        assert len(a.s.rows("select * from mp")) == len(HOSTS)
    with patch("pingdiff.pings.PingRun.start",return_value=None):
        p.ping_button.invoke()
        run=a.ping_run
        run.ready.put(("Iowa","compute.us-central1.rep.googleapis.com",[23,21,22],""))
        run.deadline=0
        wait_for(lambda: not a.busy)
        assert run.stopped.is_set() and a.times=={"Iowa":22}
        assert "unfinished" in a.status.cget("text")
        assert len(a.s.rows("select * from mp"))==len(HOSTS)+1
    a.rec = SimpleNamespace(running=True, error="", stop=lambda: None)
    a.update_live_controls()
    a.stop_live()
    wait_for(lambda: a.rec is None)
    assert p is a.picker and p.visible_cities() == ("us-iowa",)
    assert p.country_filter.get() == "United States" and p.edits == {"us-iowa": True}
    a.go(6)
    a.go(7)
    assert (
        a.picker.country_filter.get() == "United States" and a.picker.q.get() == "Iowa"
    )
    assert a.picker.visible_cities() == ("us-iowa",)
    a.close()
