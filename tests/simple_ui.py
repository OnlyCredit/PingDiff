import sys, tempfile

sys.path.insert(0, ".")
from pingdiff.app import *
from unittest.mock import patch


def widgets(w):
    for child in w.winfo_children():
        yield child
        yield from widgets(child)


def button(name):
    next(
        x for x in widgets(a.page) if isinstance(x, t.Button) and name == x.cget("text")
    ).invoke()


with tempfile.TemporaryDirectory() as d:
    root = tk.Tk()
    root.withdraw()
    errors = []
    root.report_callback_exception = lambda t, e, b: errors.append(e)
    a = App(root, d, True)
    button("Block All")
    assert len(a.location_edits) == 121
    button("Unblock All")
    assert not a.location_edits
    a.rules = [
        dict(
            action="Block",
            enabled="True",
            program="cod.exe",
            ips=list(a.picker.ips["Chicago", "US"]),
        )
    ]
    a.picker.path = "cod.exe"
    a.picker.sync()
    button("Unblock All")
    assert a.location_edits["us-chicago"] == False
    a.go(1)
    q, players = [x for x in widgets(a.page) if isinstance(x, t.Entry)]
    q.insert(0, "Chicago")
    players.insert(0, "2")
    button("Save lobby")
    assert a.quiet_grid.data[0][4] == "100%"
    button("X01")
    assert not a.s.rank()
    assert all(x[2] == 0 for x in a.quiet_grid.data)
    button("Hajin")
    assert a.quiet_grid.data[0][4] == "100%"
    a.go(7)
    with patch.object(
        fw,
        "tcp",
        side_effect=lambda h, n: [2, 3, 4] if HOSTS[h] == "Chicago" else [5, 6, 7],
    ):
        button("Test Ping")

        def poll():
            if a.busy:
                root.after(50, poll)
            else:
                root.quit()

        root.after(50, poll)
        root.after(5000, root.quit)
        root.mainloop()
    assert a.buttons[2] is None
    assert a.picker.tree.get_children()[0] == "us-chicago"
    assert a.picker.tree.set("us-chicago", "ping") == "3.0 ms"
    assert len(a.s.rows("select * from mp")) == len(HOSTS)
    a.picker.reset()
    with patch.object(msg, "askokcancel", return_value=False):
        button("Keep fastest 3")
    assert not a.location_edits
    with patch.object(msg, "askokcancel", return_value=True):
        button("Keep fastest 3")
    assert sum(a.location_edits.values()) == len(HOSTS) - 3
    assert not a.location_edits.get("us-chicago")
    assert a.location_edits["us-virginia"]
    assert "co-bogota" not in a.location_edits
    from types import SimpleNamespace

    a.rec = SimpleNamespace(running=True, error="")
    a.go(7)
    assert "Listening" in a.live_text()
    a.s.event(
        (now(), "192.0.2.8", "443", "tcp", "Allowed", "cod.exe", "Test City", "Unknown")
    )
    a.picker.update_live()
    assert "Test City" in a.picker.live.cget("text")
    a.rec = None
    if errors:
        raise errors[0]
    a.close()
