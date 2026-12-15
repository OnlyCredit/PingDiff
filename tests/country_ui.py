"""Drive the user interface with a fake Windows writer and a temporary profile."""

import sys, tempfile
from pathlib import Path
from unittest.mock import patch

sys.path.insert(0, ".")
from pingdiff.app import App, tk, fw

with tempfile.TemporaryDirectory() as folder:
    r = tk.Tk()
    errors = []
    r.report_callback_exception = lambda t, e, b: errors.append(e)
    a = App(r, folder, True)
    r.geometry("1100x660+20000+20000")
    path = Path(folder) / "cod.exe"
    path.touch()
    a.s.set("game", str(path))
    a.rules = []
    a.is_admin = True
    a.go(7)
    p = a.picker

    def wait(ms):
        r.after(ms, r.quit)
        r.mainloop()
        if errors:
            raise errors[0]

    def click(row, col):
        p.tree.see(row)
        r.update()
        x, y, w, h = p.tree.bbox(row, col)
        p.tree.event_generate("<Button-1>", x=x + w // 2, y=y + h // 2)
        r.update()

    wait(200)
    p.fold_all()
    click("@BR", "#0")
    assert p.tree.item("@BR", "open")
    click("@BR", "ping")
    assert set(p.edits) == set(p.countries["BR"])
    click("@BR", "ping")
    assert not p.edits
    click("@BR", "status")
    assert set(p.city) - set(p.edits) == set(p.countries["BR"])
    p.toggle_map()
    click("@CA", "status")
    assert set(p.city) - set(p.edits) == set(p.countries["CA"])
    p.q.set("Iowa")
    assert p.visible_cities() == ("us-iowa",)
    p.q.set("Brazil")
    assert set(p.visible_cities()) == set(p.countries["BR"])
    p.q.set("")
    p.grouped.set(False)
    p.grouping()
    assert len(p.tree.get_children()) == len(p.city)
    p.reset()
    p.country("CL")
    wait(350)
    assert p.cache
    proposed = p.cache[3][0]

    def descendants(w):
        for item in w.winfo_children():
            yield item
            yield from descendants(item)

    with (
        patch.object(fw, "apply", return_value="Simulated") as write,
        patch.object(fw, "current", return_value=proposed),
    ):
        p.apply()
        wait(80)
        next(
            b
            for b in descendants(r)
            if b.winfo_class() == "TButton" and "outside a match" in b.cget("text")
        ).invoke()
        wait(800)
        assert (
            write.call_count == 1
            and a.last_apply.startswith("Applied in")
            and not p.edits
        )
    print(len(p.countries), "groups, verified timer", a.last_apply)
    a.close()
