import sys, tempfile

sys.path.insert(0, ".")
from pingdiff.app import *


def widgets(w):
    for child in w.winfo_children():
        yield child
        yield from widgets(child)


def button(name):
    next(
        x for x in widgets(a.page) if isinstance(x, t.Button) and name in x.cget("text")
    ).invoke()


def inputs():
    return [x for x in widgets(a.page) if isinstance(x, (t.Entry, t.Combobox))]


with tempfile.TemporaryDirectory() as d:
    root = tk.Tk()
    root.withdraw()
    errors = []
    root.report_callback_exception = lambda t, e, b: errors.append(e)
    a = App(root, d, True)
    a.go(1,True)
    inputs()[0].set("Chicago")
    inputs()[4].insert(0, "2")
    button("Record observation")
    assert a.s.rank()[0][7] == 100
    a.go(3)
    inputs()[0].insert(0, "il-us-ping.vultr.com")
    button("Search")
    assert len(a.catalog.data) == 1
    a.catalog.w.selection_set("0")
    button("Test IP")
    assert a.active == 2
    button("Run test")

    def poll():
        if a.busy:
            root.after(100, poll)
        else:
            root.quit()

    root.after(50, poll)
    root.after(18000, root.quit)
    root.mainloop()
    if errors:
        raise errors[0]
    rows = a.s.rows("select * from latency")
    print(rows)
    assert rows[0][0] == "Chicago" and rows[0][1] != None
    a.go(0)
    root.update()
    a.close()
