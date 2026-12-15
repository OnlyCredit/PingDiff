"""Check paging, searching and exporting synthetic events, with no Windows event access."""

import tempfile, sys, json
from pathlib import Path
from unittest.mock import patch

sys.path.insert(0, ".")
from pingdiff.app import App, tk, files

with tempfile.TemporaryDirectory() as d:
    r = tk.Tk()
    r.withdraw()
    errors = []
    r.report_callback_exception = lambda t, e, b: errors.append(e)
    a = App(r, d, True)

    def sample(i):
        return (
            "2026-01-15 11:30:22",
            "192.0.2.3",
            str(i),
            "udp",
            "Allowed",
            "cod.exe",
            "Example" if i % 2 else "Other",
            "Unknown",
        )

    a.s.record_events([sample(i) for i in range(620)])
    a.go(4)
    assert len(a.loggrid.data) == 250 and a.loggrid.data[0][2] == "619"
    a.s.event(sample(620))
    a.log_older.invoke()
    assert a.loggrid.data[0][2] == "369"
    a.log_older.invoke()
    assert len(a.loggrid.data) == 120
    a.log_newer.invoke()
    assert a.loggrid.data[0][2] == "369"
    a.query = "example"
    a.log_pages = [None]
    a.logs()
    assert len(a.loggrid.data) == 250
    dest = Path(d) / "test.json"
    with patch.object(files, "asksaveasfilename", return_value=str(dest)):
        a.loggrid.save(lambda: a.s.connection_rows(a.query))
    assert len(json.loads(dest.read_text())) == 310
    a.go(7)
    r.update()
    assert not errors, errors
    a.close()
