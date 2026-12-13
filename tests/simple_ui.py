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
    a.go(2)
    with patch.object(
        fw,
        "tcp",
        side_effect=lambda h, n: [2, 3, 4] if HOSTS[h] == "Chicago" else [5, 6, 7],
    ):
        button("Test All Cities")

        def poll():
            if a.busy:
                root.after(50, poll)
            else:
                root.quit()

        root.after(50, poll)
        root.after(5000, root.quit)
        root.mainloop()
    assert a.ping_grid.data[0][:2] == ("Chicago", "3.0 ms")
    assert len(a.s.rows("select * from mp")) == 32
    button("Show in server list")
    assert a.picker.tree.get_children() == ("us-chicago",)
    if errors:
        raise errors[0]
    a.close()
