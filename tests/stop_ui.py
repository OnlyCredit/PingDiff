"""Exercise real Tk callbacks with a fake recorder. No policy writes."""
import sys, tempfile, threading
from types import SimpleNamespace

sys.path.insert(0, ".")
from pingdiff.app import App, tk

with tempfile.TemporaryDirectory() as folder:
    root = tk.Tk()
    root.withdraw()
    errors = []
    root.report_callback_exception = lambda typ, error, tb: errors.append(error)
    app = App(root, folder, True)
    app.s.set("game", "cod.exe")
    app.rules = []
    gate = threading.Event()
    app.rec = SimpleNamespace(running=True, error="", stop=lambda: gate.wait(2))
    app.go(7)
    app.picker.q.set("Iowa")
    app.picker.toggle("us-iowa")
    assert app.picker.apply_btn.instate(["disabled"])
    app.toggle()
    assert app.stopping and not gate.is_set()
    root.after(30, gate.set)
    root.after(400, root.quit)
    root.mainloop()
    assert not errors and app.rec is None and app.picker.q.get() == "Iowa"
    assert app.picker.apply_btn.instate(["!disabled"])
    app.rules = [dict(action="Block",enabled="True",program="cod.exe",ips=list(app.picker.ips["Iowa","US"]))]
    app.picker.sync()
    assert not app.location_edits

    def fail():
        raise RuntimeError("Simulated stop failure")

    app.rec = SimpleNamespace(stop=fail)
    app.close()
    root.after(300, root.quit)
    root.mainloop()
    assert len(errors) == 1 and str(errors[0]) == "Simulated stop failure"
    assert app.rec and not app.stopping and not app.exit_after_stop
    app.rec.stop = lambda: None
    app.close()
    root.after(2000, root.quit)
    root.mainloop()
    assert not app.rec and len(errors) == 1

