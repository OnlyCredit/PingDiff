"""Windows PowerShell bridge. User data travels as JSON, never as script."""

import base64, json, subprocess, ipaddress, os
from pathlib import Path
import logging, re, winreg
from functools import lru_cache
from .store import now, is_ping_target


def ps(script, data=None, timeout=120):
    code = (
        "$ProgressPreference='SilentlyContinue'; $ErrorActionPreference='Stop'; [Console]::OutputEncoding=[Text.Encoding]::UTF8; $d=([Console]::In.ReadToEnd() | ConvertFrom-Json); "
        + script
    )
    exe = (
        Path(os.environ["SystemRoot"])
        / "System32/WindowsPowerShell/v1.0/powershell.exe"
    )
    p = subprocess.run(
        [
            str(exe),
            "-NoProfile",
            "-NonInteractive",
            "-EncodedCommand",
            base64.b64encode(code.encode("utf-16le")).decode(),
        ],
        input=json.dumps(data).encode(),
        capture_output=True,
        timeout=timeout,
        creationflags=subprocess.CREATE_NO_WINDOW,
    )
    if p.returncode:
        import re, html

        error = p.stderr.decode("utf8", "replace")
        messages = re.findall(r'<S S="Error">([^<]+)', error)
        raise RuntimeError(
            html.unescape((messages or [error])[0]).replace("_x000D__x000A_", " ")[:600]
        )
    return json.loads(p.stdout.decode("utf-8-sig"))


def ping(host, count):
    return ps(
        """
    $p=New-Object System.Net.NetworkInformation.Ping
    $a=@(for($i=0;$i -lt $d.countSamples;$i++){
        $r=$p.Send([string]$d.hostName,1400)
        if($r.Status -eq 'Success'){[int]$r.RoundtripTime}else{-1}
        Start-Sleep -Milliseconds 250
    })
    ConvertTo-Json -InputObject $a -Compress
    """,
        dict(hostName=host, countSamples=count),
        45,
    )


READ = r"""
try {
$r=@(Get-NetFirewallRule -PolicyStore PersistentStore -Group 'PingDiff' -ErrorAction Stop |
    Where-Object {$_.Group -eq 'PingDiff' -and $_.DisplayName -match '^PingDiff .+ #\d+$'})
} catch {
    if ($_.FullyQualifiedErrorId -in @(
        'CmdletizationQuery_NotFound_RuleGroup,Get-NetFirewallRule',
        'CmdletizationQuery_NotFound_Group,Get-NetFirewallRule'
    )) {$r=@()} else {throw}
}
"""
GET = (
    READ
    + r"""
$a=@(foreach($x in $r){
    $f=$x|Get-NetFirewallPortFilter
    if($x.Direction -ne 'Outbound' -or $f.Protocol -ne 'UDP' -or $f.RemotePort -ne 'Any' -or $f.LocalPort -ne 'Any' -or $x.Profile -ne 'Any'){throw 'Unsupported custom PingDiff rule'}
    [pscustomobject]@{name=$x.DisplayName;program=($x|Get-NetFirewallApplicationFilter).Program;action=[string]$x.Action;enabled=[string]$x.Enabled;ips=@(($x|Get-NetFirewallAddressFilter).RemoteAddress)}
})
ConvertTo-Json -InputObject @($a|Sort-Object name) -Depth 5 -Compress
"""
)
WRITE = (
    READ
    + r"""
$targets=@{}
foreach($name in $d.changed){$targets[[string]$name]=$true}
$updates=@{}
foreach($name in $d.updateNames){$updates[[string]$name]=$true}
$existing=@{}
$delete=@(foreach($x in $r){
    $key=[string]$x.DisplayName
    if($updates.ContainsKey($key)){$existing[$key]=$x}
    elseif($targets.ContainsKey($key)){$x}
})
if($delete.Count){$delete | Remove-NetFirewallRule}
foreach($x in $d.rules){
    $key=[string]$x.name
    if($existing.ContainsKey($key)){
        Set-NetFirewallRule -InputObject $existing[$key] -Action $x.action -Enabled $x.enabled -RemoteAddress ([string[]]$x.ips)
        continue
    }
    New-NetFirewallRule -PolicyStore PersistentStore -DisplayName $x.name -Group PingDiff -Direction Outbound -Protocol UDP -Action $x.action -Program $x.program -Profile Any -Enabled $x.enabled -RemoteAddress ([string[]]$x.ips) | Out-Null
}
'true'
"""
)


RULE_KEY = r"SYSTEM\CurrentControlSet\Services\SharedAccess\Parameters\FirewallPolicy\FirewallRules"


def decode_saved(value):
    """Accept only the simple outbound UDP format written by PingDiff."""
    if "pingdiff" not in value.lower():
        return None
    version, *parts = value.split("|")
    fields = {}
    remote = []
    for part in parts:
        if not part:
            continue
        key, eq, val = part.partition("=")
        if not eq:
            raise ValueError("Unrecognized field")
        if key in ("RA4", "RA6"):
            remote.append(val)
        elif key in fields:
            raise ValueError("Nonstandard rule")
        else:
            fields[key] = val
    name = fields.get("Name", "")
    if fields.get("EmbedCtxt") != "PingDiff" or not re.fullmatch(
        r"PingDiff .+ #\d+", name
    ):
        if (
            name.lower().startswith("pingdiff ")
            or fields.get("EmbedCtxt", "").lower() == "pingdiff"
        ):
            raise ValueError("Check nonstandard group using Windows")
        return None
    if (
        not re.fullmatch(r"v2\.\d+", version)
        or set(fields)
        - {"Name", "App", "EmbedCtxt", "Action", "Protocol", "Active", "Dir"}
        or fields.get("Dir") != "Out"
        or fields.get("Protocol") != "17"
        or fields.get("Action") not in ("Block", "Allow")
        or fields.get("Active") not in ("TRUE", "FALSE")
        or not remote
    ):
        raise ValueError("Unsupported saved rule format")
    return dict(
        name=name,
        program=fields.get("App") or "Any",
        enabled=fields["Active"].title(),
        action=fields["Action"],
        ips=[norm(x) for x in remote],
    )


def saved_rules():
    # Read only. Never edit registry values. Retry through NetSecurity if the snapshot changes.
    with winreg.OpenKey(
        winreg.HKEY_LOCAL_MACHINE, RULE_KEY, 0, winreg.KEY_READ | winreg.KEY_WOW64_64KEY
    ) as key:
        before = winreg.QueryInfoKey(key)
        result = []
        for i in range(before[1]):
            _, value, kind = winreg.EnumValue(key, i)
            if kind != winreg.REG_SZ:
                raise ValueError("Unexpected registry value")
            row = decode_saved(value)
            if row is not None:
                result.append(row)
        if before != winreg.QueryInfoKey(key):
            raise ValueError("Rules changed during read")
    if not result:
        raise ValueError("Confirm empty group using Windows")
    return sorted(result, key=lambda r: r["name"])


def current():
    try:
        return saved_rules()
    except (OSError, ValueError):
        logging.info("Reading rules through NetSecurity instead")
        rows = ps(GET, timeout=15)
        if not isinstance(rows, list):
            raise ValueError("Invalid firewall response")
        for row in rows:
            if (
                not isinstance(row, dict)
                or not all(
                    isinstance(row.get(k), str) and row[k] for k in ("name", "program")
                )
                or row.get("enabled") not in ("True", "False")
                or row.get("action") not in ("Block", "Allow")
                or not isinstance(row.get("ips"), list)
                or not row["ips"]
            ):
                raise ValueError("Invalid firewall rule")
            for ip in row["ips"]:
                if not isinstance(ip, str):
                    raise ValueError("Invalid firewall address")
                norm(ip)
        return rows


def read_error(error, admin):
    import sys
    from . import __version__

    if isinstance(error, (TimeoutError, subprocess.TimeoutExpired)):
        code, message = "TIMEOUT", "Firewall read timed out. Retry."
    elif isinstance(error, PermissionError) or "access is denied" in str(error).lower():
        code, message = (
            "DENIED",
            "Firewall access denied." if admin else "Retry as administrator.",
        )
    elif isinstance(error, FileNotFoundError):
        code, message = "MISSING", "Windows PowerShell unavailable."
    elif isinstance(error, ValueError) or "Unsupported custom" in str(error):
        code, message = "FORMAT", "Unsupported firewall data."
    else:
        code, message = "READ", "Firewall unavailable. Retry."
    detail = (
        f"PingDiff {__version__} | FW-{code} | Windows build {sys.getwindowsversion().build}"
        f" | Admin {bool(admin)} | {type(error).__name__}"
    )
    return message, detail


@lru_cache(maxsize=100000)
def norm(s):
    n = ipaddress.ip_network(s, strict=False)
    if not n.prefixlen:
        raise ValueError("Default routes excluded")
    return str(n.network_address) if n.num_addresses == 1 else str(n)


def plan(old, action, addresses, program):
    selected = {norm(ip) for ip in addresses if not is_ping_target(ip)}
    ips = sorted(selected)
    if not ips:
        raise ValueError("Choose IP addresses or networks")
    out = []
    for rule in old:
        keep = [ip for ip in rule["ips"] if norm(ip) not in selected]
        if keep:
            out.append(dict(rule, ips=keep))
    i = 1
    for start in range(0, len(ips), 500):
        while any(x["name"] == f"PingDiff Studio #{i}" for x in out):
            i += 1
        out.append(
            dict(
                name=f"PingDiff Studio #{i}",
                program=program,
                action=action,
                enabled="True",
                ips=ips[start : start + 500],
            )
        )
    return out


def same_rules(actual, expected):
    """Verify every rule, preserving duplicate counts and ignoring Windows ordering."""
    def signature(rules):
        return sorted(
            (
                r["name"].casefold(),
                r["program"].casefold(),
                r["action"],
                r["enabled"],
                tuple(sorted(map(norm, r["ips"]))),
            )
            for r in rules
        )

    return signature(actual) == signature(expected)


def changes(old, new):
    """Group by display name because Windows can store duplicates under one name."""
    from collections import Counter, defaultdict

    def index(rows):
        groups = defaultdict(list)
        for row in rows:
            name = row["name"]
            if not re.fullmatch(r"PingDiff .+ #\d+", name, re.I):
                raise ValueError("Unexpected managed rule name")
            groups[name.lower()].append(row)
        return groups

    def signatures(group):
        return Counter(
            (r["name"], r["program"], r["action"], r["enabled"],
             tuple(sorted(map(norm, r["ips"])))) for r in group
        )

    before, after = index(old), index(new)
    changed = set(before) ^ set(after)
    for key in before.keys() & after.keys():
        a, b = before[key], after[key]
        if a != b and signatures(a) != signatures(b):
            changed.add(key)
    return tuple(
        [r for r in rows if r["name"].lower() in changed] for rows in (old, new)
    )


def update_names(removed, added):
    """Only edit a unique, same-program rule in place."""
    from collections import Counter

    before = Counter(r["name"].lower() for r in removed)
    after = Counter(r["name"].lower() for r in added)
    programs = {r["name"]: r["program"] for r in removed}
    return [
        r["name"]
        for r in added
        if before[r["name"].lower()] == after[r["name"].lower()] == 1
        and programs.get(r["name"]) == r["program"]
    ]


def apply(store, old, new, read=current, write=None):
    for x in old + new:
        if (
            not x["ips"]
            or x["action"] not in ("Allow", "Block")
            or x["enabled"] not in ("True", "False")
        ):
            raise ValueError("Invalid firewall snapshot")
        for ip in x["ips"]:
            norm(ip)
    if read() != old:
        raise RuntimeError("Rules changed. Refresh and preview again.")
    removed, added = changes(old, new)
    if not removed and not added:
        return
    names = sorted({r["name"] for r in removed + added})
    updates = update_names(removed, added)
    with store.db:
        store.db.execute("insert into snapshots values(?,?)", (now(), json.dumps(old)))
    use_native = write is None
    if use_native:
        from .native import apply_native

        write = ps
    try:
        if use_native and apply_native(removed, added):
            return "Native"
        write(WRITE, dict(changed=names, updateNames=updates, rules=added))
        return "PowerShell"
    except Exception:
        try:
            write(WRITE, dict(changed=names, updateNames=updates, rules=removed))
        except Exception as err:
            raise RuntimeError(
                "Rollback failed. Check Firewall and Restore previous. " + str(err)
            ) from err
        raise


def tcp(host, count):
    import socket, time

    try:
        answers = socket.getaddrinfo(host, 443, type=socket.SOCK_STREAM)
    except socket.gaierror as exc:
        if exc.errno != socket.EAI_AGAIN:
            raise
        time.sleep(.15)
        answers = socket.getaddrinfo(host, 443, type=socket.SOCK_STREAM)
    # Prefer one address per family first. Rotate through other DNS answers
    # after a miss, keeping at most two connect attempts per sample.
    first, backups, seen = {}, [], set()
    for target in answers:
        if target[4] in seen:
            continue
        seen.add(target[4])
        if target[0] in first:
            backups.append(target)
        else:
            first[target[0]] = target
    targets = list(first.values()) + backups
    samples = []
    for sample in range(count):
        if sample:
            time.sleep(0.075)
        for target in targets[:2]:
            try:
                with socket.socket(*target[:3]) as sock:
                    sock.settimeout(2)
                    start = time.perf_counter()
                    sock.connect(target[4])
                    elapsed = time.perf_counter() - start
            except OSError:
                continue
            samples.append(round(elapsed * 1000, 2))
            targets = [target] + [t for t in targets if t != target]
            break
        else:
            samples.append(-1)
            targets = targets[2:] + targets[:2]
    return samples
