"""List, optional globe, quick filters, and catalog invalidation."""
import tempfile,sys,sqlite3
from pathlib import Path
sys.path.insert(0,'.')
from pingdiff.app import App,tk

with tempfile.TemporaryDirectory() as d:
    r=tk.Tk()
    errors=[]
    r.report_callback_exception=lambda t,e,b: errors.append(e)
    a=App(r,d,True)
    r.geometry('1100x660+20000+20000')
    r.update()
    first=a.picker.city
    a.go(6)
    a.go(7)
    assert first is a.picker.city
    db=sqlite3.connect(Path(d)/'studio.db')
    with db:
        db.execute("insert into catalog(address,city,country,region,provider,source,status,origin) values('192.0.2.23','Preview','US','','','Demo','Community','test')")
    db.close()
    a.go(7)
    p=a.picker
    assert first is not p.city and ("Preview","US") in p.city.values()
    assert not a.show_globe and not a.group_countries
    p.pin("us-iowa")
    p.toggle("us-chicago")
    p.starred.set(True)
    p.refresh()
    assert p.visible_cities()==("us-iowa",)
    p.map_button.invoke()
    r.update()
    assert p.globe.winfo_ismapped() and len(p.globe.points)==1
    p.grouped.set(True)
    p.grouping()
    assert p.visible_cities()==("us-iowa",)
    p.map_button.invoke()
    p.starred.set(False)
    p.refresh()
    assert p.edits=={"us-chicago":True}
    assert p.tree.exists("@US")
    assert not errors,errors
    a.close()
