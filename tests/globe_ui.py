import sys, tempfile
from types import SimpleNamespace
sys.path.insert(0, ".")
from pingdiff.app import App, tk, now

with tempfile.TemporaryDirectory() as d:
    r = tk.Tk()
    a = App(r, d, True)
    r.geometry("1100x660+20000+20000")
    errors = []
    r.report_callback_exception = lambda t, e, b: errors.append(e)
    a.rec = SimpleNamespace(running=True, error="", stop=lambda: None)
    a.go(7)
    p = a.picker
    r.update()
    assert not a.show_globe and not p.globe.winfo_ismapped()
    p.toggle_map()
    r.update()
    assert a.show_globe and p.globe.winfo_ismapped()
    assert p.map_button.cget("text") == "List"
    assert p.globe.points
    p.q.set("Santiago")
    r.update()
    x, y, k = p.globe.points[0]
    assert k == "cl-santiago"
    e = SimpleNamespace(x=x, y=y)
    p.globe.press(e)
    p.globe.release(e)
    assert a.location_edits == {k: True}
    p.globe.press(e)
    p.globe.drag(SimpleNamespace(x=x+80, y=y))
    p.globe.release(e)
    assert a.location_edits == {k: True}
    p.q.set("")
    for proto, place, expected in [("udp","Chicago provider","us-chicago"),
                                   ("udp","Chicago provider, Santiago test",None),
                                   ("tcp","Chicago provider",None)]:
        a.s.event((now(),"192.0.2.1","3010",proto,"Blocked","cod.exe",place,"Unknown"))
        p.update_live()
        assert p.globe.live == expected
    p.toggle_map()
    p.clock()
    assert p.tree.set(k,"status") == "Will block" and ":" in p.tree.set(k,"time")
    assert not errors, errors
    a.rec = None
    a.close()

