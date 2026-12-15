"""Native Windows Firewall fast path for unique program-scoped UDP blocks."""

import logging
from pathlib import PureWindowsPath


def prepare(rules, create, removed, added):
    # The COM collection addresses rules by display name across all groups.
    # Reject duplicates, unrelated owners, and nonstandard scopes before writing.
    def keyed(rows):
        return {r["name"].casefold(): r for r in rows}

    before, after = keyed(removed), keyed(added)
    if len(before) != len(removed) or len(after) != len(added):
        return None
    for row in removed + added:
        path = PureWindowsPath(row["program"])
        if (
            row["action"] != "Block"
            or row["enabled"] != "True"
            or not path.is_absolute()
            or path.name.lower() != "cod.exe"
            or not row["ips"]
        ):
            return None
    for k in before.keys() & after.keys():
        if any(before[k][key] != after[k][key] for key in ("program", "name")):
            return None
    # One enumeration avoids a full policy lookup per changed name.
    wanted = before.keys() | after.keys()
    matches = {}
    for rule in rules:
        key = rule.Name.casefold()
        if key in wanted:
            if key in matches or key not in before:
                return None
            matches[key] = rule
    if matches.keys() != before.keys():
        return None
    existing = {}
    for k, row in before.items():
        obj = matches[k]
        if (
            obj.Grouping != "PingDiff"
            or obj.Name != row["name"]
            or obj.Direction != 2
            or obj.Protocol != 17
            or obj.Action != 0
            or not obj.Enabled
            or obj.Profiles != 2147483647
            or obj.LocalPorts != "*"
            or obj.RemotePorts != "*"
            or obj.LocalAddresses != "*"
            or (obj.ApplicationName or "").casefold() != row["program"].casefold()
        ):
            return None
        existing[k] = obj
    pending = []
    for k, row in after.items():
        if k in existing:
            continue
        obj = create()
        obj.Name = row["name"]
        obj.Grouping = "PingDiff"
        obj.ApplicationName = row["program"]
        obj.Protocol = 17
        obj.Direction = 2
        obj.Profiles = 2147483647
        obj.Action = 0
        obj.RemoteAddresses = ",".join(row["ips"])
        obj.Enabled = True
        pending.append(obj)

    def commit():
        for obj in pending:
            rules.Add(obj)
        for k in existing.keys() & after.keys():
            existing[k].RemoteAddresses = ",".join(after[k]["ips"])
        for k in existing.keys() - after.keys():
            rules.Remove(before[k]["name"])

    return commit


def apply_native(removed, added):
    try:
        import pythoncom
        from win32com.client import Dispatch

        pythoncom.CoInitialize()
    except Exception:
        return False
    try:
        try:
            rules = Dispatch("HNetCfg.FwPolicy2").Rules
            commit = prepare(rules, lambda: Dispatch("HNetCfg.FwRule"), removed, added)
        except Exception:
            logging.info(
                "Native preparation unavailable. Using NetSecurity.", exc_info=True
            )
            return False
        if commit is None:
            return False
        # Never retry a partially committed operation as a fresh change.
        commit()
        return True
    finally:
        pythoncom.CoUninitialize()
