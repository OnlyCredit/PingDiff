"""User-marked COD connection attempts. No firewall writes or game access."""

from concurrent.futures import ThreadPoolExecutor
import ipaddress, json, socket, statistics, logging
from . import firewall as fw, probes
from .store import HOSTS


def probe(host):
    try:
        test = probes.echo if host in probes.ECHO else fw.tcp
        times = [v for v in test(host, 3) if v >= 0]
        return (
            (round(statistics.mean(times), 1), f"{len(times)}/3")
            if times
            else (None, "No reply")
        )
    except socket.gaierror:
        return None, "DNS error"
    except OSError:
        return None, "Network error"


def check(city, ranges, path, events):
    target = next((h for h, n in HOSTS.items() if n == city), None)
    result = dict(
        city=city,
        target=target,
        networks=len(ranges),
        matched=None,
        blocked_ranges=None,
        blocked=sum(e[4] == "Blocked" for e in events),
        allowed=sum(e[4] == "Allowed" for e in events),
        other_paths=0,
    )
    with ThreadPoolExecutor(max_workers=3) as pool:
        p = pool.submit(probe, target) if target else None
        support = pool.submit(probe, "support.activision.com")
        control = pool.submit(probe, "www.microsoft.com")
        try:
            rules = fw.current()
            blocks = [
                r for r in rules if r["enabled"] == "True" and r["action"] == "Block"
            ]
            relevant = [
                r for r in blocks if r["program"].lower() in ("any", path.lower())
            ]
            result["other_paths"] = len(blocks) - len(relevant)
            if path:
                prefixes = set()
                for rule in relevant:
                    prefixes.update(ipaddress.ip_network(x, False) for x in rule["ips"])

                def overlaps(ip):
                    n = ipaddress.ip_network(ip, False)
                    while True:
                        if n in prefixes:
                            return True
                        if not n.prefixlen:
                            return False
                        n = n.supernet()

                result["blocked_ranges"] = sum(
                    ipaddress.ip_network(x, False) in prefixes for x in ranges
                )
                result["matched"] = sum(
                    overlaps(e[1])
                    for e in events
                    if e[4] == "Blocked" and e[3].lower() == "udp"
                )
            else:
                result["rules_error"] = "Choose cod.exe in Settings to compare rules."
        except Exception:
            logging.exception("Attempt rule snapshot unavailable")
            result["rules_error"] = "Rule snapshot unavailable."
        result["ping"], result["response"] = p.result() if p else (None, "No test host")
        result["support"] = support.result()[1]
        result["control"] = control.result()[1]
    return result


def save(store, stamp, outcome, city, game_ping, limit, live, data):
    with store.db:
        store.db.execute(
            "insert into attempts(stamp,outcome,city,game_ping,search_limit,live,details) values(?,?,?,?,?,?,?)",
            (stamp, outcome, city, game_ping, limit, live, json.dumps(data)),
        )


def history(store):
    return [
        (*r[:-1], json.loads(r[-1]))
        for r in store.rows(
            "select stamp,outcome,city,game_ping,search_limit,live,details from attempts order by rowid desc"
        )
    ]


def ms(value):
    return "—" if value is None else f"{value:g} ms"


def describe(row, rows):
    stamp, outcome, city, ping, limit, live, d = row
    lines = [
        f"{city}    •    {outcome}    •    {stamp}",
        f"COD latency   {ms(ping)}     /     Search ceiling   {ms(limit)}",
        f"Provider ping   {ms(d['ping'])}   ({d['response']})     /     {d['networks']} catalog ranges",
        f"Website TCP replies    •    Activision Support {d['support']}    /    Microsoft {d['control']}",
    ]
    if d.get("rules_error"):
        lines.append(d["rules_error"])
    else:
        lines.append(
            f"Exact PingDiff blocks for this location   {d['blocked_ranges']} of {d['networks']} ranges"
        )
    if live != "On":
        lines.append(
            "Live detection " + live.lower() + ". The event history may be incomplete."
        )
    lines.append(
        f"Prior 2 minutes of recorded cod.exe UDP events    •    {d['allowed']} allowed    /    {d['blocked']} blocked"
    )
    if d["matched"] is not None:
        lines.append(
            f"{d['matched']} blocked UDP events overlap saved PingDiff blocks across all cities."
        )
    if d["networks"] and d["blocked_ranges"] == d["networks"]:
        lines.append(
            "All listed ranges here have a matching block. Check Servers between games."
        )
    elif d["matched"]:
        lines.append(
            "Some blocked traffic matches your rules. Windows does not identify the cause here."
        )
    elif d["support"] not in ("1/3", "2/3", "3/3") and d["control"] not in (
        "1/3",
        "2/3",
        "3/3",
    ):
        lines.append(
            "Both web checks failed. Check your network or DNS before assuming a COD outage."
        )
    else:
        lines.append(
            "Cause undetermined. Web replies cannot verify game server availability."
        )
    same = [x for x in rows if x[2] == city]
    lines.append(
        f"{city} reports    •    {sum(x[1] == 'Connected' for x in same)} connected    /    {sum(x[1] == 'COD error' for x in same)} failed"
    )
    for label, get in [
        ("COD latency", lambda x: x[3]),
        ("Provider ping", lambda x: x[6]["ping"]),
    ]:
        groups = [
            [get(x) for x in same if x[1] == out and get(x) != None]
            for out in ("Connected", "COD error")
        ]
        if all(groups):
            lines.append(
                label
                + " median    •    "
                + "   /   ".join(
                    f"{ms(statistics.median(g))} {name} ({len(g)})"
                    for g, name in zip(groups, ("connected", "failed"))
                )
            )
    return "\n".join(lines)
