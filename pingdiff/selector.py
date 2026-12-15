"""Location checklist. Changes remain local until the firewall preview is confirmed."""

import json
from . import popover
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
        self.current = {}
        self.regions = dict(regions.REGIONS)
        # Account for both our own writes and updates from other connections.
        revision = self.s.catalog_revision()
        cached = getattr(app, "location_catalog", None)
        if not cached or cached[0] != revision:
            self.load_catalog()
            app.location_catalog = (
                revision,
                self.groups,
                self.ips,
                self.city,
                self.countries,
                self.owners,
                self.multi,
            )
        else:
            (
                _,
                self.groups,
                self.ips,
                self.city,
                self.countries,
                self.owners,
                self.multi,
            ) = cached
        if self.a.collapsed is None:
            self.a.collapsed = {cc for cc in self.multi if len(self.countries[cc]) > 8}
        self.search_folds = set()
        self.last_query = ""
        self.time_labels = {}
        self.quiet_flags = {}
        # The catalog is immutable for the lifetime of this page.
        self.entries = [
            (k, self.regions[reg]) for reg, keys in self.groups.items() for k in keys
        ]
        self.search_text = {}
        for k, region in self.entries:
            name, cc = self.city[k]
            label = COUNTRIES.get(cc, cc or "Other")
            self.search_text[k] = f"{name} {cc} {region} {label}".casefold()
        self.cache = None
        self.scheduled = None
        self.favorites = set(json.loads(self.s.get("pinned", "[]")))
        self.presets = json.loads(self.s.get("presets", "{}"))
        self.build()
        self.sync()

    def load_catalog(self):
        self.groups = defaultdict(list)
        self.ips = defaultdict(set)
        self.city = {}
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

    def build(self):
        p = self.a.page
        f = t.Frame(p)
        f.pack(fill="x", pady=(0, 12))
        self.q = tk.StringVar()
        self.country_filter = tk.StringVar(value="All countries")
        self.mode = tk.StringVar(value="All servers")
        self.night = tk.BooleanVar()
        self.starred = tk.BooleanVar()
        self.clearing = False
        art = self.a.theme.art
        entry = self.search_entry = t.Entry(
            f, textvariable=self.q, width=12, style="Find.TEntry"
        )
        entry.pack(side="left", ipady=5)
        hint = tk.Label(
            entry,
            text="Search",
            font=("Segoe UI", 10),
            bg="#17191f",
            fg="#969eaf",
            bd=0,
            cursor="xterm",
        )

        def search_hint(*args):
            if self.q.get() or entry.focus_get() == entry:
                hint.place_forget()
            else:
                hint.place(x=35, rely=0.5, anchor="w")

        hint.bind("<Button-1>", lambda e: entry.focus_set())
        entry.bind("<FocusIn>", search_hint)
        entry.bind("<FocusOut>", search_hint)
        self.q.trace_add("write", search_hint)
        search_hint()
        entry.bind("<Escape>", lambda _: self.clear_filters())
        names = sorted({COUNTRIES.get(cc, cc or "Other") for cc in self.countries})
        for var, values, width in [
            (self.country_filter, ["All countries", *names], 16),
            (
                self.mode,
                [
                    "All servers",
                    "Open",
                    "Blocked",
                    "Partial",
                    "Pending",
                    "Has ping",
                    "Under 100 ms",
                    "No reply",
                ],
                13,
            ),
        ]:
            box = t.Combobox(
                f,
                style="Filter.TCombobox",
                state="readonly",
                textvariable=var,
                values=values,
                width=width,
                height=14,
            )
            box.pack(side="left", padx=(8, 0), ipady=6)
            box.bind("<MouseWheel>", lambda e: "break")
            box.bind("<<ComboboxSelected>>", lambda e: e.widget.selection_clear())
        self.icons = []
        for var, title, source in [
            (self.starred, "Favorites", self.a.theme.favorite_icons["off", False]),
            (self.night, "Night", self.a.theme.location_icons["off", True]),
        ]:
            icon = tk.PhotoImage(width=19, height=16)
            icon.tk.call(
                str(icon),
                "copy",
                str(source),
                "-from",
                source.width() - 16 if var is self.starred else 26,
                2,
                source.width() if var is self.starred else 42,
                18,
            )
            self.icons.append(icon)
            t.Checkbutton(
                f,
                image=icon,
                style="Chip.TCheckbutton",
                cursor="hand2",
                compound="left",
                text=title,
                variable=var,
                command=lambda: self.refresh(True),
            ).pack(side="left", padx=(6, 0), ipady=3)
        self.grouped = tk.BooleanVar(value=self.a.group_countries)
        t.Checkbutton(
            f,
            text="By country",
            style="Chip.TCheckbutton",
            cursor="hand2",
            image=art["layers"],
            compound="left",
            variable=self.grouped,
            command=self.grouping,
        ).pack(side="left", padx=(6, 0), ipady=3)
        self.actions = {}
        for block in (False, True):
            btn = t.Button(
                f,
                style="Block.TButton" if block else "TButton",
                image=art["ban" if block else "open"],
                compound="left",
                cursor="hand2",
                command=lambda b=block: self.bulk_visible(b),
            )
            btn.pack(side="right", padx=(6, 0), ipady=4)
            self.actions[block] = btn
        for title, fn in [
            ("Test Ping", self.a.test_cities),
            ("Presets", self.preset_menu),
        ]:
            button = t.Button(
                self.a.page_header,
                text=title,
                image=art["pulse" if title == "Test Ping" else "sliders"],
                compound="left",
                cursor="hand2",
                command=fn,
            )
            button.pack(side="right", padx=(7, 0), ipady=4)
            if title == "Presets":
                self.preset_button = button
            else:
                self.ping_button = button
        self.map_button = t.Button(
            self.a.page_header,
            text="Globe",
            image=art["world"],
            compound="left",
            cursor="hand2",
            command=self.toggle_map,
        )
        self.map_button.pack(side="right", ipady=3)
        self.live_button = t.Button(
            self.a.page_header,
            text="Stop Live" if self.a.rec else "Start Live",
            image=art["live"],
            compound="left",
            cursor="hand2",
            command=self.a.toggle,
        )
        self.live_button.pack(side="right", ipady=3, padx=8)
        self.info = t.Frame(p)
        self.info.pack(fill="x", pady=(0, 8))
        self.clear_button = t.Button(
            self.info, text="Clear filters", command=self.clear_filters
        )
        self.fold = t.Button(self.info, text="Collapse all", command=self.fold_all)
        self.best = t.Label(self.info, text="", style="Muted.TLabel")
        self.best.pack(side="left")
        self.fast = t.Button(self.info, text="Keep fastest 3", command=self.prefer)
        self.globe = Globe(self)
        self.live = self.a.ind
        if self.a.rec:
            self.update_live()
        footer = tk.Frame(p, bg="#171a20", padx=14, pady=11)
        footer.pack(side="bottom", fill="x", pady=(10, 0))
        self.apply_btn = t.Button(
            footer, text="Review & apply", command=self.apply, style="Accent.TButton"
        )
        self.apply_btn.pack(side="right", ipady=5)
        self.reset_btn = t.Button(footer, text="Reset", command=self.reset)
        self.reset_btn.pack(side="right", ipady=5, padx=10)
        self.redo_btn = t.Button(
            footer, text="Redo", command=lambda: self.history(True)
        )
        self.undo_btn = t.Button(footer, text="Undo", command=self.history)
        self.undo_btn.pack(side="right", ipady=5, padx=(5, 0))
        self.copy_error = t.Button(
            footer, text="Copy error", command=self.a.copy_rule_error
        )
        self.retry = t.Button(footer, text="Retry", command=self.a.refresh_rules)
        self.summary = tk.Label(
            footer, bg="#171a20", fg=INK, font=("Segoe UI Semibold", 11), anchor="w"
        )
        self.summary.pack(fill="x")
        self.summary.bind("<Button-1>", self.show_pending)
        self.note = tk.Label(
            footer, bg="#171a20", fg=MUTE, font=("Segoe UI", 9), anchor="w"
        )
        self.note.pack(fill="x")
        style = t.Style()
        style.configure(
            "Simple.Treeview", rowheight=44, font=("Segoe UI", 11), indent=14
        )
        style.configure(
            "Simple.Treeview.Heading",
            font=("Segoe UI Semibold", 9),
            padding=(8, 10),
            background="#20232b",
            foreground="#aeb6c6",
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
        self.headings = {}
        for key, title, width in [
            ("#0", "Server location", 222),
            ("region", "Region", 115),
            ("country", "Country", 170),
            ("ping", "Ping", 100),
            ("time", "Local time", 110),
            ("status", "Status", 134),
        ]:
            self.headings[key] = title.upper()
            w.heading(key, text=title.upper(), anchor="w")
            w.column(key, width=width, minwidth=70)
        for tag, bg, fg in [
            ("group", "#24262c", "#dce5ee"),
            ("plain", "#16181e", INK),
            ("stripe", "#191c22", INK),
            ("block", "#302026", "#ff9da8"),
            ("blocked", "#201a21", "#bfc1ca"),
            ("clear", "#182c29", GREEN),
            ("partial", "#392d20", GOLD),
        ]:
            w.tag_configure(tag, foreground=fg, background=bg)
        w.tag_configure("group", font=("Segoe UI", 10, "bold"))
        scroll = self.scroll = t.Scrollbar(p, command=w.yview)
        scroll.pack(side="right", fill="y")
        w.configure(yscrollcommand=scroll.set)
        w.pack(fill="both", expand=True)
        w.bind("<Button-1>", self.click)
        w.bind("<Button-3>", self.context)
        w.bind("<Shift-F10>", self.context)
        w.bind("<space>", self.keyboard)
        w.bind("<Return>", self.keyboard)
        if self.a.server_filters:
            for v, value in zip(
                (self.q, self.country_filter, self.mode, self.starred, self.night),
                self.a.server_filters,
            ):
                v.set(value)
            if self.country_filter.get() not in ("All countries", *names):
                self.country_filter.set("All countries")
        self.display_map()
        for var in (self.q, self.country_filter, self.mode):
            var.trace_add("write", self.filter_changed)

    def filter_changed(self, *args):
        if not self.clearing:
            self.refresh(True)

    def clear_filters(self):
        self.clearing = True
        self.starred.set(False)
        self.night.set(False)
        self.country_filter.set("All countries")
        self.mode.set("All servers")
        self.q.set("")
        self.clearing = False
        self.refresh(True)

    def bulk_visible(self, block):
        if not self.active_filters:
            return self.bulk(block)
        for k in self.visible_cities():
            self.edits.pop(k, None)
            if (block or self.known) and self.current[k] != ("on" if block else "off"):
                self.edits[k] = block
        self.refresh()

    def matches(self, k, region, query, country, mode, night, starred):
        name, cc = self.city[k]
        label = COUNTRIES.get(cc, cc or "Other")
        if country != "All countries" and label != country:
            return False
        if starred and k not in self.favorites:
            return False
        if query and query not in self.search_text[k]:
            return False
        if night and not self.is_night(k):
            return False
        if mode == "All servers":
            return True
        if mode == "Pending":
            return k in self.edits
        if mode in ("Open", "Blocked", "Partial"):
            return (
                self.known
                and self.current[k]
                == {"Open": "off", "Blocked": "on", "Partial": "part"}[mode]
            )
        ping = self.a.times.get(name)
        if mode == "No reply":
            return name in self.a.times and ping is None
        return ping is not None and (mode == "Has ping" or ping < 100)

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
        self.tree.item("@" + cc, open=cc not in folds)
        if not self.q.get().strip():
            self.fold.config(
                text="Expand all" if self.multi <= folds else "Collapse all"
            )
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
        self.time_labels.clear()
        self.quiet_flags.clear()
        if self.night.get():
            self.refresh()
            return
        for k in self.visible_cities():
            if k in self.city:
                self.tree.set(k, "time", self.local(k))
                self.tree.item(k, image=self.row_icon(k))

    def row_icon(self, k):
        state = self.current[k]
        if k in self.edits:
            state = "on" if self.edits[k] else "off"
        night = self.is_night(k)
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
        self.starred.set(False)
        if not choices.keys() & self.city.keys():
            raise ValueError("This preset no longer matches the catalog.")
        self.edits.clear()
        for key, want in choices.items():
            if key in self.city and (
                not self.known or self.current[key] != ("on" if want else "off")
            ):
                self.edits[key] = want
        self.clear_filters()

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
            popover.askstring("Save preset", "Name this selection", parent=self.a.root)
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
        return popover.Menu(parent)

    def preset_menu(self):
        m = self.menu(self.tree)
        m.add_command(label="PRESETS", state="disabled")
        m.add_command(label="Save current selection…", command=self.save_preset)
        if self.presets:
            m.add_separator()
            delete = self.menu(m)
            for name, choices in sorted(self.presets.items()):
                m.add_command(
                    label=name,
                    detail=f"{sum(bool(v) for k, v in choices.items() if k in self.city)} blocked",
                    command=lambda c=choices: self.stage(c),
                )
                delete.add_command(
                    label=name, command=lambda n=name: self.forget_preset(n)
                )
            m.add_separator()
            m.add_cascade(label="Delete preset", menu=delete)
        else:
            m.add_command(label="No saved presets yet", state="disabled")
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

    def is_night(self, k):
        if k not in self.quiet_flags:
            self.quiet_flags[k] = bool(zones.is_quiet(k))
        return self.quiet_flags[k]

    def local(self, k):
        if k in self.time_labels:
            return self.time_labels[k]
        stamp = zones.local_time(k)
        self.time_labels[k] = stamp.strftime("%I:%M %p").lstrip("0") if stamp else "—"
        return self.time_labels[k]

    def toggle_map(self):
        self.a.show_globe = not self.a.show_globe
        self.display_map()
        self.refresh(self.country_filter.get() != "All countries")
        if self.a.show_globe and self.s.get("motion", "1") == "1":
            self.globe.start_spin()

    def display_map(self):
        show = self.a.show_globe
        self.map_button.config(
            text="List" if show else "Globe",
            image=self.a.theme.art["servers" if show else "world"],
        )
        self.tree.config(
            displaycolumns=("ping", "status")
            if show
            else ("country", "time", "ping", "status")
        )
        self.tree.column("#0", width=232 if show else 265)
        self.tree.column("ping", width=84 if show else 100)
        self.tree.column("status", width=120 if show else 134)
        if show:
            self.globe.pack(side="left", fill="y", before=self.tree, padx=(0, 10))
            self.globe.draw()
        else:
            self.globe.stop_spin()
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
            self.city[k][0]
            if k
            else ((row[5] or "Unmapped").split(",")[0][:24] if row else "Listening")
        )
        if self.a.rec.error or not self.a.rec.running:
            self.live.config(text="●  Live paused", fg=RED)
            return
        blocked = row and row[4] == "Blocked"
        self.live.config(
            text=("●  Blocked · " if blocked else "●  Live · ") + detail,
            fg=RED if blocked else GREEN,
        )

    def ranked(self):
        return sorted(
            (self.a.times[name], name, k)
            for k, (name, cc) in self.city.items()
            if k in self.match_keys and self.a.times.get(name) is not None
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
        self.refresh(True)

    def sort_column(self, key):
        if key not in ("#0", "country", "time", "ping"):
            return
        current, desc = self.a.server_sort
        self.a.server_sort = (
            (key, False) if current != key else (None, False) if desc else (key, True)
        )
        self.refresh(True)

    def ordered(self, order):
        key, reverse = self.a.server_sort
        for col, title in self.headings.items():
            suffix = ("  ▼" if reverse else "  ▲") if col == key else ""
            label = title + suffix
            if self.tree.heading(col, "text") != label:
                self.tree.heading(col, text=label)
        if key is None:
            return

        def value(pair):
            k = pair[0]
            name, cc = self.city[k]
            if key == "#0":
                return name.casefold()
            if key == "country":
                return COUNTRIES.get(cc, cc).casefold()
            if key == "time":
                local = zones.local_time(k)
                return local.hour * 60 + local.minute if local else None
            return self.a.times.get(name)

        values = {pair: value(pair) for pair in order}
        present = [pair for pair in order if values[pair] is not None]
        missing = [pair for pair in order if values[pair] is None]
        order[:] = sorted(present, key=values.get, reverse=reverse) + missing

    def click(self, e):
        if self.tree.identify_region(e.x, e.y) == "heading":
            col = self.tree.identify_column(e.x)
            if col:
                self.sort_column("#0" if col == "#0" else self.tree.column(col, "id"))
            return "break"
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

    def row_state(self, k):
        state = self.current[k]
        tag = self.base_tags[k]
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
        return tag, status

    def toggle(self, k):
        if k in self.edits:
            del self.edits[k]
        else:
            self.edits[k] = self.current[k] != "on"
        if (
            self.mode.get() == "Pending"
            or k not in self.base_tags
            or self.tree.parent(k)
        ):
            self.refresh()
            return
        tag, status = self.row_state(k)
        self.tree.item(k, image=self.row_icon(k), tags=(tag,))
        self.tree.set(k, "status", status)
        self.update_footer(len(self.filtered))
        if self.a.show_globe:
            self.globe.request_draw()

    def bulk(self, block):
        self.edits.clear()
        for key in self.city:
            if self.current[key] != ("on" if block else "off"):
                self.edits[key] = block
        self.clear_filters()
        if not block and not self.known:
            self.note.config(
                text="Pending blocks cleared. Active rules could not be verified."
            )

    def history(self, redo=False):
        app = self.a
        source, target = (
            (app.redo_steps, app.undo_steps)
            if redo
            else (app.undo_steps, app.redo_steps)
        )
        if not source or app.writing:
            return
        target.append(self.edits.copy())
        self.edits.clear()
        self.edits.update(source.pop())
        app.draft_snapshot = self.edits.copy()
        self.refresh()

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
        self.base_tags = {}
        w.delete(*w.get_children())
        query = self.q.get().strip().casefold()
        count = 0
        country_name = self.country_filter.get()
        mode = self.mode.get()
        night = self.night.get()
        starred = self.starred.get()
        simple = (
            country_name == "All countries"
            and mode == "All servers"
            and not night
            and not starred
        )
        self.active_filters = not simple or bool(query)
        if simple and not query:
            order = self.entries.copy()
        else:
            order = [
                (k, region)
                for k, region in self.entries
                if self.matches(k, region, query, country_name, mode, night, starred)
            ]
        self.match_keys = {k for k, _ in order}
        for block, btn in self.actions.items():
            title = (
                ("Block shown" if block else "Open shown")
                if self.active_filters
                else ("Block All" if block else "Unblock All")
            )
            btn.config(text=title, state="normal" if order else "disabled")
        if self.active_filters:
            self.clear_button.pack(side="right", padx=4)
        else:
            self.clear_button.pack_forget()
        ranked = self.ranked()
        if len(ranked) > 3 and not self.a.ping_run:
            self.fast.pack(side="right")
        else:
            self.fast.pack_forget()
        if query != self.last_query:
            self.search_folds.clear()
            self.last_query = query
        if self.a.group_countries and not query and simple:
            self.fold.config(
                text="Expand all" if self.multi <= self.a.collapsed else "Collapse all"
            )
            if not self.fold.winfo_manager():
                self.fold.pack(side="right", padx=4)
        else:
            self.fold.pack_forget()
        if (
            self.a.ping_run
            or self.a.times
            or self.a.group_countries
            or self.active_filters
        ):
            self.info.pack(fill="x", pady=(0, 8), before=self.scroll)
        else:
            self.info.pack_forget()
        self.best.config(
            text=(
                "Testing ping… Results appear as locations reply."
                if self.a.ping_run
                else f"Lowest test ping   •   {ranked[0][1]}   /   {ranked[0][0]:.1f} ms"
                if ranked
                else "No ping results for this view"
                if self.active_filters and self.a.times
                else "No provider replies. Try Test Ping again."
                if self.a.times
                else "Night   •   2–7 AM local time"
                if night
                else "Check to block   •   Right-click for options"
            )
        )
        priority = {k: i for i, (_, _, k) in enumerate(ranked)}
        order.sort(
            key=lambda x: (
                x[0] not in self.favorites,
                priority.get(x[0], len(priority)),
                COUNTRIES.get(self.city[x[0]][1], self.city[x[0]][1]),
                self.city[x[0]][0],
            )
        )
        self.ordered(order)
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

            self.filtered.append(k)
            parent = (
                "@" + cc
                if self.a.group_countries
                and match_country
                and cc in self.multi
                and simple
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
            self.base_tags[k] = "stripe" if count % 2 else "plain"
            tag, status = self.row_state(k)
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
                values=(region, country, ping, self.local(k), status),
                tags=(tag,),
            )
            count += 1
        if not count:
            w.insert(
                "",
                "end",
                iid="empty",
                text="   No matches. Clear filters or try Test Ping."
                if mode in ("Has ping", "No reply", "Under 100 ms")
                else "   No matches. Clear filters.",
            )
        if w.exists(focus) and focus:
            w.focus(focus)
        w.yview_moveto(0 if top else pos)
        if self.a.show_globe:
            keys = self.visible_cities()
            if (
                keys
                and (
                    (query and len(keys) == 1)
                    or (country_name != "All countries" and top)
                )
                and keys[0] in PLACES
            ):
                self.globe.center(keys[0])
            else:
                self.globe.draw()
        self.update_footer(count)

    def show_pending(self, event=None):
        if not self.edits:
            return
        self.clearing = True
        self.starred.set(False)
        self.night.set(False)
        self.country_filter.set("All countries")
        self.q.set("")
        self.mode.set("Pending")
        self.clearing = False
        self.refresh(True)

    def update_footer(self, count):
        app = self.a
        if app.draft_snapshot != self.edits:
            app.undo_steps.append(app.draft_snapshot)
            del app.undo_steps[:-40]
            app.redo_steps.clear()
            app.draft_snapshot = self.edits.copy()
        self.undo_btn.configure(
            state="normal" if app.undo_steps and not app.writing else "disabled"
        )
        if app.redo_steps and not app.writing:
            if not self.redo_btn.winfo_manager():
                self.redo_btn.pack(
                    side="right", before=self.undo_btn, ipady=5, padx=(5, 0)
                )
        else:
            self.redo_btn.pack_forget()
        n = len(self.edits)
        hidden = len(self.edits.keys() - self.match_keys)
        self.summary.config(
            cursor="hand2" if n else "", fg="#ffcc83" if hidden else INK
        )
        count = f"{count} of {len(self.city)}" if self.active_filters else count
        self.summary.config(
            text=f"{count} locations    •    "
            + (
                f"{n} pending change" + ("s" if n != 1 else "")
                if n
                else "No pending changes"
            )
            + (f"   ·   {hidden} hidden" if hidden else "")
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
            else "Stop the ping test or wait for it to finish before applying."
            if n and self.a.ping_run
            else "Stop Live to review and apply your changes."
            if n and self.a.rec
            else "Click the count above to see every pending change."
            if hidden
            else "Checked servers are blocked after you apply changes."
        )
        self.reset_btn.config(state="normal" if n else "disabled")
        can_apply = n and self.known and not self.a.rec and not self.a.ping_run
        self.apply_btn.config(state="normal" if can_apply else "disabled")
        # Browsing and filtering do not invalidate an already prepared preview.
        if (
            can_apply
            and self.cache
            and self.cache[0] is self.a.rules
            and self.cache[1] == self.path
            and self.cache[2] == self.edits
        ):
            return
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
        app = self.a
        if (
            app.draft_path != self.path
            or app.draft_snapshot != self.edits
            or app.writing
            or any(
                not step.keys() <= self.city.keys()
                for step in app.undo_steps + app.redo_steps
            )
        ):
            app.undo_steps.clear()
            app.redo_steps.clear()
            app.draft_snapshot = self.edits.copy()
            app.draft_path = self.path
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
