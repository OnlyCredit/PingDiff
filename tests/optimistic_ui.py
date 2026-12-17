"""Confirm optimistic state and reconciliation without touching Windows rules."""
import sys, tempfile, threading, time
from pathlib import Path
from unittest.mock import patch
sys.path.insert(0,'.')
from pingdiff.app import App, tk, t, fw

def widgets(parent):
    for child in parent.winfo_children():
        yield child
        yield from widgets(child)

with tempfile.TemporaryDirectory(ignore_cleanup_errors=True) as d:
    root=tk.Tk()
    root.withdraw()
    a=App(root,d,True)
    errors=[]
    root.report_callback_exception=lambda typ,err,tb:errors.append(err)
    path=Path(d)/"cod.exe"
    path.touch()
    a.s.set("game",str(path))
    a.is_admin=True
    a.rules=[]
    a.go(7)
    p=a.picker
    key="us-iowa"
    def wait_for(done):
        end=time.monotonic()+6
        def check():
            if done() or time.monotonic()>end:
                root.quit()
            else:
                root.after(10,check)
        root.after(10,check)
        root.mainloop()
        assert done(),errors
    def commit():
        p.apply()
        root.update()
        b=next(w for w in widgets(root.grab_current()) if isinstance(w,t.Button) and "Apply" in w.cget("text"))
        b.invoke()
        assert a.inflight and p.apply_btn.instate(["disabled"]), errors

    p.toggle(key)
    expected=p.plan()[0]
    gate=threading.Event()
    with patch.object(fw,"apply",side_effect=lambda *args: gate.wait(4) and "Mock"),patch.object(fw,"current",return_value=expected):
        commit()
        assert p.tree.set(key,"status")=="Blocking…"
        assert p.tree.set("us-chicago","status")=="Open"
        p.toggle("us-chicago")
        gate.set()
        wait_for(lambda:a.inflight is None)
        assert p.edits=={"us-chicago":True} and p.tree.set(key,"status")=="Blocked"
        assert a.last_apply and not errors,errors
    p.reset()
    p.toggle(key)
    with patch.object(fw,"apply",side_effect=RuntimeError("simulated failure")),patch.object(fw,"current",return_value=expected):
        commit()
        assert p.tree.set(key,"status")=="Opening…"
        wait_for(lambda:a.inflight is None)
        assert p.current[key]=="on" and p.edits=={key:False} and not a.last_apply
        assert len(errors)==1 and str(errors.pop())=="simulated failure",errors
    with patch.object(fw,"apply",return_value="Mock"),patch.object(fw,"current",return_value=expected):
        commit()
        wait_for(lambda:a.inflight is None)
        assert "Could not verify" in a.status.cget("text") and p.edits=={key:False}
    p.reset()
    a.rules=[]
    p.sync()
    p.toggle("fr-paris")
    partial,details=p.plan()
    assert "Excluded" in details
    with patch.object(fw,"apply",return_value="Mock"),patch.object(fw,"current",return_value=partial):
        commit()
        wait_for(lambda:a.inflight is None)
        assert not p.edits and p.current["fr-paris"]=="part"
        assert p.current["de-frankfurt"]=="off"
    a.rules=[]
    p.sync()
    a.times={"Santiago":151,"Sao Paulo":149,"Bogota":120,"Iowa":45}
    p.country("CL", only=True)
    assert "Open Bogota" in p.note.cget("text")
    assert p.backup_key=="co-bogota"
    before=p.edits.copy()
    p.add_backup()
    assert "co-bogota" not in p.edits and "cl-santiago" not in p.edits
    assert p.backup_key is None and not a.rules
    p.history()
    assert p.edits==before
    assert not errors,errors
    a.close()
