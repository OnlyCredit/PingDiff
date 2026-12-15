"""Location checklist. Changes remain local until the firewall preview is confirmed."""

import json
from tkinter import simpledialog
from collections import defaultdict
from pathlib import Path

import tkinter as tk
from tkinter import ttk as t, messagebox
from . import regions, firewall as fw
from .store import HOSTS
from . import zones
from .globe import Globe, PLACES

COUNTRIES = {
    "US": "United States",
    "CA": "Canada",
    "MX": "Mexico",
    "BR": "Brazil",
    "CL": "Chile",
    "CO": "Colombia",
    "AR": "Argentina",
    "GB": "United Kingdom",
    "FR": "France",
    "DE": "Germany",
    "BE": "Belgium",
    "NL": "Netherlands",
    "ES": "Spain",
    "IE": "Ireland",
    "CH": "Switzerland",
    "IT": "Italy",
    "PL": "Poland",
    "AT": "Austria",
    "EU": "Other Europe",
    "RS": "Serbia",
    "RO": "Romania",
    "UA": "Ukraine",
    "FI": "Finland",
    "SE": "Sweden",
    "DK": "Denmark",
    "NO": "Norway",
    "QA": "Qatar",
    "SA": "Saudi Arabia",
    "IL": "Israel",
    "AE": "United Arab Emirates",
    "BH": "Bahrain",
    "ZA": "South Africa",
    "MA": "Morocco",
    "JP": "Japan",
    "KR": "South Korea",
    "HK": "Hong Kong",
    "SG": "Singapore",
    "IN": "India",
    "ID": "Indonesia",
    "MY": "Malaysia",
    "TW": "Taiwan",
    "TH": "Thailand",
    "CN": "China",
    "AU": "Australia",
    "NZ": "New Zealand",
    "BG": "Bulgaria",
}

BG = "#0b0b0d"
INK = "#f7f7fb"
MUTE = "#a7a8b8"
RED = "#ff5667"
GREEN = "#58dbb0"
GOLD = "#f8bd6b"
BLUE = "#95baff"


def scoped(rule, path):
    return (
        rule["action"] == "Block"
        and rule["enabled"] == "True"
        and rule["program"].lower() == path.lower()
    )


def make_plan(old, path, block, release, owners=None):
    if block & release:
        raise ValueError(
            "Two locations share an address with conflicting changes. Review their ranges in Explorer."
        )
    pending = set(block)
    result = []
    for rule in old:
        if not scoped(rule, path):
            result.append(rule)
            continue
        # Keep already-blocked networks in their original batch.
        keep = [x for x in rule["ips"] if fw.norm(x) not in release]
        pending.difference_update(map(fw.norm, keep))
        if keep:
            result.append(dict(rule, ips=keep))
    names = {r["name"] for r in result}
    # Keep each new batch within one country so switching countries leaves
    # unrelated batches alone. Existing batches remain stable until edited.
    groups = defaultdict(list)
    for ip in sorted(pending):
        groups[owners.get(ip, "") if owners else ""].append(ip)
    for cc, ips in sorted(groups.items()):
        prefix = "PingDiff Locations" + (" " + cc if cc else "")
        n = 1
        for i in range(0, len(ips), 500):
            while f"{prefix} #{n}" in names:
                n += 1
            result.append(
                dict(
                    name=f"{prefix} #{n}",
                    action="Block",
                    enabled="True",
                    program=path,
                    ips=ips[i : i + 500],
                )
            )
            n += 1
    return result


class Selector:
    def __init__(self, app):
        self.a = app
        self.s = app.s
        self.path = self.s.get("game") or ""
        self.edits = app.location_edits
        self.groups = defaultdict(list)
        self.ips = defaultdict(set)
        self.regions = dict(regions.REGIONS)
        self.city = {}
        self.current = {}
        for ip, name, country in self.s.rows(
            "select address,city,country from catalog where city!='' and status in ('Community','Infrastructure')"
        ):
            if ip not in HOSTS:
                self.ips[name, country].add(fw.norm(ip))
        for key, (reg, name, cc) in regions.LOCATIONS.items():
            if reg != "other" and self.ips.get((name, cc)):
                self.city[key] = (name, cc)
                self.groups[reg].append(key)
        for name, cc in sorted(set(self.ips) - set(self.city.values())):
            key = "extra-" + name + "-" + cc
            self.city[key] = (name, cc)
            self.groups["other"].append(key)
        self.countries = defaultdict(list)
        self.owners = {}
        for key, loc in self.city.items():
            cc = loc[1]
            self.countries[cc].append(key)
            for ip in self.ips[loc]:
                self.owners.setdefault(ip, cc if cc in COUNTRIES else "")
        self.multi = {cc for cc, keys in self.countries.items() if len(keys) > 1}
        if self.a.collapsed is None:
            self.a.collapsed = {cc for cc in self.multi if len(self.countries[cc]) > 8}
        self.search_folds = set()
        self.last_query = ""
        self.cache = None
        self.scheduled = None
        self.favorites = set(json.loads(self.s.get("pinned", "[]")))
        self.presets = json.loads(self.s.get("presets", "{}"))
        self.build()
        self.sync()

    def build(self):
        p = self.a.page
        f = t.Frame(p)
        f.pack(fill="x", pady=(0, 12))
        for title, fn in [
            ("Block All", lambda: self.bulk(True)),
            ("Unblock All", lambda: self.bulk(False)),
            ("Test Ping", self.a.test_cities),
            ("Presets", self.preset_menu),
            ("Stop Live" if self.a.rec else "Start Live", self.a.toggle),
        ]:
            button = t.Button(f, text=title, command=fn)
            button.pack(side="left", padx=(0, 8), ipady=4)
            if title == "Presets":
                self.preset_button = button
        self.map_button = t.Button(f, text="Globe", command=self.toggle_map)
        self.map_button.pack(side="left", ipady=4)
        self.info = t.Frame(p)
        self.info.pack(fill="x", pady=(0, 8))
        self.grouped = tk.BooleanVar(value=self.a.group_countries)
        t.Checkbutton(
            self.info, text="By country", variable=self.grouped, command=self.grouping
        ).pack(side="right", padx=(12, 0))
        self.fold = t.Button(self.info, text="Collapse all", command=self.fold_all)
        self.fold.pack(side="right", padx=4)
        self.best = t.Label(self.info, text="", style="Muted.TLabel")
        self.best.pack(side="left")
        self.fast = t.Button(self.info, text="Keep fastest 3", command=self.prefer)
        self.globe = Globe(self)
        if self.a.rec:
            self.live = tk.Label(
                p,
                bg="#152922",
                fg=GREEN,
                font=("Segoe UI", 10, "bold"),
                anchor="w",
                padx=10,
                pady=8,
                cursor="hand2",
            )
            self.live.pack(fill="x", pady=(0, 8))
            self.live.bind("<Button-1>", lambda _: self.a.go(4))
            self.update_live()
        self.q = tk.StringVar()
        entry = t.Entry(f, textvariable=self.q, width=16)
        entry.pack(side="right", ipady=4)
        entry.bind("<Escape>", lambda _: self.q.set(""))
        t.Label(f, text="Search  ", style="Muted.TLabel").pack(side="right")
        footer = tk.Frame(p, bg="#19191f", padx=14, pady=11)
        footer.pack(side="bottom", fill="x", pady=(10, 0))
        self.apply_btn = t.Button(
            footer, text="Review & apply", command=self.apply, style="Accent.TButton"
        )
        self.apply_btn.pack(side="right", ipady=5)
        self.reset_btn = t.Button(footer, text="Undo changes", command=self.reset)
        self.reset_btn.pack(side="right", ipady=5, padx=10)
        self.copy_error = t.Button(
            footer, text="Copy error", command=self.a.copy_rule_error
        )
        self.retry = t.Button(footer, text="Retry", command=self.a.refresh_rules)
        self.summary = tk.Label(
            footer, bg="#19191f", fg=INK, font=("Segoe UI", 11, "bold"), anchor="w"
        )
        self.summary.pack(fill="x")
        self.note = tk.Label(
            footer, bg="#19191f", fg=MUTE, font=("Segoe UI", 9), anchor="w"
        )
        self.note.pack(fill="x")
        style = t.Style()
        style.configure(
            "Simple.Treeview", rowheight=39, font=("Segoe UI", 11), indent=14
        )
        style.configure(
            "Simple.Treeview.Heading", font=("Segoe UI", 10, "bold"), padding=(10, 8)
        )
        style.map(
            "Simple.Treeview",
            background=[("selected", "#38202a")],
            foreground=[("selected", INK)],
        )
        self.tree = w = t.Treeview(
            p,
            columns=("region", "country", "ping", "time", "status"),
            style="Simple.Treeview",
            selectmode="none",
            cursor="hand2",
            height=5,
        )
        for key, title, width in [
            ("#0", "Server location", 222),
            ("region", "Region", 115),
            ("country", "Country", 85),
            ("ping", "Ping", 100),
            ("time", "Local time", 110),
            ("status", "Block status", 134),
        ]:
            w.heading(key, text=title, anchor="w")
            w.column(key, width=width, minwidth=70)
        for tag, bg, fg in [
            ("group", "#20242c", "#dce5ee"),
            ("plain", "#15151b", INK),
            ("stripe", "#1c1c23", INK),
            ("block", "#421922", "#ff9da8"),
            ("blocked", "#2e171e", "#ff7888"),
            ("clear", "#13332b", GREEN),
            ("partial", "#392d20", GOLD),
        ]:
            w.tag_configure(tag, foreground=fg, background=bg)
        w.tag_configure("group", font=("Segoe UI", 10, "bold"))
        scroll = t.Scrollbar(p, command=w.yview)
        scroll.pack(side="right", fill="y")
        w.configure(yscrollcommand=scroll.set)
        w.pack(fill="both", expand=True)
        w.bind("<Button-1>", self.click)
        w.bind("<Button-3>", self.context)
        w.bind("<Shift-F10>", self.context)
        w.bind("<space>", self.keyboard)
        w.bind("<Return>", self.keyboard)
        self.display_map()
        self.q.trace_add("write", lambda *_: self.refresh(True))

    def visible_cities(self):
        return tuple(self.filtered)

    def fold_all(self):
        if self.q.get():
            self.q.set("")
        if self.multi <= self.a.collapsed:
            self.a.collapsed.clear()
        else:
            self.a.collapsed = self.multi.copy()
        self.refresh(True)

    def fold_one(self, cc):
        folds = self.search_folds if self.q.get().strip() else self.a.collapsed
        folds.symmetric_difference_update({cc})
        self.refresh()
        self.tree.see("@" + cc)

    def grouping(self):
        self.a.group_countries = self.grouped.get()
        self.refresh(True)

    def country(self, cc, only=False, block=None):
        keys = self.countries[cc]
        if only:
            self.stage({k: loc[1] != cc for k, loc in self.city.items()})
        else:
            if block is None:
                block = not all(self.is_blocked(k) for k in keys)
            for k in keys:
                self.edits.pop(k, None)
                if not self.known or self.current[k] != ("on" if block else "off"):
                    self.edits[k] = block
            self.refresh()
        if self.tree.exists("@" + cc):
            self.tree.see("@" + cc)
        target = next((k for k in keys if k in PLACES), None)
        if target:
            self.globe.center(target)
        if only:
            self.note.config(
                text="Keeping "
                + COUNTRIES.get(cc, cc)
                + " open. Review before applying."
            )

    def is_blocked(self, k):
        return self.edits.get(k, self.current[k] == "on")

    def clock(self):
        for k in self.visible_cities():
            if k in self.city:
                self.tree.set(k, "time", self.local(k))
                self.tree.item(k, image=self.row_icon(k))

    def row_icon(self, k):
        state = self.current[k]
        if k in self.edits:
            state = "on" if self.edits[k] else "off"
        night = bool(zones.is_quiet(k))
        if k in self.favorites:
            return self.a.theme.favorite_icons[state, night]
        return (
            self.a.theme.location_icons[state, True]
            if night
            else self.a.theme.boxes[state]
        )

    def title(self, k):
        name, cc = self.city[k]
        suffix = (
            f"  ·  {cc}" if self.a.show_globe and cc not in self.multi and cc else ""
        )
        return "  " + name + suffix

    def pin(self, k):
        self.favorites.symmetric_difference_update({k})
        self.s.set("pinned", json.dumps(sorted(self.favorites)))
        self.refresh(True)

    def stage(self, choices):
        if not choices.keys() & self.city.keys():
            raise ValueError("This preset no longer matches the catalog.")
        self.edits.clear()
        for key, want in choices.items():
            if key in self.city and (
                not self.known or self.current[key] != ("on" if want else "off")
            ):
                self.edits[key] = want
        self.q.set("")
        self.refresh(True)

    def only(self, k):
        self.a.collapsed.discard(self.city[k][1])
        self.stage({key: key != k for key in self.city})
        self.tree.focus(k)
        self.tree.see(k)
        self.globe.center(k)
        self.note.config(
            text="Keeping " + self.city[k][0] + " open. Review before applying."
        )

    def save_preset(self):
        if not self.known and len(self.edits) != len(self.city):
            raise ValueError(
                "Choose cod.exe and wait for the firewall check before saving."
            )
        if any(self.current[k] == "part" and k not in self.edits for k in self.city):
            raise ValueError(
                "Choose block or unblock for partially blocked locations first."
            )
        name = (
            simpledialog.askstring(
                "Save preset", "Name this selection", parent=self.a.root
            )
            or ""
        ).strip()
        if not name:
            return
        if len(name) > 36:
            raise ValueError("Use a name up to 36 characters.")
        if name in self.presets and not messagebox.askokcancel(
            "Replace preset", f"Replace {name}?"
        ):
            return
        self.presets[name] = {
            k: self.edits.get(k, self.current[k] == "on") for k in self.city
        }
        self.s.set("presets", json.dumps(self.presets))

    def forget_preset(self, name):
        if messagebox.askokcancel("Delete preset", f"Delete {name}?"):
            del self.presets[name]
            self.s.set("presets", json.dumps(self.presets))

    def menu(self, parent):
        return tk.Menu(
            parent,
            tearoff=False,
            bg="#20232e",
            fg="white",
            activebackground="#87283b",
            font=("Segoe UI", 10),
        )

    def preset_menu(self):
        m = self.menu(self.tree)
        m.add_command(label="Save current selection…", command=self.save_preset)
        if self.presets:
            m.add_separator()
            delete = self.menu(m)
            for name, choices in sorted(self.presets.items()):
                m.add_command(label=name, command=lambda c=choices: self.stage(c))
                delete.add_command(
                    label=name, command=lambda n=name: self.forget_preset(n)
                )
            m.add_separator()
            m.add_cascade(label="Delete preset", menu=delete)
        button = self.preset_button
        try:
            m.tk_popup(
                button.winfo_rootx(), button.winfo_rooty() + button.winfo_height()
            )
        finally:
            m.destroy()

    def context(self, event):
        k = self.tree.identify_row(event.y) if event.num == 3 else self.tree.focus()
        if k.startswith("@"):
            cc = k[1:]
            self.tree.focus(k)
            self.tree.see(k)
            menu = self.menu(self.tree)
            menu.add_command(label=COUNTRIES.get(cc, cc), state="disabled")
            menu.add_separator()
            menu.add_command(
                label="Only this country", command=lambda: self.country(cc, True)
            )
            menu.add_command(
                label="Open all cities", command=lambda: self.country(cc, block=False)
            )
            menu.add_command(
                label="Block all cities", command=lambda: self.country(cc, block=True)
            )
            x, y, _, h = self.tree.bbox(k)
            try:
                menu.tk_popup(
                    event.x_root
                    if event.num == 3
                    else self.tree.winfo_rootx() + x + 20,
                    self.tree.winfo_rooty() + y + h,
                )
            finally:
                menu.destroy()
            return "break"
        if k not in self.city:
            return "break"
        self.tree.focus(k)
        self.tree.see(k)
        self.globe.center(k)
        name = self.city[k][0]
        m = self.menu(self.tree)
        m.add_command(label=f"{name}   ·   {self.local(k)} local", state="disabled")
        m.add_command(label="Only this server", command=lambda: self.only(k))
        cc = self.city[k][1]
        if cc in self.multi:
            m.add_command(
                label="Only " + COUNTRIES.get(cc, cc),
                command=lambda: self.country(cc, True),
            )
        m.add_command(
            label="Remove favorite" if k in self.favorites else "★  Add favorite",
            command=lambda: self.pin(k),
        )
        m.add_separator()
        stats = dict(
            self.s.rows(
                "select outcome,count(*) from attempts where city=? group by outcome",
                name,
            )
        )
        m.add_command(
            label=f"{stats.get('Connected', 0)} connected   ·   {stats.get('COD error', 0)} failed",
            state="disabled",
        )
        m.add_command(
            label="History & report COD result…",
            command=lambda: self.a.connection_check(name),
        )
        x, y, w, h = self.tree.bbox(k)
        try:
            m.tk_popup(
                event.x_root if event.num == 3 else self.tree.winfo_rootx() + x + 20,
                self.tree.winfo_rooty() + y + h,
            )
        finally:
            m.destroy()
        return "break"

    def local(self, k):
        stamp = zones.local_time(k)
        return stamp.strftime("%I:%M %p").lstrip("0") if stamp else "—"

    def toggle_map(self):
        self.a.show_globe = not self.a.show_globe
        self.display_map()
        self.refresh()

    def display_map(self):
        show = self.a.show_globe
        self.map_button.config(text="List" if show else "Globe")
        self.tree.config(displaycolumns=("ping", "status") if show else "#all")
        self.tree.column("#0", width=175 if show else 222)
        self.tree.column("ping", width=84 if show else 100)
        self.tree.column("status", width=120 if show else 134)
        if show:
            self.globe.pack(side="left", fill="y", before=self.tree, padx=(0, 10))
            self.globe.draw()
        else:
            self.globe.pack_forget()

    def update_live(self):
        row = (
            self.s.latest_game(self.a.live_start)
            if self.a.rec.running and not self.a.rec.error
            else None
        )
        hits = []
        if row and row[3].lower() == "udp" and not row[6].startswith("Possible auth"):
            hits = [
                k
                for k, (name, _) in self.city.items()
                if k in PLACES
                and any(
                    part == name or part.startswith(name + " ")
                    for part in row[5].split(", ")
                )
            ]
        k = hits[0] if len(hits) == 1 else None
        if self.globe.live != k:
            self.globe.live = k
            if k:
                self.globe.center(k)
            else:
                self.globe.draw()
        detail = (
            self.a.live_text()
            if not k
            else f"{self.city[k][0]}   /   {self.city[k][1]}      •      {row[4]} UDP      •      {row[0][-8:]}"
        )
        self.live.config(
            text="Latest game event    •    " + detail,
            fg=RED if row and row[4] == "Blocked" else GREEN,
            bg="#32181e" if row and row[4] == "Blocked" else "#152922",
        )

    def ranked(self):
        return sorted(
            (self.a.times[name], name, k)
            for k, (name, cc) in self.city.items()
            if self.a.times.get(name) is not None
        )

    def prefer(self):
        rows = self.ranked()
        if len(rows) <= 3:
            return
        names = ", ".join(name for _, name, _ in rows[:3])
        if not messagebox.askokcancel(
            "Keep fastest 3",
            f"Keep {names} open and stage blocks for {len(rows) - 3} slower tested locations?\n\nThis replaces pending choices for tested cities. Other locations stay unchanged. Review before applying. Matchmaking may choose another city.",
        ):
            return
        for i, (_, name, k) in enumerate(rows):
            want = i >= 3
            self.edits.pop(k, None)
            if not self.known or self.current[k] != ("on" if want else "off"):
                self.edits[k] = want
        self.q.set("")
        self.refresh(True)

    def click(self, e):
        k = self.tree.identify_row(e.y)
        if k.startswith("@"):
            self.tree.focus_set()
            self.tree.focus(k)
            if self.tree.identify_element(e.x, e.y).endswith("image"):
                self.country(k[1:])
            else:
                self.fold_one(k[1:])
            return "break"
        if k in self.city and self.tree.identify_region(e.x, e.y) in ("tree", "cell"):
            self.tree.focus_set()
            self.tree.focus(k)
            self.toggle(k)
            if self.a.show_globe:
                self.globe.center(k)
        return "break"

    def keyboard(self, e):
        k = self.tree.focus()
        if k.startswith("@"):
            if e.keysym == "space":
                self.country(k[1:])
            else:
                self.fold_one(k[1:])
        elif k in self.city:
            self.toggle(k)
            self.globe.center(k)
        return "break"

    def toggle(self, k):
        if k in self.edits:
            del self.edits[k]
        else:
            self.edits[k] = self.current[k] != "on"
        self.refresh()

    def bulk(self, block):
        self.q.set("")
        self.edits.clear()
        for key in self.city:
            if self.current[key] != ("on" if block else "off"):
                self.edits[key] = block
        self.refresh(True)
        if not block and not self.known:
            self.note.config(
                text="Pending blocks cleared. Active rules could not be verified."
            )

    def reset(self):
        self.edits.clear()
        self.refresh()

    def refresh(self, top=False):
        ready = self.a.rules is not None
        self.a.fire_badge.config(
            text="●   "
            + (
                "Firewall ready"
                if ready
                else "Checking firewall"
                if self.a.checking
                else "Firewall unchecked"
                if not self.a.rule_error
                else "Firewall unavailable"
            ),
            fg=GREEN if ready else GOLD,
        )
        w = self.tree
        pos = w.yview()[0]
        focus = w.focus()
        w.delete(*w.get_children())
        query = self.q.get().strip().casefold()
        count = 0
        ranked = self.ranked()
        if len(ranked) > 3:
            self.fast.pack(side="right")
        else:
            self.fast.pack_forget()
        if query != self.last_query:
            self.search_folds.clear()
            self.last_query = query
        if self.a.group_countries and not query:
            self.fold.config(
                text="Expand all" if self.multi <= self.a.collapsed else "Collapse all"
            )
            if not self.fold.winfo_manager():
                self.fold.pack(side="right", padx=4)
        else:
            self.fold.pack_forget()
        self.best.config(
            text=(
                f"Fastest provider   •   {ranked[0][1]}   /   {ranked[0][0]:.1f} ms"
                if ranked
                else "No provider replies. Try Test Ping again."
                if self.a.times
                else "Check to block   •   Right-click for options   •   Moon = 2–7 AM"
            )
        )
        order = [
            (k, self.regions[reg]) for reg, keys in self.groups.items() for k in keys
        ]
        priority = {k: i for i, (_, _, k) in enumerate(ranked)}
        order.sort(
            key=lambda x: (
                x[0] not in self.favorites,
                priority.get(x[0], len(priority)),
            )
        )
        if self.a.group_countries:
            grouped = defaultdict(list)
            for key, reg in order:
                grouped[self.city[key][1]].append((key, reg))
            order = [pair for pairs in grouped.values() for pair in pairs]
        shown = set()
        self.filtered = []
        for k, region in order:
            name, cc = self.city[k]
            country = COUNTRIES.get(cc, cc or "Other")
            match_country = query in country.casefold() or query == cc.casefold()
            if not match_country and query not in f"{name} {cc} {region}".casefold():
                continue
            self.filtered.append(k)
            parent = (
                "@" + cc
                if self.a.group_countries and match_country and cc in self.multi
                else ""
            )
            if parent and cc not in shown:
                shown.add(cc)
                keys = self.countries[cc]
                blocked = sum(self.is_blocked(key) for key in keys)
                partial = any(
                    key not in self.edits and self.current[key] == "part"
                    for key in keys
                )
                mark = (
                    "on"
                    if blocked == len(keys)
                    else "part"
                    if blocked or partial
                    else "off"
                )
                expanded = cc not in (self.search_folds if query else self.a.collapsed)
                w.insert(
                    "",
                    "end",
                    iid=parent,
                    open=expanded,
                    text=f" {country}  ·  {len(keys)}",
                    image=self.a.theme.boxes[mark],
                    tags=("group",),
                )
            state = self.current[k]
            tag = "stripe" if count % 2 else "plain"
            status = "Open" if self.known else "Unknown"
            if k in self.edits:
                state, tag, status = (
                    ("on", "block", "Will block")
                    if self.edits[k]
                    else ("off", "clear", "Will unblock")
                )
            elif state == "on":
                tag, status = "blocked", "Blocked"
            elif state == "part":
                tag, status = "partial", "Partly blocked"
            timing = self.a.times.get(name)
            ping = (
                f"{timing:.1f} ms"
                if timing is not None
                else "No reply"
                if name in self.a.times
                else "—"
            )
            w.insert(
                parent,
                "end",
                iid=k,
                text=self.title(k),
                image=self.row_icon(k),
                values=(region, cc, ping, self.local(k), status),
                tags=(tag,),
            )
            count += 1
        if not count:
            w.insert("", "end", iid="empty", text="   No matches. Clear search.")
        if w.exists(focus) and focus:
            w.focus(focus)
        w.yview_moveto(0 if top else pos)
        if self.a.show_globe:
            keys = self.visible_cities()
            if query and len(keys) == 1 and keys[0] in PLACES:
                self.globe.center(keys[0])
            else:
                self.globe.draw()
        n = len(self.edits)
        self.summary.config(
            text=f"{count} locations    •    "
            + (
                f"{n} pending change" + ("s" if n != 1 else "")
                if n
                else "No pending changes"
            )
        )
        if self.a.last_apply and not n and self.known:
            self.summary.config(text=f"{count} locations    •    {self.a.last_apply}")
        if self.a.rule_error:
            self.copy_error.pack(side="right", ipady=5, padx=4, before=self.summary)
        else:
            self.copy_error.pack_forget()
        if self.a.rules is None and not self.a.checking and not self.a.writing:
            self.retry.pack(side="right", ipady=5, padx=4, before=self.summary)
        else:
            self.retry.pack_forget()
        self.note.config(
            text=self.a.rule_message
            if self.a.rules is None
            else "Choose cod.exe in Settings."
            if not self.path
            else "Stop Live to review and apply your changes."
            if n and self.a.rec
            else "Open means no exact PingDiff block for cod.exe."
        )
        self.reset_btn.config(state="normal" if n else "disabled")
        can_apply = n and self.known and not self.a.rec
        self.apply_btn.config(state="normal" if can_apply else "disabled")
        if self.scheduled:
            self.tree.after_cancel(self.scheduled)
            self.scheduled = None
        self.cache = None
        if can_apply:
            self.scheduled = self.tree.after(160, self.prepare)

    def prepare(self):
        self.scheduled = None
        if self.known and self.edits and self.edits.keys() <= self.city.keys():
            self.cache = (self.a.rules, self.path, dict(self.edits), self.plan())

    def sync(self):
        active = set()
        for r in self.a.rules or []:
            if scoped(r, self.path):
                active.update(fw.norm(x) for x in r["ips"])
        self.known = self.a.rules is not None and bool(self.path)
        for k, loc in self.city.items():
            ips = self.ips[loc]
            n = len(active & ips)
            self.current[k] = "on" if n == len(ips) else "part" if n else "off"
            if (
                self.known
                and k in self.edits
                and self.current[k] == ("on" if self.edits[k] else "off")
            ):
                del self.edits[k]
        self.refresh()

    def apply(self):
        if not self.edits:
            raise ValueError("Click a location to plan a block.")
        if self.a.rules is None:
            raise ValueError(self.a.rule_message + " Changes have not been applied.")
        if not Path(self.path).is_file() or Path(self.path).name.lower() != "cod.exe":
            raise ValueError("Select cod.exe in Settings first.")
        if (
            self.cache
            and self.cache[0] is self.a.rules
            and self.cache[1] == self.path
            and self.cache[2] == self.edits
        ):
            new, description = self.cache[3]
        else:
            new, description = self.plan()
        self.a.preview(new, locations=description)

    def plan(self):
        block, release = set(), set()
        changes = []
        for k, value in self.edits.items():
            if k not in self.city:
                raise ValueError("Catalog changed. Reset your selection.")
            name, cc = self.city[k]
            (block if value else release).update(self.ips[name, cc])
            changes.append(
                ("Block" if value else "Clear exact blocks")
                + "    "
                + name
                + " / "
                + cc
            )
        protected = set()
        for key, loc in self.city.items():
            if not self.edits.get(key, self.current[key] == "on"):
                protected.update(self.ips[loc])
        shared = block & protected
        if shared:
            changes.append(
                f"Excluded {len(shared)} exact ranges shared with unchecked locations."
            )
            block.difference_update(shared)
        new = make_plan(self.a.rules, self.path, block, release, self.owners)
        return new, "\n".join(changes)
