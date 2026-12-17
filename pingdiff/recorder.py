"""Records the servers that the game contacts, including the connections that are BLOCKED.

It uses the Windows connection log (Security events 5156 = allowed, 5157 = blocked) of the
audit subcategory "Filtering Platform Connection". It never touches the game process.

Differences from the original recorder:
- Blocked connections (5157) are recorded too, so you see which locations the game TRIES.
- All new events are read on each poll (no fixed batch size), so bursts are not lost.
- Any program in the game folder counts, not only cod.exe.
- The recording is saved to disk every few seconds, so a crash does not lose it.
- The audit policy backup is kept on disk and available for recovery in Settings after a crash.
"""

from __future__ import annotations

import csv
import ipaddress
import json
import os
import subprocess
import threading
import time
import xml.etree.ElementTree as ET
from datetime import datetime

SUBCATEGORY = "{0CCE9226-69AE-11D9-BED3-505054503030}"
NO_WINDOW = 0x08000000
NS = "{http://schemas.microsoft.com/win/2004/08/events/event}"
PROTO = {"6": "tcp", "17": "udp", "1": "icmp"}


def _run(args: list[str], timeout: int = 60) -> subprocess.CompletedProcess:
    return subprocess.run(
        [
            os.path.join(os.environ["SystemRoot"], "System32", args[0] + ".exe"),
            *args[1:],
        ],
        capture_output=True,
        text=True,
        timeout=timeout,
        creationflags=NO_WINDOW,
        errors="replace",
    )


def normalize_flags(value):
    # POLICY_AUDIT_EVENT_NONE is 4. Store only the success and failure bits.
    if value not in (0, 1, 2, 3, 4):
        raise ValueError("Unknown Windows audit flags")
    return 0 if value == 4 else value


def native_flags():
    import ctypes as ct
    from uuid import UUID

    class Guid(ct.Structure):
        _fields_ = [("data", ct.c_uint32 * 4)]

    class Policy(ct.Structure):
        _fields_ = [("subcategory", Guid), ("flags", ct.c_uint32), ("category", Guid)]

    api = ct.WinDLL("advapi32.dll", use_last_error=True)
    query = api.AuditQuerySystemPolicy
    query.argtypes = [ct.POINTER(Guid), ct.c_uint32, ct.POINTER(ct.POINTER(Policy))]
    query.restype = ct.c_ubyte
    free = api.AuditFree
    free.argtypes = [ct.c_void_p]
    free.restype = None
    guid = Guid.from_buffer_copy(UUID(SUBCATEGORY).bytes_le)
    policy = ct.POINTER(Policy)()
    if not query(ct.byref(guid), 1, ct.byref(policy)):
        raise ct.WinError(ct.get_last_error())
    try:
        if bytes(policy.contents.subcategory) != bytes(guid):
            raise ValueError("Unexpected policy subcategory")
        return normalize_flags(policy.contents.flags)
    finally:
        free(policy)


def report_flags(text):
    wanted = SUBCATEGORY.strip("{}").casefold()
    for row in csv.reader(text.replace(chr(0), "").splitlines()):
        if any(cell.strip().strip("{}").casefold() == wanted for cell in row):
            value = next((cell.strip() for cell in reversed(row) if cell.strip()), "")
            if value in ("0", "1", "2", "3", "4"):
                return normalize_flags(int(value))
    raise ValueError("Unrecognized connection audit report")


def read_flags():
    try:
        return native_flags()
    except (AttributeError, OSError, ValueError) as exc:
        code = getattr(exc, "winerror", None)
        if code in (5, 1314):
            raise PermissionError(
                f"Windows denied access to connection auditing (error {code}). Start Live needs administrator rights and permission to read audit policy. No settings changed."
            ) from exc
    r = _run(["auditpol", "/get", f"/subcategory:{SUBCATEGORY}", "/r"])
    if r.returncode:
        raise RuntimeError(
            f"Windows could not read connection auditing (auditpol error {r.returncode}). No settings changed. "
            + r.stderr.strip()[:180]
        )
    try:
        return report_flags(r.stdout)
    except ValueError as exc:
        raise RuntimeError(
            "Windows returned an unfamiliar audit policy format. Live detection stayed off and no settings changed."
        ) from exc


LIVE_MUTEX = r"Global\OnlyCredit.PingDiff.Live.v1"


def _claim():
    # Handle lifetime, not thread ownership: Stop Live runs on a worker.
    import win32event, win32api
    try:
        handle = win32event.CreateMutex(None, False, LIVE_MUTEX)
    except win32api.error as exc:
        if exc.winerror != 5:
            raise
        raise RuntimeError("Cannot access the Live recording lock. Check for another PingDiff window and run as administrator.") from exc
    if win32api.GetLastError()==183:
        handle.Close()
        raise RuntimeError("Live is running in another PingDiff window. Stop it there first.")
    return handle


def _legacy_check():
    # Older builds have no mutex. Ignore our own one-file launcher and worker.
    import sys
    result=_run(["tasklist","/FI","IMAGENAME eq PingDiff.exe","/FO","CSV","/NH"],timeout=6)
    if result.returncode:
        raise RuntimeError("Could not check for another PingDiff window. Close older copies and retry.")
    own={os.getpid()}
    if getattr(sys,"frozen",False):
        own.add(os.getppid())
    for row in csv.reader(result.stdout.splitlines()):
        if row and row[0].lower()=="pingdiff.exe" and int(row[1]) not in own:
            raise RuntimeError("Close other PingDiff copies before recovering Live.")


def restore_stale(data_dir: str) -> bool:
    handle=_claim()
    try:
        _legacy_check()
        return _restore_saved(data_dir)
    finally:
        handle.Close()


def _restore_saved(data_dir: str) -> bool:
    """Restores the audit policy if an old recording did not stop correctly."""
    backup = os.path.join(data_dir, "connection-audit.txt")
    if not os.path.exists(backup):
        return False
    with open(backup) as f:
        flags = int(f.read())
    if flags not in range(4):
        raise ValueError("Invalid audit flags")
    r = _run(
        [
            "auditpol",
            "/set",
            f"/subcategory:{SUBCATEGORY}",
            "/success:" + ("enable" if flags & 1 else "disable"),
            "/failure:" + ("enable" if flags & 2 else "disable"),
        ]
    )
    if r.returncode:
        raise RuntimeError("Audit restore failed. Retry as administrator.")
    os.remove(backup)
    return True


def _public(ip: str) -> bool:
    try:
        a = ipaddress.ip_address(ip)
    except ValueError:
        return False
    return not (
        a.is_private
        or a.is_loopback
        or a.is_multicast
        or a.is_link_local
        or a.is_unspecified
        or a.is_reserved
        or str(a) == "255.255.255.255"
    )


def parse_events(xml_text: str) -> list[dict]:
    """Parses the output of wevtutil /f:xml /e:Events."""
    if not xml_text.strip():
        return []
    root = ET.fromstring(xml_text)
    out = []
    for ev in root.iter(f"{NS}Event"):
        sysn = ev.find(f"{NS}System")
        rec = int(sysn.findtext(f"{NS}EventRecordID", "0"))
        eid = sysn.findtext(f"{NS}EventID", "")
        data = {d.get("Name"): (d.text or "") for d in ev.iter(f"{NS}Data")}
        out.append(
            {
                "record": rec,
                "id": eid,
                "stamp": sysn.find(f"{NS}TimeCreated").get("SystemTime", "")
                if sysn.find(f"{NS}TimeCreated") is not None
                else "",
                **data,
            }
        )
    return out


class Recorder:
    def __init__(
        self,
        data_dir: str,
        exe_names: set[str],
        folder_hint: str,
        lookup,
        on_change=None,
    ):
        self.data_dir = data_dir
        self.exe_names = {e.lower() for e in exe_names}
        self.folder_hint = folder_hint.lower()
        self.lookup = lookup
        self.on_change = on_change
        self.servers: dict[tuple[str, str], dict] = {}
        self._lock = threading.Lock()
        self.error = ""
        self._stop = threading.Event()
        self._thread: threading.Thread | None = None
        self._last = 0
        self.started = None
        self.owns_backup = False
        self._session = None
        self.path = ""

    # ---- audit policy ----
    def _enable_audit(self) -> None:
        os.makedirs(self.data_dir, exist_ok=True)
        backup = os.path.join(self.data_dir, "connection-audit.txt")
        flags = read_flags()
        if os.path.exists(backup):
            _legacy_check()
            with open(backup) as f:
                saved=f.read().strip()
            if saved not in ("0","1","2","3"):
                raise ValueError("Invalid saved audit settings. Live stayed off.")
            if flags==3:
                # Reuse the original backup until Stop Live, with no policy toggle.
                self.owns_backup=True
                return
            if flags!=int(saved):
                raise RuntimeError("Windows audit settings changed since the interruption. Review Settings before restoring.")
            os.remove(backup)
        if flags == 3:
            return
        with open(backup, "x") as f:
            f.write(str(flags))
        self.owns_backup = True
        r = _run(
            [
                "auditpol",
                "/set",
                f"/subcategory:{SUBCATEGORY}",
                "/success:enable",
                "/failure:enable",
            ]
        )
        if r.returncode != 0:
            raise RuntimeError(
                f"Windows could not enable connection auditing (error {r.returncode}). "
                + r.stderr.strip()[:180]
            )

    def _restore_audit(self) -> None:
        if self.owns_backup:
            _restore_saved(self.data_dir)
            self.owns_backup = False

    # ---- event log ----
    def _latest_record(self) -> int:
        r = _run(
            ["wevtutil", "qe", "Security", "/c:1", "/rd:true", "/f:xml", "/e:Events"]
        )
        if r.returncode != 0:
            raise RuntimeError("Cannot read the Security log: " + r.stderr.strip())
        evs = parse_events(r.stdout)
        return evs[0]["record"] if evs else 0

    def _poll(self) -> None:
        while True:
            q = f"*[System[(EventID=5156 or EventID=5157) and EventRecordID>{self._last}]]"
            r = _run(
                [
                    "wevtutil",
                    "qe",
                    "Security",
                    f"/q:{q}",
                    "/c:5000",
                    "/f:xml",
                    "/e:Events",
                ]
            )
            if r.returncode != 0:
                raise RuntimeError(r.stderr.strip() or "wevtutil failed")
            evs = parse_events(r.stdout)
            with self._lock:
                self._ingest(evs)
            if len(evs) < 5000:
                return

    def _matches(self, app: str) -> bool:
        app = app.lower()
        if os.path.basename(app) in self.exe_names:
            return True
        return bool(self.folder_hint) and self.folder_hint in app

    def _ingest(self, events):
        """Advance the cursor and counters only after the entire batch commits."""
        before = {}
        batch = [] if hasattr(self.lookup, "record_events") else None
        latest = self._last
        try:
            for event in events:
                latest = max(latest, event["record"])
                self._add(event, batch, before)
            if batch:
                self.lookup.record_events(batch)
        except Exception:
            for key, old in before.items():
                if old is None:
                    self.servers.pop(key, None)
                else:
                    self.servers[key] = old
            raise
        self._last = latest

    def _add(self, e: dict, batch=None, before=None) -> None:
        if not self._matches(e.get("Application", "")):
            return
        side = "Source" if e.get("Direction") == "%%14592" else "Dest"
        ip = e.get(side + "Address", "")
        if not _public(ip):
            return
        if not ip:
            return
        proto = PROTO.get(e.get("Protocol", ""), e.get("Protocol", "?"))
        key = (ip, proto)
        now = datetime.now().strftime("%H:%M:%S")
        s = self.servers.get(key)
        if before is not None and key not in before:
            before[key] = dict(s, ports=s["ports"].copy()) if s is not None else None
        if s is None:
            s = self.servers[key] = {
                "ip": ip,
                "proto": proto,
                "ports": [],
                "allowed": 0,
                "blocked": 0,
                "location": self.lookup.find(ip) if self.lookup else "",
                "program": os.path.basename(e.get("Application", "")),
                "first": now,
                "last": now,
            }
        port = e.get(side + "Port", "")
        if hasattr(self.lookup, "event"):
            loc = s["location"]
            stamp = (
                datetime.fromisoformat(e["stamp"].replace("Z", "+00:00"))
                .astimezone()
                .strftime("%Y-%m-%d %H:%M:%S")
                if e.get("stamp")
                else datetime.now().isoformat(" ", timespec="seconds")
            )
            write = self.lookup.event if batch is None else batch.append
            write(
                (
                    stamp,
                    ip,
                    port,
                    proto,
                    "Blocked" if e["id"] == "5157" else "Allowed",
                    os.path.basename(e["Application"]),
                    loc,
                    "Possible auth / matchmaking"
                    if "demonware:auth" in loc
                    else "Unknown",
                )
            )
        if port and port not in s["ports"] and len(s["ports"]) < 20:
            s["ports"].append(port)
        s["blocked" if e["id"] == "5157" else "allowed"] += 1
        s["last"] = now

    # ---- control ----
    def start(self) -> None:
        self._session=_claim()
        try:
            self._start()
        except BaseException:
            try:
                self._restore_audit()
            finally:
                self._session.Close()
                self._session=None
            raise

    def _start(self) -> None:
        self._last = self._latest_record()
        self._enable_audit()
        with self._lock:
            self.servers.clear()
        self.started = datetime.now()
        os.makedirs(os.path.join(self.data_dir, "recordings"), exist_ok=True)
        self.path = os.path.join(
            self.data_dir,
            "recordings",
            self.started.strftime("recording-%Y%m%d-%H%M%S"),
        )
        self._stop.clear()
        self._thread = threading.Thread(target=self._loop, daemon=True)
        self._thread.start()

    def _loop(self) -> None:
        last_save = 0.0
        while not self._stop.is_set():
            try:
                self._poll()
                self.error = ""
            except Exception as ex:  # keep recording; show the problem in the window
                self.error = str(ex)[:300]
            if self.on_change:
                self.on_change()
            if time.time() - last_save > 5:
                try:
                    self.save()
                except OSError as exc:
                    self.error = str(exc)
                last_save = time.time()
            self._stop.wait(2.0)

    def stop(self) -> str:
        self._stop.set()
        if self._thread:
            self._thread.join(timeout=65)
            if self._thread.is_alive():
                raise RuntimeError(
                    "Still finishing the event query. Retry Stop shortly."
                )
        try:
            self._poll()  # read the last events
        except Exception:
            pass
        self._restore_audit()
        self.save()
        if self._session is not None:
            self._session.Close()
            self._session=None
        return self.path

    @property
    def running(self) -> bool:
        return bool(self._thread and self._thread.is_alive())

    def rows(self) -> list[dict]:
        with self._lock:
            items = [dict(v, ports=list(v["ports"])) for v in self.servers.values()]
        return sorted(
            items, key=lambda s: (s["location"] == "", s["location"], s["ip"])
        )

    def save(self) -> None:
        if not self.path:
            return
        rows = self.rows()
        with open(self.path + ".json", "w", encoding="utf-8") as f:
            json.dump(
                {
                    "started": self.started.isoformat() if self.started else None,
                    "saved": datetime.now().isoformat(),
                    "servers": rows,
                },
                f,
                indent=1,
            )
        with open(self.path + ".csv", "w", newline="", encoding="utf-8") as f:
            w = csv.writer(f)
            w.writerow(
                [
                    "ip",
                    "proto",
                    "ports",
                    "allowed",
                    "blocked",
                    "location",
                    "program",
                    "first",
                    "last",
                ]
            )
            for s in rows:
                w.writerow(
                    [
                        s["ip"],
                        s["proto"],
                        " ".join(s["ports"]),
                        s["allowed"],
                        s["blocked"],
                        s["location"] or "unknown",
                        s["program"],
                        s["first"],
                        s["last"],
                    ]
                )
