import sys, tempfile
from unittest.mock import patch

sys.path.insert(0, ".")
from pingdiff.app import App, tk
from pingdiff.selector import popover

with tempfile.TemporaryDirectory() as folder:
    r = tk.Tk()
    r.geometry("1100x660+20000+20000")
    errors = []
    r.report_callback_exception = lambda t, e, b: errors.append(e)
    a = App(r, folder, True)
    a.s.set("game", "cod.exe")
    a.rules = []
    a.go(7)
    r.geometry("1100x660+20000+20000")
    r.update()
    assert sum(bool(b) for b in a.buttons) == 2
    a.go(4)
    r.update()
    assert a.active==4 and a.buttons[4] is None
    a.go(7)
    p = a.picker
    p.pin("us-iowa")
    p.only("us-iowa")
    assert len(p.edits) == len(p.city) - 1 and "us-iowa" not in p.edits
    assert p.globe.selected == "us-iowa"
    with patch.object(popover, "askstring", return_value="Iowa only"):
        p.save_preset()
    p.reset()
    a.go(6)
    r.update()
    print(
        "Settings height",
        a.page.winfo_height(),
        "last control",
        a.page.winfo_children()[-1].winfo_y(),
        a.page.winfo_children()[-1].winfo_ismapped(),
    )
    a.go(7)
    p = a.picker
    assert p.visible_cities()[0] == "us-iowa"
    assert str(p.row_icon("us-iowa")) in p.tree.item("us-iowa", "image")
    p.stage(p.presets["Iowa only"])
    assert len(p.edits) == len(p.city) - 1 and "us-iowa" not in p.edits
    with patch("pingdiff.selector.zones.is_quiet", return_value=True):
        p.clock()
        for key, state in (("us-iowa", "off"), ("us-chicago", "on")):
            icons = (
                a.theme.favorite_icons if key == "us-iowa" else a.theme.location_icons
            )
            assert str(icons[state, True]) in p.tree.item(key, "image")
    with patch("pingdiff.selector.zones.is_quiet", return_value=False):
        p.clock()
        assert str(a.theme.favorite_icons["off", False]) in p.tree.item(
            "us-iowa", "image"
        )
    assert a.rules == []
    a.connection_check("Iowa")
    r.update()
    assert not errors, errors
    a.close()
