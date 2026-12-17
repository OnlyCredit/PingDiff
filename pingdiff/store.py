import csv, json, sqlite3, ipaddress, statistics
from pathlib import Path
from datetime import datetime
from . import regions, probes

SEED = Path(__file__).resolve().parents[1] / "data" / "pik_seed_catalog.json"
FIELDS = "address city country region provider source status favorite team".split()
VULTR = {
    v + "-ping.vultr.com": regions.LOCATIONS[k][1] for k, v in regions.PING.items()
}


GCP = {
    "us-central1": "Iowa",
    "us-east1": "South Carolina",
    "us-east4": "Virginia",
    "us-east5": "Ohio",
    "us-west1": "Oregon",
    "us-west3": "Salt Lake City",
    "us-west4": "Las Vegas",
    "northamerica-northeast1": "Montreal",
    "europe-west1": "Belgium",
    "europe-west6": "Zurich",
    "europe-west8": "Milan",
    "europe-west10": "Berlin",
    "europe-north1": "Finland",
    "asia-east1": "Taiwan",
    "asia-southeast2": "Jakarta",
    "me-central1": "Doha",
    "me-central2": "Dammam",
}
# Regional provider estimates only, never game server addresses.
AWS = {
    "ca-west-1": "Calgary",
    "af-south-1": "Cape Town",
    "ap-east-1": "Hong Kong",
    "ap-south-2": "Hyderabad",
    "eu-west-1": "Ireland",
    "me-south-1": "Bahrain",
}
HOSTS = {
    **probes.EXTRA,
    **{f"ec2.{region}.amazonaws.com": city for region, city in AWS.items()},
    **VULTR,
    **{f"compute.{region}.rep.googleapis.com": city for region, city in GCP.items()},
}


def now():
    return datetime.now().isoformat(" ", timespec="seconds")


def is_ping_target(value, source=""):
    """Older catalogs may retain targets that are no longer in HOSTS."""
    if (source or "").strip().casefold() == "ping target":
        return True
    if value in HOSTS:
        return True
    # Accept fully qualified DNS names without treating arbitrary text as an IP.
    return isinstance(value, str) and value.strip().rstrip(".").lower() in HOSTS


def address(value):
    v = value.strip()
    if is_ping_target(v):
        return v.rstrip(".").lower()
    n = ipaddress.ip_network(v)
    if n.prefixlen == 0:
        raise ValueError("Default routes are excluded")
    return str(n.network_address) if n.num_addresses == 1 else str(n)


def export(path, headers, rows):
    with open(path, "w", newline="", encoding="utf8") as f:
        if str(path).lower().endswith(".json"):
            json.dump(
                [dict(zip(headers, r)) for r in rows], f, indent=2, ensure_ascii=False
            )
        else:
            w = csv.writer(f)
            w.writerow(headers)
            for row in rows:
                w.writerow(
                    [
                        "'" + x
                        if isinstance(x, str)
                        and x.lstrip().startswith(("=", "+", "-", "@"))
                        else x
                        for x in row
                    ]
                )


class Store:
    def __init__(self, path):
        self.path = Path(path)
        self.path.mkdir(parents=True, exist_ok=True)
        self.db = sqlite3.connect(self.path / "studio.db", timeout=10)
        self.db.executescript("""
        pragma journal_mode=WAL;
        create table if not exists settings(k primary key,v);
        create table if not exists catalog(id integer primary key,address,city,country,region,provider,source,status,favorite default 0,team default '',origin unique);
        create index if not exists ips on catalog(address);
        create table if not exists dmz(city,country,region,provider,players integer,stamp);
        create table if not exists mp(city,address,stamp,avg,low,high,jitter,loss,detail,method);
        create table if not exists events(stamp,address,port,protocol,result,program,location,role);
        create index if not exists events_by_address on events(address,program,result);
        create table if not exists attempts(stamp,outcome,city,game_ping,search_limit,live,details);
        create index if not exists event_time on events(stamp);
        create table if not exists snapshots(stamp,config);
        create view if not exists latency as select city,round(avg(avg),2) as mean,min(low),max(high),round(avg(jitter),2),round(avg(loss),1),count(*),max(case when avg is not null then stamp end),method from mp group by city,method order by avg(avg) is null,avg(avg),avg(loss);
        """)
        with self.db:
            if "map_name" not in [r[1] for r in self.rows("pragma table_info(dmz)")]:
                self.db.execute(
                    "alter table dmz add column map_name text not null default 'Unassigned'"
                )
            self.db.execute("create index if not exists by_map on dmz(map_name,city)")
        if not self.get("seed1"):
            d = json.loads(SEED.read_text())
            with self.db:
                for src in d["sources"]:
                    self.insert(
                        (ip, "", "", "", "", src, "Community", f"{src}:{i}:{ip}")
                        for i, ip in enumerate(d[src + "_cidrs"])
                    )
                for host, city in VULTR.items():
                    k = next(
                        k
                        for k, v in regions.PING.items()
                        if host.startswith(v + "-ping.")
                    )
                    r, _, c = regions.LOCATIONS[k]
                    self.insert(
                        [
                            (
                                host,
                                city,
                                c,
                                dict(regions.REGIONS).get(r, r),
                                "Vultr",
                                "Ping target",
                                "Infrastructure",
                                host,
                            )
                        ]
                    )
                p = self.path / "settings.json"
                if p.exists():
                    try:
                        self.set(
                            "game",
                            json.loads(p.read_text(encoding="utf8")).get(
                                "game_path", ""
                            ),
                        )
                    except ValueError:
                        pass
                self.set("seed1", "yes")
        if self.get("regional_probes") != "3":
            with self.db:
                for host, city in HOSTS.items():
                    if host in VULTR:
                        continue
                    r, _, c = next(
                        v for v in regions.LOCATIONS.values() if v[1] == city
                    )
                    self.insert(
                        [
                            (
                                host,
                                city,
                                c,
                                dict(regions.REGIONS).get(r, r),
                                probes.provider(host),
                                "Ping target",
                                "Infrastructure",
                                host,
                            )
                        ]
                    )
                self.set("regional_probes", "3")
        snapshot = SEED.with_name("provider_snapshot.json")
        if snapshot.exists() and self.get("bundled") != "2":
            self.sync(regions.parse(json.loads(snapshot.read_text(encoding="utf8"))))
            self.set("bundled", "2")
        cached = regions.load(str(self.path))
        if cached and self.get("cache") != cached.generated:
            self.sync(cached)
        self.index = None

    def catalog_revision(self):
        """Invalidate address caches on catalog changes, not preferences or ping results."""
        if not getattr(self, "_catalog_watched", False):
            # TEMP only: never install triggers into the user's persistent profile.
            with self.db:
                self.db.execute(
                    "create temp table catalog_revision (n integer not null)"
                )
                self.db.execute("insert into catalog_revision values (0)")
                for action in ("insert", "update", "delete"):
                    self.db.execute(
                        f"create temp trigger revision_{action} after {action} on main.catalog "
                        "begin update catalog_revision set n=n+1; end"
                    )
            self._catalog_watched = True
        return (
            self.rows("select n from catalog_revision")[0][0],
            self.rows("pragma data_version")[0][0],
        )

    def rows(self, sql, *args):
        return self.db.execute(sql, args).fetchall()

    def get(self, k, d=""):
        r = self.rows("select v from settings where k=?", k)
        return r[0][0] if r else d

    def set(self, k, v):
        self.db.execute("insert or replace into settings values(?,?)", (k, v))
        self.db.commit()

    def insert(self, rows):
        self.db.executemany(
            "insert or ignore into catalog(address,city,country,region,provider,source,status,origin) values(?,?,?,?,?,?,?,?)",
            rows,
        )

    def sync(self, rl):
        with self.db:
            for src, ips in rl.scopes.items():
                if src.startswith("codseed:"):
                    continue
                p = src.split(":")[0]
                r, city, c = regions.LOCATIONS.get(
                    regions.PROVIDERS.get(src), ("", "", "")
                )
                if p == "cod" and not city and "-" in src:
                    c, city = src[4:].split("-", 1)
                    city = city.replace("-", " ").title()
                    c = c.upper()
                status = "Community" if p == "cod" else "Infrastructure"
                self.insert(
                    (
                        ip,
                        city,
                        c,
                        dict(regions.REGIONS).get(r, r),
                        p,
                        src,
                        status,
                        "feed:" + src + ":" + ip,
                    )
                    for ip in ips
                )
            self.set("cache", rl.generated)
        self.index = None

    def add(self, items):
        with self.db:
            for d in items:
                vals = [str(d.get(k, "") or "").strip() for k in FIELDS]
                vals[0] = address(vals[0])
                vals[5] = vals[5] or "Manual"
                vals[6] = "Candidate"
                vals[7] = int(vals[7] in ("1", "True"))
                self.db.execute(
                    "insert into catalog("
                    + ",".join(FIELDS)
                    + ") values(?,?,?,?,?,?,?,?,?)",
                    vals,
                )
        self.index = None

    def search(self, q="", source="", status="", team="", fav=False):
        sql = "select id," + ",".join(FIELDS) + " from catalog where 1"
        params = []
        for k, v in [
            ("source", source),
            ("status", status),
            ("team", team),
            ("favorite", int(fav)),
        ]:
            if v:
                sql += " and " + k + "=?"
                params.append(v)
        for term in q.split():
            sql += " and instr(lower(address||' '||city||' '||country||' '||region||' '||provider||' '||source),lower(?))"
            params.append(term)
        return self.rows(sql + " order by favorite desc,id desc", *params)

    def map_name(self):
        return self.get("dmzmap", "Hajin")

    def rank(self, filters=("", "", "")):
        return self.rows(
            """select city,country,region,provider,count(*),sum(players=0),sum(players<=?),round(100.0*sum(players<=?)/count(*),1),round(avg(players),2),max(stamp) from dmz where map_name=? and region like ? and country like ? and provider like ? group by city,country,region,provider order by 8 desc,9,5 desc""",
            *[int(self.get("threshold", 3))] * 2,
            self.map_name(),
            *["%" + s + "%" for s in filters],
        )

    def measure(self, city, host, samples, error="", method="ICMP"):
        self.measure_many([(city, host, samples, error)], method)

    def measure_many(self, results, method):
        with self.db:
            self.db.executemany(
                "insert into mp values(?,?,?,?,?,?,?,?,?,?)",
                (self.measurement(*row, method or ("ICMP" if row[1] in probes.ECHO else "TCP 443")) for row in results),
            )

    @staticmethod
    def measurement(city, host, samples, error, method):
        ok = [x for x in samples if x is not None]
        jitter = (
            statistics.mean(abs(a - b) for a, b in zip(ok, ok[1:]))
            if len(ok) > 1
            else None
        )
        return (
            city,
            host,
            now(),
            statistics.mean(ok) if ok else None,
            min(ok, default=None),
            max(ok, default=None),
            jitter,
            100 * (1 - len(ok) / len(samples)) if samples else None,
            error or ("Reply" if ok else "No reply"),
            method,
        )

    def find(self, ip):
        if self.index is None:
            # Index only prefix lengths that actually exist, longest first.
            tables = {4: {}, 6: {}}
            for addr, city, src in self.rows(
                "select address,city,source from catalog where status!='Observed'"
            ):
                if is_ping_target(addr, src):
                    continue
                try:
                    network = ipaddress.ip_network(addr, False)
                except ValueError:
                    continue
                mask = int(network.netmask)
                labels = tables[network.version].setdefault(mask, {})
                labels.setdefault(int(network.network_address), set()).add(
                    (city + " " + src).strip()
                )
            self.index = {
                version: tuple(sorted(table.items(), reverse=True))
                for version, table in tables.items()
            }
        address = ipaddress.ip_address(ip)
        value = int(address)
        for mask, labels in self.index[address.version]:
            match = labels.get(value & mask)
            if match:
                return ", ".join(sorted(match))
        return ""

    def event(self, values):
        self.record_events([values])

    def record_events(self, rows):
        """Persist one recorded batch atomically on its own thread's connection."""
        from contextlib import closing

        if not rows:
            return
        unique = dict.fromkeys(row[1] for row in rows)
        with closing(sqlite3.connect(self.path / "studio.db", timeout=10)) as db, db:
            db.executemany("insert into events values(?,?,?,?,?,?,?,?)", rows)
            db.executemany(
                "insert or ignore into catalog(address,city,country,region,provider,source,status,origin) values(?,'','','','','Windows log','Observed',?)",
                ((ip, "event:" + ip) for ip in unique),
            )

    def connection_rows(self, query="", before=None, limit=None):
        # Page by row ID so newly recorded events cannot shift older pages.
        select = "rowid,*" if limit is not None else "*"
        sql = f"select {select} from events where 1"
        args = []
        if before is not None:
            sql += " and rowid<?"
            args.append(before)
        if query:
            sql += " and instr(lower(stamp||address||port||protocol||result||program||location||role),lower(?))"
            args.append(query)
        sql += " order by rowid desc"
        if limit is not None:
            sql += " limit ?"
            args.append(limit)
        return self.rows(sql, *args)

    def latest_game(self, start):
        rows = self.rows(
            """select stamp,address,port,protocol,result,location,role,
            (select count(*) from events h where h.address=e.address and h.program='cod.exe' collate nocase)
            from events e where rowid>? and program='cod.exe' collate nocase
            order by rowid desc limit 1""",
            start,
        )
        return rows[0] if rows else None

    def frequencies(self):
        return self.rows("""select address,sum(result='Allowed'),sum(result='Blocked'),min(stamp),max(stamp),max(location)
        from events where program='cod.exe' collate nocase group by address order by count(*) desc,max(stamp) desc""")
