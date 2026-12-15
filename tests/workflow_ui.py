"""Exercise user workflows in a temporary profile, with no live recording or firewall writes."""

import sys, tempfile, json
from pathlib import Path
from unittest.mock import patch

sys.path.insert(0, ".")
from pingdiff.app import App, tk
from pingdiff import windowing

with tempfile.TemporaryDirectory() as d:
    r = tk.Tk()
    r.withdraw()
    errors = []
    r.report_callback_exception = lambda t, e, b: errors.append(e)
    a = App(r, d, True)
    path = Path(d) / "cod.exe"
    path.touch()
    a.s.set("game", str(path))
    a.rules = []
    a.go(7)
    p = a.picker
    r.geometry("1100x660+2600+10")
    r.deiconify()
    r.update()
    p.toggle("us-iowa")
    p.country_filter.set("Brazil")
    p.bulk_visible(True)
    p.undo_btn.invoke()
    assert p.edits == {"us-iowa": True}
    p.redo_btn.invoke()
    assert len(p.edits) == 4
    assert "1 hidden" in p.summary.cget("text")
    p.apply()
    r.update()
    dialog = r.grab_current()
    assert dialog
    text = next(w for w in dialog.winfo_children() if isinstance(w, tk.Text)).get(
        "1.0", "end"
    )
    assert "1 outside" in text and "Iowa" in text and "Brazil" in text
    dialog.destroy()
    p.show_pending()
    assert set(p.visible_cities()) == set(p.edits)
    p.clear_filters()
    a.times = {"Chicago": 120, "Iowa": 50, "Santiago": 75}
    p.refresh()
    r.update()
    pos = p.tree.bbox("us-iowa", "ping")
    if not pos:
        p.tree.see("us-iowa")
        r.update()
        pos = p.tree.bbox("us-iowa", "ping")
    p.tree.event_generate("<Button-1>", x=pos[0] + 12, y=15)
    r.update()
    assert a.server_sort == ("ping", False), a.server_sort
    assert p.visible_cities()[0] == "us-iowa"
    p.sort_column("ping")
    assert p.visible_cities()[0] == "us-chicago"
    p.sort_column("ping")
    assert a.server_sort == (None, False)
    a.go(6)
    r.update()
    a.go(7)
    p = a.picker
    p.undo_btn.invoke()
    assert p.edits == {"us-iowa": True}
    p.reset()
    p.history()
    assert p.edits == {"us-iowa": True}
    r.update()
    start = a.layout.size
    with patch.object(windowing, "sizing", return_value=True):
        for i in range(4):
            r.geometry(f"{1150 + i * 15}x710")
            r.update()
            assert a.layout.size == start
    r.after(120, r.quit)
    r.mainloop()
    assert a.layout.size == (1195, 710), a.layout.size
    a.layout.remember()
    assert json.loads(a.s.get("window_position"))[:2] == [1195, 710]
    assert not errors, errors
    a.close()
