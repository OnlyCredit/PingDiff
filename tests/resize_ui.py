"""Resize and restore with pending choices, using an isolated profile."""

import sys, tempfile

sys.path.insert(0, ".")
from pingdiff.app import App, tk

with tempfile.TemporaryDirectory() as d:
    root = tk.Tk()
    errors = []
    root.report_callback_exception = lambda t, e, b: errors.append(e)
    a = App(root, d, True)
    a.rules = []
    a.s.set("game", "cod.exe")
    a.go(7)
    p = a.picker
    root.geometry("1100x660+30+30")
    root.update()
    p.toggle("us-iowa")
    p.country_filter.set("Brazil")
    for globe in (False, True):
        if globe:
            p.toggle_map()
        for size in ("1500x860", "1100x660", "1360x850", "1100x660"):
            root.geometry(size)
            root.update()
            assert p.edits == {"us-iowa": True}
            assert set(p.visible_cities()) == set(p.countries["BR"])
            assert p.tree.winfo_width() > 500
            assert p.actions[True].winfo_width() >= p.actions[True].winfo_reqwidth()
        root.state("zoomed")
        root.update()
        root.state("normal")
        root.update()
        p.toggle("br-rio")
        assert p.tree.set("br-rio", "status") == "Will block"
        p.toggle("br-rio")
        assert p.tree.set("br-rio", "status") == "Open"
    p.toggle_map()
    p.clear_filters()
    assert p.tree.set("us-iowa", "status") == "Will block"
    assert not errors, errors
    a.close()
