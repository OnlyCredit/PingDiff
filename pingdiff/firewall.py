"""Windows PowerShell bridge. User data travels as JSON, never as script."""

import base64, json, subprocess, ipaddress, os
from pathlib import Path
import logging, re, winreg
from functools import lru_cache
from .store import now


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
    if ($_.FullyQualifiedErrorId -like 'CmdletizationQuery_NotFound_Group,*') {$r=@()} else {throw}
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
foreach($x in $r){$x | Remove-NetFirewallRule}
foreach($x in $d.rules){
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
        return ps(GET, timeout=15)


@lru_cache(maxsize=100000)
def norm(s):
    n = ipaddress.ip_network(s, strict=False)
    if not n.prefixlen:
        raise ValueError("Default routes excluded")
    return str(n.network_address) if n.num_addresses == 1 else str(n)


def plan(old, action, addresses, program):
    ips = sorted(set(map(norm, addresses)))
    if not ips:
        raise ValueError("Choose IP addresses or networks")
    out = []
    for rule in old:
        keep = [ip for ip in rule["ips"] if norm(ip) not in ips]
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


def apply(store, old, new, read=current, write=ps):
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
    with store.db:
        store.db.execute("insert into snapshots values(?,?)", (now(), json.dumps(old)))
    try:
        write(WRITE, dict(rules=new))
    except Exception:
        try:
            write(WRITE, dict(rules=old))
        except Exception as err:
            raise RuntimeError(
                "Rollback failed. Check Firewall and Restore previous. " + str(err)
            ) from err
        raise


def tcp(host, count):
    import socket, time

    target = socket.getaddrinfo(host, 443, type=socket.SOCK_STREAM)[0]
    samples = []
    for i in range(count):
        with socket.socket(*target[:3]) as sock:
            sock.settimeout(2)
            start = time.perf_counter()
            try:
                sock.connect(target[4])
            except OSError:
                samples.append(-1)
            else:
                samples.append(round((time.perf_counter() - start) * 1000, 2))
        time.sleep(0.25)
    return samples
