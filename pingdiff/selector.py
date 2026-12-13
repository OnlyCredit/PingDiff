"""Location checklist. Changes remain local until the firewall preview is confirmed."""

from collections import defaultdict
from pathlib import Path

import tkinter as tk
from tkinter import ttk as t, messagebox
from . import regions, firewall as fw
from .store import HOSTS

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


def make_plan(old, path, block, release):
    if block & release:
        raise ValueError(
            "Two locations share an address with conflicting changes. Review their ranges in Explorer."
        )
    changed = release | block
    result = []
    for rule in old:
        if not scoped(rule, path):
            result.append(rule)
            continue
        keep = [x for x in rule["ips"] if fw.norm(x) not in changed]
        if keep:
            result.append(dict(rule, ips=keep))
    names = {r["name"] for r in result}
    ips = sorted(block)
    n = 1
    for i in range(0, len(ips), 500):
        while f"PingDiff Locations #{n}" in names:
            n += 1
        result.append(
            dict(
                name=f"PingDiff Locations #{n}",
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
            ("COD error?", self.a.connection_check),
            ("Stop Live" if self.a.rec else "Start Live", self.a.toggle),
        ]:
            t.Button(f, text=title, command=fn).pack(side="left", padx=(0, 8), ipady=4)
        self.info = t.Frame(p)
        self.info.pack(fill="x", pady=(0, 8))
        self.best = t.Label(self.info, text="", style="Muted.TLabel")
        self.best.pack(side="left")
        self.fast = t.Button(self.info, text="Keep fastest 3", command=self.prefer)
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
        entry = t.Entry(f, textvariable=self.q, width=24)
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
            "Simple.Treeview", rowheight=39, font=("Segoe UI", 11), indent=0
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
            columns=("region", "country", "ping", "status"),
            style="Simple.Treeview",
            selectmode="none",
            cursor="hand2",
            height=5,
        )
        for key, title, width in [
            ("#0", "Server location", 270),
            ("region", "Region", 140),
            ("country", "Country", 90),
            ("ping", "Ping", 100),
            ("status", "Block status", 160),
        ]:
            w.heading(key, text=title, anchor="w")
            w.column(key, width=width, minwidth=70)
        for tag, bg, fg in [
            ("plain", "#15151b", INK),
            ("stripe", "#1c1c23", INK),
            ("block", "#421922", "#ff9da8"),
            ("blocked", "#2e171e", "#ff7888"),
            ("clear", "#13332b", GREEN),
            ("partial", "#392d20", GOLD),
        ]:
            w.tag_configure(tag, foreground=fg, background=bg)
        scroll = t.Scrollbar(p, command=w.yview)
        scroll.pack(side="right", fill="y")
        w.configure(yscrollcommand=scroll.set)
        w.pack(fill="both", expand=True)
        w.bind("<Button-1>", self.click)
        w.bind("<space>", self.keyboard)
        w.bind("<Return>", self.keyboard)
        self.q.trace_add("write", lambda *_: self.refresh(True))

    def update_live(self):
        self.live.config(text="Latest game event    •    " + self.a.live_text())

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
        if k in self.city and self.tree.identify_region(e.x, e.y) in ("tree", "cell"):
            self.tree.focus_set()
            self.tree.focus(k)
            self.toggle(k)
        return "break"

    def keyboard(self, e):
        k = self.tree.focus()
        if k in self.city:
            self.toggle(k)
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
        self.best.config(
            text=(
                f"Fastest provider   •   {ranked[0][1]}   /   {ranked[0][0]:.1f} ms      •      {len(ranked)} cities replied"
                if ranked
                else "No provider replies. Try Test Ping again."
                if self.a.times
                else "Click a location to block it. Test Ping sorts responding cities fastest first."
            )
        )
        order = [
            (k, self.regions[reg]) for reg, keys in self.groups.items() for k in keys
        ]
        priority = {k: i for i, (_, _, k) in enumerate(ranked)}
        order.sort(key=lambda x: priority.get(x[0], len(priority)))
        for k, region in order:
            name, cc = self.city[k]
            if query not in f"{name} {cc} {region}".casefold():
                continue
            state = self.current[k]
            tag = "stripe" if count % 2 else "plain"
            status = "No exact block" if self.known else "Unknown"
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
                "",
                "end",
                iid=k,
                text="   " + name,
                image=self.a.theme.boxes[state],
                values=(region, cc, ping, status),
                tags=(tag,),
            )
            count += 1
        if not count:
            w.insert("", "end", iid="empty", text="   No matches. Clear search.")
        if w.exists(focus) and focus:
            w.focus(focus)
        w.yview_moveto(0 if top else pos)
        n = len(self.edits)
        self.summary.config(
            text=f"{count} locations    •    "
            + (
                f"{n} pending change" + ("s" if n != 1 else "")
                if n
                else "No pending changes"
            )
        )
        if self.a.rule_error:
            self.copy_error.pack(side="right", ipady=5, padx=4, before=self.summary)
        else:
            self.copy_error.pack_forget()
        if self.a.rules is None and not self.a.checking:
            self.retry.pack(side="right", ipady=5, padx=4, before=self.summary)
        else:
            self.retry.pack_forget()
        self.note.config(
            text=self.a.rule_message
            if self.a.rules is None
            else "Choose cod.exe in Settings."
            if not self.path
            else "Only exact PingDiff blocks for cod.exe are shown."
        )
        for b in [self.apply_btn, self.reset_btn]:
            b.config(state="normal" if n else "disabled")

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
        self.refresh()

    def apply(self):
        if not self.edits:
            raise ValueError("Click a location to plan a block.")
        if self.a.rules is None:
            raise ValueError(self.a.rule_message + " Changes have not been applied.")
        if not Path(self.path).is_file() or Path(self.path).name.lower() != "cod.exe":
            raise ValueError("Select cod.exe in Settings first.")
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
        new = make_plan(self.a.rules, self.path, block, release)
        self.a.preview(new, locations="\n".join(changes))
