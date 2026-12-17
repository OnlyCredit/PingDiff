import tempfile, sys

sys.path.insert(0, ".")
from pingdiff.app import App, tk

with tempfile.TemporaryDirectory() as d:
    r = tk.Tk()
    errors = []
    r.report_callback_exception = lambda t, e, b: errors.append(e)
    a = App(r, d, True)
    r.geometry("1100x660+20000+20000")
    a.rules = []
    a.s.set("game", "cod.exe")
    a.go(7)
    p = a.picker
    r.update()
    p.mode.set("Testable")
    assert "ua-kyiv" in p.visible_cities() and "br-rio" not in p.visible_cities()
    p.clear_filters()
    assert p.tree.set("br-rio","ping")=="No target"
    p.toggle("us-iowa")
    p.country_filter.set("Brazil")
    assert set(p.visible_cities()) == set(p.countries["BR"])
    p.actions[True].invoke()
    assert set(p.edits) == {"us-iowa", *p.countries["BR"]}
    p.q.set("Rio")
    assert p.visible_cities() == ("br-rio",)
    p.actions[False].invoke()
    assert "br-rio" not in p.edits and "us-iowa" in p.edits
    p.mode.set("Pending")
    assert not p.visible_cities() and p.actions[True].instate(["disabled"])
    p.clear_filters()
    a.times = {"Iowa": 44, "Chicago": None, "Santiago": 130}
    p.mode.set("Under 100 ms")
    assert p.visible_cities() == ("us-iowa",)
    p.mode.set("No reply")
    assert p.visible_cities() == ("us-chicago",)
    p.mode.set("Pending")
    p.globe.choose("us-iowa")
    assert "us-iowa" not in p.visible_cities()
    p.clear_filters()
    assert len(p.visible_cities()) == len(p.city)
    assert not errors, errors
    a.close()
