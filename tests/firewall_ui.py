import sys, tempfile, threading
from unittest.mock import patch

sys.path.insert(0, ".")
from pingdiff.app import tk, App, fw

with tempfile.TemporaryDirectory() as d:
    root = tk.Tk()
    root.withdraw()
    errors = []
    root.report_callback_exception = lambda t, e, b: errors.append(e)
    a = App(root, d, True)
    wait = threading.Event()

    def pause(ms):
        root.after(ms, root.quit)
        root.mainloop()
        if errors:
            raise errors[0]

    a.picker.toggle("us-chicago")
    with patch.object(fw, "current", side_effect=lambda: wait.wait(5)):
        a.refresh_rules(100)
        assert a.checking and not a.busy
        a.go(2)
        a.go(7)
        pause(350)
        assert not a.checking and "timed out" in a.rule_message and a.rules is None
        assert a.picker.retry.winfo_manager() == "pack"
    with patch.object(fw, "current", side_effect=PermissionError()):
        a.picker.retry.invoke()
        pause(250)
        assert not a.checking and a.rules is None
        assert (
            "FW-DENIED" in a.rule_error
            and a.picker.copy_error.winfo_manager() == "pack"
        )
    with patch.object(fw, "current", return_value=[]):
        a.picker.retry.invoke()
        pause(250)
        assert not a.checking and a.rules == []
    assert not a.rule_error and not a.picker.copy_error.winfo_manager()
    a.writing = True
    a.rules = None
    a.refresh_rules()
    assert not a.checking
    a.writing = False
    a.rules = []
    wait.set()
    pause(150)
    assert a.rules == [] and a.location_edits == {"us-chicago": True}
    a.close()
    print(
        "Timeout, navigation, denied access, retry, stale result and selection retention passed."
    )
