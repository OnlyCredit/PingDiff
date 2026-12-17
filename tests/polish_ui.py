"""Offline checks for favorite switches, map transitions and read recovery."""
import sys, tempfile
from unittest.mock import patch
sys.path.insert(0, ".")
from pingdiff.app import tk, App, fw
from pingdiff.globe import PLACES, geography, overview

with tempfile.TemporaryDirectory(ignore_cleanup_errors=True) as d:
    root = tk.Tk()
    root.withdraw()
    a = App(root,d,True)
    errors = []
    root.report_callback_exception = lambda t,e,b: errors.append(e)
    def pause(ms):
        root.after(ms,root.quit)
        root.mainloop()
        assert not errors,errors
    with patch.object(fw,"current",side_effect=[TimeoutError(),[]]) as read:
        a.refresh_rules()
        pause(800)
        assert a.rules == [] and read.call_count == 2
    a.s.set("game",r"C:\Games\cod.exe")
    a.go(7)
    p=a.picker
    p.pin("us-iowa")
    p.quick.winfo_children()[1].invoke()
    assert len(p.edits)==len(p.city)-1 and "us-iowa" not in p.edits and a.rules==[]
    icons=set()
    for ms in (30,75,120,210,None):
        a.times["Iowa"]=ms
        icons.add(str(p.row_icon("us-iowa")))
    assert len(icons)==5
    root.deiconify()
    if not a.show_globe:
        p.toggle_map()
    pause(100)
    g=p.globe
    with patch.object(g,"focus_displayof",return_value=root):
        g.fly_to("cl-santiago")
        pause(65)
        g.fly_to("us-iowa")
        pause(600)
        assert (g.lat,g.lon)==tuple(PLACES["us-iowa"]) and g.spin_job is None
    print("Globe vertices",*[sum(len(line) for _,line in paths) for paths in (geography(),overview())])
    a.close()
