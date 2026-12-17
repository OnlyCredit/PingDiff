from .selector import Selector, COUNTRIES, GOLD
from . import windowing, probes
from . import attempts, updates, __version__
import tkinter as tk
from tkinter import (
    ttk as t,
    messagebox as msg,
    filedialog as files,
    simpledialog as ask,
)
import os, sys, threading, logging, tempfile, ctypes, copy
from datetime import timedelta
from .store import is_ping_target, Store, FIELDS, HOSTS, Path, datetime, now, json, csv, export, address
from . import regions, theme, game, firewall as fw, recorder, zones

BG = "#101114"
PANEL = "#17171b"
RED = "#ff626e"
DIM = "#ababba"
WHITE = "#fafafa"
PAGES = [
    "Overview",
    "Servers",
    "Ping history",
    "Server Explorer",
    "Connection log",
    "Firewall",
    "Settings",
    "Servers",
]
EVENTS = "Time|Remote IP|Port|Protocol|Decision|Executable|Catalog match|Service"


def label(parent, text, size=10, color=DIM, bold=False, bg=BG, **opts):
    w = tk.Label(
        parent,
        text=text,
        bg=bg,
        fg=color,
        font=("Segoe UI", size, "bold" if bold else "normal"),
        anchor="w",
        **opts,
    )
    w.pack(fill="x", pady=3)
    return w


def bar(p):
    f = t.Frame(p)
    f.pack(fill="x", pady=5)
    return f


def btn(p, text, fn, accent=False):
    w = t.Button(
        p, text=text, command=fn, style="Accent.TButton" if accent else "TButton"
    )
    w.pack(side="left", padx=(0, 6), ipady=3)
    return w


def field(p, title, value="", options=None, width=14, locked=False):
    f = t.Frame(p)
    f.pack(side="left", padx=(0, 9))
    label(f, title, 9)
    v = tk.StringVar(value=value)
    w = (
        t.Entry(f, textvariable=v, width=width)
        if options is None
        else t.Combobox(
            f,
            values=options,
            textvariable=v,
            width=width,
            state="readonly" if locked else "normal",
        )
    )
    w.pack(ipady=3)
    return v


class Grid:
    def __init__(self, p, headers, rows=(), height=5, grow=True):
        self.keys = headers.split("|")
        f = t.Frame(p)
        f.pack(fill="both", expand=grow, pady=6)
        self.w = w = t.Treeview(
            f,
            columns=list(range(len(self.keys))),
            show="headings",
            height=height,
            selectmode="extended",
        )
        for i, k in enumerate(self.keys):
            w.heading(str(i), text=k, anchor="w")
            width = (
                168
                if k
                in (
                    "Last seen",
                    "Last reply",
                    "Time",
                    "Observed",
                    "Remote IP",
                    "Address",
                    "Target",
                    "Catalog match",
                    "Program",
                    "Service",
                )
                else max(76, len(k) * 8 + 25)
            )
            w.column(str(i), width=width, minwidth=width)
        for axis, side, fill in [("x", "bottom", "x"), ("y", "right", "y")]:
            s = t.Scrollbar(
                f,
                orient="horizontal" if axis == "x" else "vertical",
                command=getattr(w, axis + "view"),
            )
            s.pack(side=side, fill=fill)
            w.configure(**{axis + "scrollcommand": s.set})
        w.pack(fill="both", expand=True)
        w.tag_configure("stripe", background="#1b1b20")
        self.fill(rows)

    def fill(self, rows):
        self.data = list(rows)
        w = self.w
        w.delete(*w.get_children())
        for i, r in enumerate(self.data):
            w.insert(
                "",
                "end",
                iid=str(i),
                values=[
                    "—"
                    if x is None or x == ""
                    else round(x, 2)
                    if isinstance(x, float)
                    else x
                    for x in r
                ],
                tags=("stripe" if i % 2 else "",),
            )
        if not self.data:
            w.insert("", "end", iid="none", values=["No data"])

    def selected(self):
        r = [self.data[int(i)] for i in self.w.selection() if i != "none"]
        if not r:
            raise ValueError("Select one or more rows first.")
        return r

    def save(self, all_rows=None):
        path = files.asksaveasfilename(
            defaultextension=".csv", filetypes=[("CSV", "*.csv"), ("JSON", "*.json")]
        )
        if path:
            export(
                path,
                self.keys,
                self.selected()
                if self.data and self.w.selection()
                else all_rows()
                if all_rows
                else self.data,
            )


def plot(p, values, title):
    c = tk.Canvas(p, height=108, bg=PANEL, highlightthickness=0)
    c.pack(fill="x", pady=8)

    def draw(e):
        c.delete("all")
        c.create_text(
            16, 18, text=title, fill=DIM, anchor="w", font=("Segoe UI", 10, "bold")
        )
        if not values:
            c.create_text(16, 66, text="No measurements yet", fill=WHITE, anchor="w")
            return
        step = (e.width - 32) / len(values)
        for i, v in enumerate(values):
            x = 16 + i * step
            y = 94 - 47 * v / max(1, max(values))
            c.create_rectangle(
                x, y, x + step * 0.81, 96, fill=RED if v else "#44444b", outline=""
            )
            if step > 28:
                c.create_text(x + step * 0.4, y - 9, text=str(round(v, 1)), fill=WHITE)

    c.bind("<Configure>", draw)


class App:
    def __init__(self, root, path, test=False):
        self.root = root
        self.s = s = Store(path)
        self.query = ""
        self.times = {}
        self.ping_run = None
        self.live_start = 0
        self.rec = None
        self.busy = False
        self.checking = False
        self.rule_error = None
        self.writing = False
        self.rule_message = "Firewall not checked"
        self.rules = None
        self.pending = []
        self.location_edits = {}
        self.inflight = None
        self.undo_steps = []
        self.redo_steps = []
        self.draft_snapshot = {}
        self.draft_path = None
        self.filters = ["", "", "", "", False]
        self.is_admin = bool(ctypes.windll.shell32.IsUserAnAdmin())
        self.test = test
        root.title("PingDiff   /   " + __version__)
        root.geometry("1240x790")
        root.minsize(1100, 660)
        self.theme = theme.Theme(root)
        # Skip the Windows maximize/restore transition for this window only.
        if sys.platform == "win32":
            try:
                hwnd = ctypes.c_void_p(ctypes.windll.user32.GetParent(root.winfo_id()))
                flag = ctypes.c_int(1)
                ctypes.windll.dwmapi.DwmSetWindowAttribute(
                    hwnd, 3, ctypes.byref(flag), ctypes.sizeof(flag)
                )
            except OSError:
                pass
        if icon := theme.icon_path():
            root.iconbitmap(default=icon)
            root.iconbitmap(icon)
            root.after_idle(theme.set_window_icon, root, icon)
        root.configure(bg=BG)
        root.protocol("WM_DELETE_WINDOW", self.close)
        if not test:
            root.report_callback_exception = self.error
        self.layout = windowing.WindowLayout(root, s, test)
        body = self.layout.body
        nav = tk.Frame(body, bg=BG, padx=32)
        nav.pack(fill="x")
        tk.Label(nav, image=self.theme.art["logo"], bg=BG).pack(
            side="left", padx=(0, 9)
        )
        tk.Label(
            nav, text="PINGDIFF", fg=WHITE, bg=BG, font=("Bahnschrift", 16, "bold")
        ).pack(side="left", padx=(0, 32))
        self.buttons = [None] * len(PAGES)
        for i in (7, 6):
            tab = tk.Frame(nav, bg=BG, pady=0)
            tab.pack(side="left", padx=9)
            b = tk.Button(
                tab,
                text=PAGES[i],
                command=lambda i=i: self.go(i) if self.active != i else None,
                font=("Segoe UI Semibold", 11),
                relief="flat",
                bd=0,
                cursor="hand2",
                activebackground=BG,
                activeforeground=WHITE,
                padx=4,
                pady=17,
                highlightthickness=0,
            )
            b.pack(pady=(0, 3))
            self.buttons[i] = b
        tk.Frame(body, bg="#2b2d32", height=1).pack(fill="x")
        self.stopping = False
        self.exit_after_stop = False
        self.auto_session = False
        self.watch_busy = False
        self.manual_pause = False
        self.collapsed = None
        self.group_countries = False
        self.last_apply = ""
        self.show_globe = False
        self.update_info = None
        self.updating = False
        self.update_button = t.Button(
            nav, command=self.get_update, style="Accent.TButton"
        )
        self.ind = tk.Label(
            nav, text="", bg=BG, fg=DIM, font=("Segoe UI", 10, "bold"), cursor="hand2"
        )
        self.ind.pack(side="right")
        self.ind.bind("<Button-1>", lambda _: self.go(4))
        self.status = label(body, "", 9, DIM, padx=32, pady=2)
        self.status.pack_configure(side="bottom")
        self.page = t.Frame(body, padding=(32, 13, 32, 0))
        self.page.pack(fill="both", expand=True)
        self.server_scroll = 0.0
        self.server_filters = None
        self.server_sort = (None, False)
        self.go(7)
        root.bind("<Control-f>", self.focus_search, add="+")
        root.bind("<Control-z>", self.history_key, add="+")
        root.bind("<Control-y>", self.history_key, add="+")
        if not test:
            if self.s.get("auto_update", "1") == "1":
                root.after(1400, self.check_updates)
            if not self.s.get("game"):
                root.after(500, self.detect_install)
            root.after(300, self.refresh_rules)
            root.after(2500, self.tick)
            if (s.path / "connection-audit.txt").exists():
                self.status.config(
                    text="Saved Live session found. Start Live checks for recovery, or use Settings to restore auditing."
                )

    def error(self, typ, e, tb):
        logging.error("Application error", exc_info=(typ, e, tb))
        msg.showerror("PingDiff", str(e)[:650])

    def job(self, work, done, title, quiet=False, on_error=None):
        if self.busy:
            raise ValueError("Wait for the current operation to finish.")
        self.busy = True
        self.status.config(text=title)

        def finish(result, err):
            self.busy = False
            self.status.config(text="Ready" if not err else title + "  •  unavailable")
            if err:
                if on_error:
                    on_error()
                if quiet:
                    self.walltext.set("Unavailable")
                    return
                raise err
            done(result)

        def run():
            try:
                result = work()
            except Exception as e:
                logging.exception(title)
                self.root.after(0, finish, None, e)
            else:
                self.root.after(0, finish, result, None)

        threading.Thread(target=run, daemon=True).start()

    def history_key(self, event):
        if (
            self.active != 7
            or self.root.grab_current()
            or event.widget.winfo_class() in ("Entry", "TEntry", "TCombobox", "Text")
        ):
            return
        self.picker.history(event.keysym.lower() == "y")
        return "break"

    def focus_search(self, event):
        if self.active == 7 and not self.root.grab_current():
            entry = self.picker.search_entry
            entry.focus_set()
            entry.selection_range(0, "end")
            return "break"

    def go(self, i, advanced=False):
        if i == 1:
            i = 7
        if getattr(self, "active", None) == 7:
            view = self.picker
            self.server_scroll = view.tree.yview()[0]
            self.server_filters = tuple(
                v.get()
                for v in (
                    view.q,
                    view.country_filter,
                    view.mode,
                    view.starred,
                    view.night,
                )
            )
        if getattr(self, "active", None) == 4 and self.log_timer is not None:
            self.page.after_cancel(self.log_timer)
            self.log_timer = None
        self.active = i
        if self.rec and not self.stopping and i != 7:
            self.ind.config(
                text="●  Live"
                if self.rec.running and not self.rec.error
                else "●  Live paused"
            )
        for j, b in enumerate(self.buttons):
            if b is None:
                continue
            selected = j == (6 if i in (0, 2, 3, 4, 5) else i)
            b.config(bg=BG, fg=WHITE if selected else DIM)
            b.master.config(bg=RED if selected else BG)
        for w in self.page.winfo_children():
            w.destroy()
        header = t.Frame(self.page)
        header.pack(fill="x", pady=(0, 10))
        self.page_header = header
        if i == 7:
            tk.Label(header, bg=BG, image=self.theme.art["wave"], bd=0).place(
                relx=0.39, rely=0.5, anchor="center"
            )
            header.configure(height=72)
            header.pack_propagate(False)
        title_row = header
        if i == 7:
            title_row = t.Frame(header)
            title_row.pack(side="left", anchor="n")
            t.Label(
                header,
                text="Compare ping and choose which servers to allow.",
                style="Muted.TLabel",
            ).place(x=2, y=48)
        tk.Label(
            title_row, text=PAGES[i], font=("Bahnschrift", 25, "bold"), bg=BG, fg=WHITE
        ).pack(side="left")
        if i == 7:
            self.fire_badge = tk.Label(title_row, bg=BG, font=("Segoe UI", 10))
            self.fire_badge.pack(side="left", padx=16)
        if not self.busy:
            self.status.config(text="")
        if not hasattr(self, "walltext"):
            self.walltext = tk.StringVar(value="Unchecked")
        [
            self.home,
            self.select_locations,
            self.multi,
            self.explorer,
            self.connections,
            self.wall,
            self.settings,
            self.select_locations,
        ][i]()

    def select_locations(self):
        self.picker = Selector(self)
        if self.server_scroll:
            self.picker.tree.yview_moveto(self.server_scroll)
        if self.ping_run:
            self.picker.ping_button.config(text="Stop test")

    def home(self):
        s = self.s
        m = s.rows(
            "select * from latency where mean is not null and method=?",
            s.get("method", "TCP 443"),
        )
        f = bar(self.page)
        for i, (name, value, sub) in enumerate(
            [
                (
                    "LOWEST MEAN",
                    m[0][0] if m else "No replies",
                    f"{m[0][1]} ms • {m[0][-1]}" if m else "Run a latency test",
                ),
                (
                    "EXPLORER",
                    f"{s.rows('select count(*) from catalog')[0][0]:,}",
                    "Catalog records",
                ),
                ("FIREWALL", "", "PingDiff rules enabled"),
            ]
        ):
            f.columnconfigure(i, weight=1, uniform="cards")
            c = tk.Frame(f, bg=PANEL, padx=14, pady=10)
            c.grid(row=0, column=i, sticky="ew", padx=(0, 8))
            label(c, name, 9, RED, True, PANEL)
            v = label(c, value, 15, WHITE, True, PANEL)
            if i == 3:
                v.config(textvariable=self.walltext)
            label(c, sub, 9, DIM, False, PANEL)
        hours = [
            (datetime.now() - timedelta(hours=i)).strftime("%Y-%m-%d %H")
            for i in reversed(range(12))
        ]
        counts = dict(
            s.rows(
                "select substr(stamp,1,13),count(*) from events where stamp>=? group by 1",
                hours[0],
            )
        )
        plot(
            self.page,
            [counts.get(h, 0) for h in hours],
            "CONNECTION EVENTS    /    Last 12 hours, oldest to current",
        )
        label(
            self.page,
            "Favorites    /    "
            + (
                "   •   ".join(
                    a or b
                    for a, b in s.rows(
                        "select city,address from catalog where favorite=1 order by id desc limit 5"
                    )
                )
                or "Star records in Server Explorer"
            ),
        )
        label(
            self.page,
            "Recently discovered    /    "
            + (
                "   •   ".join(
                    r[0]
                    for r in s.rows(
                        "select address from catalog where status='Observed' order by id desc limit 4"
                    )
                )
                or "No recorded endpoints"
            ),
        )
        label(self.page, "Recent observations", 12, WHITE, True)
        Grid(
            self.page,
            EVENTS,
            s.rows("select * from events order by rowid desc limit 50"),
        )

    def open_location(self, city):
        self.go(7)
        self.picker.clear_filters()
        self.picker.q.set(city)

    def stop_ping(
        self, message="Test stopped. Previous results restored.", closing=False
    ):
        run = self.ping_run
        if run is None:
            return
        run.stopped.set()
        self.ping_run = None
        self.busy = False
        self.times = run.previous
        if not closing:
            if self.active == 7:
                self.picker.ping_button.config(text="Test Ping")
                self.picker.refresh()
            self.status.config(text=message)

    def test_cities(self):
        from .pings import PingRun
        from time import monotonic

        if self.ping_run:
            self.stop_ping()
            return
        if self.busy:
            self.status.config(text="Finish the current operation before testing ping.")
            return
        picker = self.picker
        preferred = {
            picker.city[k][0]: i for i, k in enumerate(picker.visible_cities())
        }
        run = PingRun(HOSTS, preferred)
        run.previous = self.times
        self.times = {}
        self.ping_run = run
        self.busy = True
        picker.ping_button.config(text="Stop test")
        picker.refresh()
        self.status.config(text=f"Testing ping   ·   0 of {run.total} locations")

        def poll():
            if run is not self.ping_run:
                return
            try:
                batch = run.collect()
                self.times.update(batch)
                count = len(run.results)
                expired = count < run.total and monotonic() >= run.deadline
                if expired:
                    run.stopped.set()
                if count == run.total or expired:
                    self.s.measure_many(run.results, None)
                else:
                    if batch:
                        self.status.config(
                            text=f"Testing ping   ·   {count} of {run.total} locations"
                        )
                        if self.active == 7:
                            view = self.picker
                            if view.mode.get() in (
                                "Has ping",
                                "Under 100 ms",
                                "No reply",
                            ):
                                view.refresh()
                            else:
                                for k in view.visible_cities():
                                    name = view.city[k][0]
                                    if name in batch:
                                        ms = batch[name]
                                        view.tree.item(k, image=view.row_icon(k))
                                        view.tree.set(
                                            k,
                                            "ping",
                                            f"{ms:.1f} ms"
                                            if ms is not None
                                            else "No reply",
                                        )
                    self.root.after(75, poll)
                    return
            except Exception:
                self.stop_ping("Ping test failed. Previous results restored.")
                raise
            self.ping_run = None
            self.busy = False
            if self.active == 7:
                self.picker.ping_button.config(text="Test Ping")
                self.picker.refresh()
            replies = sum(ms is not None for ms in self.times.values())
            self.status.config(
                text=(f"{replies} replies · {run.total-count} unfinished. Test again to retry." if expired else
                      f"{replies} of {run.total} tests replied. No target = no provider test. Game ping may differ.")
            )

        try:
            run.start()
        except Exception:
            self.stop_ping()
            raise
        self.root.after(40, poll)

    def live_text(self):
        if not self.rec:
            return "Live detection is off"
        if not self.rec.running or self.rec.error:
            return "Live paused • stop and restart Live"
        row = self.s.latest_game(self.live_start)
        if not row:
            return "Listening for cod.exe…"
        stamp, ip, port, proto, result, location, role, count = row
        endpoint = f"[{ip}]" if ":" in ip else ip
        hint = (
            "Possible sign-in"
            if role.startswith("Possible auth")
            else location or "Unmapped"
        )
        return f"{stamp[-8:]}  {result}  {proto.upper()}  {endpoint}:{port}   •   {hint[:38]}   •   {count} event{'s' if count != 1 else ''}"

    def number(self, key, lo, hi, default):
        n = ask.askinteger(
            "PingDiff",
            key.title(),
            initialvalue=self.s.get(key, default),
            minvalue=lo,
            maxvalue=hi,
        )
        if n is not None:
            self.s.set(key, n)
            self.go(self.active, True)

    def clocks(self):
        w = tk.Toplevel(self.root)
        w.title("Local clocks • time-zone estimates only")
        windowing.center_dialog(self.root, w, 600, 540)
        self.theme.window(w)
        label(w, "   02–06 local time is a planning heuristic. Population is unknown.")
        Grid(
            w,
            "Place|Time|02–06 local",
            [
                (city, x.strftime("%H:%M"), "Yes" if 2 <= x.hour < 6 else "No")
                for k, (_, city, _) in regions.LOCATIONS.items()
                if (x := zones.local_time(k))
            ],
            12,
        )

    def multi(self):
        btn(bar(self.page), "‹ Servers", lambda: self.go(7))
        s = self.s
        label(
            self.page,
            "Lowest Ping Finder    /    Provider targets and individual IPs only. TCP measures connection time to port 443.",
        )
        f = bar(self.page)
        targets = {
            f"{v}   /   {k}": (k, v)
            for k, v in sorted(HOSTS.items(), key=lambda x: x[1])
        }
        target = field(
            f, "Target or IP", s.get("mpip") or next(iter(targets)), list(targets), 39
        )
        city = field(f, "Region / city", s.get("mpcity"), width=18)
        method = field(
            f, "Method", s.get("method", "TCP 443"), ["TCP 443", "ICMP"], 10, True
        )

        def resolve(*_):
            if target.get() in targets:
                city.set(targets[target.get()][1])
                method.set("ICMP" if targets[target.get()][0] in probes.ECHO else "TCP 443")

        target.trace_add("write", resolve)
        resolve()
        if hasattr(self, "next_target"):
            host, name = self.next_target
            del self.next_target
            target.set(host)
            city.set(name)
            if host in HOSTS and host != s.get("mpip"):
                method.set("ICMP" if host in probes.ECHO else "TCP 443")

        def value():
            host = address(targets.get(target.get(), (target.get(),))[0])
            if "/" in host or not city.get().strip():
                raise ValueError("Enter one IP and a city. Ranges cannot be tested.")
            return city.get().strip(), host, method.get()

        def prefer():
            for k, v in zip(("mpcity", "mpip", "method"), value()):
                s.set(k, v)
            self.status.config(text="Preferred target saved")

        count = int(s.get("samples", 4))

        def run():
            name, host, kind = value()
            s.set("method", kind)

            def work():
                try:
                    return [
                        x if x >= 0 else None
                        for x in (fw.tcp if kind != "ICMP" else probes.echo if host in probes.ECHO else fw.ping)(host, count)
                    ], ""
                except Exception:
                    logging.exception("Probe failed")
                    return [], "Test failed • check DNS or network permissions"

            def done(r):
                s.measure(name, host, *r, method=kind)
                if self.active == 2:
                    self.next_target = (host, name)
                    self.go(2)
                self.status.config(
                    text=host
                    + "    /    "
                    + (
                        r[1]
                        or (
                            "No reply"
                            if not any(x is not None for x in r[0])
                            else "Test saved"
                        )
                    )
                )

            self.job(work, done, "Testing " + host + " …")

        f = bar(self.page)
        btn(f, "Run test", run, True)
        btn(f, "Save preference", prefer)
        btn(f, f"{count} samples", lambda: self.number("samples", 2, 20, 4))
        btn(f, "Compare / refresh", lambda: draw())
        label(
            self.page,
            "Mean per test in ms    •    Jitter uses consecutive replies. Fail % counts missing replies or failed TCP attempts.",
        )
        ranks = Grid(
            self.page,
            "Region|Mean|Min|Max|Jitter|Fail %|Tests|Last reply|Method",
            height=3,
        )
        chart = t.Frame(self.page)
        chart.pack(fill="x")
        history = Grid(
            self.page,
            "Region|Target|Time|Mean|Min|Max|Jitter|Fail %|Result|Method",
            height=3,
        )

        def draw(*_):
            kind = method.get()
            ranks.fill(
                s.rows(
                    "select * from latency where method=? order by mean is null,mean",
                    kind,
                )
            )
            history.fill(
                s.rows("select * from mp where method=? order by rowid desc", kind)
            )
            for w in chart.winfo_children():
                w.destroy()
            plot(
                chart,
                [
                    r[3]
                    for r in history.data
                    if r[0] == city.get().strip() and r[3] != None
                ][:24][::-1],
                f"{city.get()}    /    {kind} • Last 24 successful test means (ms)",
            )

        def select(e):
            a, b, *_ = history.selected()[0]
            target.set(b)
            city.set(a)
            draw()

        history.w.bind("<Double-1>", select)
        method.trace_add("write", draw)
        city.trace_add("write", draw)
        draw()

    def explorer(self):
        s = self.s
        from collections import Counter

        providers = {
            "aws": "AWS",
            "azure": "Azure",
            "gcp": "Google Cloud",
            "do": "DigitalOcean",
            "oci": "Oracle Cloud",
            "vultr": "Vultr",
            "i3d": "i3D.net",
            "linode": "Linode",
            "demonware": "Demonware",
            "cod": "Community list",
        }

        def provider(x):
            return providers.get(x.lower(), x or "Unknown")

        def options(k):
            return [""] + [
                x
                for (x,) in s.rows(
                    f"select distinct {k} from catalog where {k}!='' order by 1"
                )
            ]

        searchbar = f = bar(self.page)
        q, src, kind, team, fav = self.filters
        saved = getattr(self, "browse_options", ("", "", "All entries"))
        query = field(f, "Find IP, city or country", q, width=24)
        region = field(f, "Region", saved[0], options("region"), 15, True)
        vendor = field(
            f,
            "Provider",
            saved[1],
            [""] + sorted(set(map(provider, options("provider")[1:]))),
            14,
            True,
        )
        evidence = field(f, "Evidence", kind, options("status"), 14, True)
        star = tk.BooleanVar(value=fav)
        t.Checkbutton(
            f, variable=star, text="★ Favorites", command=lambda: search()
        ).pack(side="left", pady=(19, 0))
        f = bar(self.page)
        source = field(f, "Source", src, options("source"), 19, True)
        group = field(f, "Group", team, options("team"), 12, True)
        fields = [query, source, evidence, group]
        mode = field(
            f,
            "Show",
            saved[2],
            ["All entries", "Individual IPs", "IP ranges", "Ping targets"],
            14,
            True,
        )
        actions = t.Frame(f)
        actions.pack(side="left", pady=(19, 0))
        btn(actions, "Search", lambda: search(), True)
        btn(actions, "Reset", lambda: reset())
        btn(actions, "Import", self.import_list)
        btn(actions, "Export", lambda: save())
        style = t.Style()
        style.configure("Browse.Treeview", rowheight=34, font=("Segoe UI", 10))
        style.map(
            "Browse.Treeview",
            background=[("selected", "#792536")],
            foreground=[("selected", WHITE)],
        )
        f = bar(self.page)
        btn(f, "Add", lambda: self.edit())
        btn(f, "Edit", lambda: self.edit(g.selected()[0]))
        btn(f, "★ Favorite", lambda: change("favorite=1-favorite"))
        btn(f, "Group", lambda: change("team=?"))
        btn(f, "Test IP", lambda: test())
        btn(f, "Firewall →", lambda: stage())
        btn(f, "Stage all results", lambda: stage(True))
        btn(f, "Select page", lambda: g.w.selection_set(g.w.get_children()))
        foot = t.Frame(self.page)
        foot.pack(side="bottom", fill="x", pady=2)
        btn(foot, "‹ Back", lambda: show(-1))
        btn(foot, "Next ›", lambda: show(1))
        info = label(foot, "")
        detail = label(
            self.page,
            "",
            10,
            WHITE,
            False,
            PANEL,
            padx=10,
            pady=5,
            justify="left",
            height=2,
        )
        detail.pack_configure(side="bottom")
        body = t.Frame(self.page)
        body.pack(fill="both", expand=True)
        left = t.Frame(body, width=248)
        left.pack(side="left", fill="y", padx=(0, 12))
        left.pack_propagate(False)
        right = t.Frame(body)
        right.pack(side="left", fill="both", expand=True)
        total = label(left, "Locations", 11, WHITE, True)
        title = label(right, "", 11, WHITE, True)
        loc = self.locations = Grid(left, "Location|Rows", height=3)
        loc.w.configure(style="Browse.Treeview", selectmode="browse", takefocus=True)
        loc.w.column("0", width=167, minwidth=110)
        loc.w.column("1", width=60, minwidth=50, anchor="e")
        g = self.catalog = Grid(
            right,
            "ID|Address|City|Country|Region|Provider|Source|Evidence|★|Group",
            height=3,
        )
        g.w.configure(
            style="Browse.Treeview",
            displaycolumns=("8", "1", "2", "5", "7", "6", "4", "3", "9"),
        )
        for col, width in enumerate([0, 184, 121, 80, 115, 112, 148, 129, 35, 100]):
            g.w.column(str(col), width=width, minwidth=width)
        g.w.heading("1", text="IP / network / host")
        g.w.heading("7", text="Entry type")
        g.w.bind(
            "<Double-1>",
            lambda e: (
                self.edit(g.selected()[0])
                if g.w.identify_row(e.y) not in ("", "none")
                else None
            ),
        )
        for k, color in [
            ("Observed", "#61e2bb"),
            ("Community", "#f4bd76"),
            ("Candidate", "#d6acff"),
            ("Infrastructure", "#ced8ee"),
            ("Target", "#7dc4ff"),
        ]:
            g.w.tag_configure(k, foreground=color)
        results = []
        matches = []
        keys = []
        page = 0
        sortby = None
        reverse = False
        current = getattr(self, "browse_city", None)

        def entry(r):
            if is_ping_target(r[1], r[6]):
                return "Ping target"
            if r[7] == "Observed":
                return "Observed IP"
            return {
                "Community": "Community",
                "Candidate": "Candidate",
                "Infrastructure": "Provider",
            }.get(r[7], r[7]) + (" range" if "/" in r[1] else " IP")

        def describe(*_):
            selected = [int(i) for i in g.w.selection() if i != "none"]
            if not selected:
                text = "Select a location on the left, then an address. Ctrl or Shift selects multiple rows.\nCounts include overlapping records. A range or observed IP does not confirm a match server."
            else:
                r = g.data[selected[0]]
                text = (
                    f"{len(selected)} selected    •    {r[1]}    •    {entry(r)}    •    {provider(r[5])}\n"
                    + "    /    ".join(
                        x
                        for x in [r[2] or "Location unknown", r[3], r[4], r[6], r[9]]
                        if x
                    )
                )
            detail.config(text=text)

        g.w.bind("<<TreeviewSelect>>", describe)

        def show(step):
            nonlocal page
            page = max(0, min(page + step, (len(results) - 1) // 500))
            g.fill(results[page * 500 : page * 500 + 500])
            for i, r in enumerate(g.data):
                vals = list(r)
                vals[2] = r[2] or "Unmapped"
                vals[5] = provider(r[5])
                vals[7] = entry(r)
                vals[8] = "★" if r[8] else ""
                g.w.item(
                    str(i),
                    values=vals,
                    tags=(
                        "stripe" if i % 2 else "",
                        "Target" if is_ping_target(r[1], r[6]) else r[7],
                    ),
                )
            if not results:
                g.w.set("none", "1", "No matches")
            g.w.yview_moveto(0)
            info.config(
                text=f"   {len(results):,} records    /    Page {page + 1} of {max(1, (len(results) + 499) // 500)}    •    Click column titles to sort"
            )
            describe()

        def display():
            nonlocal results, page
            page = 0
            results = [r for r in matches if current is None or (r[2], r[3]) == current]
            if sortby is not None:
                results.sort(
                    key=lambda r: (
                        provider(r[5])
                        if sortby == 5
                        else entry(r)
                        if sortby == 7
                        else r[sortby]
                    ),
                    reverse=reverse,
                )
            name = (
                "All locations"
                if current is None
                else " · ".join(x for x in (current[0] or "Unmapped", current[1]) if x)
            )
            count = len({provider(r[5]) for r in results if r[5] and r[5] != "cod"})
            title.config(
                text=f"{name}    /    {len(results):,} records    •    {count} known providers"
            )
            show(0)

        def order(col):
            nonlocal sortby, reverse
            reverse = not reverse if col == sortby else False
            sortby = col
            display()

        for col in range(1, 10):
            g.w.heading(str(col), command=lambda col=col: order(col))

        def choose(*_):
            nonlocal current
            sel = loc.w.selection()
            if sel and keys[int(sel[0])] != current:
                current = keys[int(sel[0])]
                self.browse_city = current
                display()

        loc.w.bind("<<TreeviewSelect>>", choose)

        def search(*_, keep=False):
            nonlocal matches, current, keys
            self.filters = [v.get().strip() for v in fields] + [star.get()]
            reg, vend, typ = region.get(), vendor.get(), mode.get()
            self.browse_options = (reg, vend, typ)
            matches = [
                r
                for r in s.search(*self.filters)
                if (not reg or r[4] == reg)
                and (not vend or provider(r[5]) == vend)
                and (
                    typ == "All entries"
                    or typ == "Individual IPs"
                    and "/" not in r[1]
                    and not is_ping_target(r[1], r[6])
                    or typ == "IP ranges"
                    and "/" in r[1]
                    or typ == "Ping targets"
                    and is_ping_target(r[1], r[6])
                )
            ]
            matches.sort(
                key=lambda r: (
                    not r[8],
                    not r[2],
                    r[2],
                    not is_ping_target(r[1], r[6]),
                    "/" in r[1],
                    r[5],
                )
            )
            counts = Counter((r[2], r[3]) for r in matches)
            keys = [None] + sorted(counts, key=lambda k: (not k[0], k[0].lower(), k[1]))
            if not keep or current not in keys:
                current = None
            self.browse_city = current
            total.config(text=f"Locations    /    {sum(bool(k[0]) for k in counts)}")
            loc.fill(
                [("All locations", f"{len(matches):,}")]
                + [
                    (
                        " · ".join(v for v in [k[0] or "Unmapped", k[1]] if v),
                        f"{counts[k]:,}",
                    )
                    for k in keys[1:]
                ]
            )
            idx = str(keys.index(current))
            loc.w.selection_set(idx)
            loc.w.see(idx)
            display()

        def reset():
            for v in fields + [region, vendor]:
                v.set("")
            mode.set("All entries")
            star.set(False)
            search()

        for widget in self.page.winfo_children():
            for frame in widget.winfo_children():
                for child in frame.winfo_children():
                    if isinstance(child, t.Combobox):
                        child.bind("<<ComboboxSelected>>", search)

        def change(sql):
            sel = g.selected()
            args = []
            if sql == "team=?":
                name = ask.askstring("Group", "Group name • leave blank to ungroup")
                if name is None:
                    return
                args = [name.strip()]
            with s.db:
                s.db.executemany(
                    "update catalog set " + sql + " where id=?",
                    [(*args, r[0]) for r in sel],
                )
            self.go(3)

        def save():
            path = files.asksaveasfilename(
                defaultextension=".json",
                filetypes=[("JSON", "*.json"), ("CSV", "*.csv")],
            )
            if path:
                export(
                    path,
                    FIELDS,
                    [
                        r[1:]
                        for r in (
                            g.selected() if g.w.selection() and results else results
                        )
                    ],
                )

        def test():
            row = g.selected()[0]
            if "/" in row[1]:
                raise ValueError("Choose a single IP or provider target.")
            self.next_target = (row[1], row[2] or row[3] or row[1])
            self.go(2)

        def stage(all_results=False):
            rows = results if all_results else g.selected()
            addrs = [x[1] for x in rows if not is_ping_target(x[1], x[6])]
            if not addrs:
                raise ValueError("Choose IP addresses or networks. Ping targets are for testing only.")
            excluded = len(rows) - len(addrs)
            if (
                addrs
                and self.pending
                and msg.askyesno(
                    "Staging", "Add to existing staged addresses? Choose No to replace."
                )
            ):
                addrs += self.pending
            self.pending = list(dict.fromkeys(addrs))
            if excluded:
                self.status.config(text=f"Skipped {excluded} ping targets.")
            self.go(5)

        for w in searchbar.winfo_children():
            for child in w.winfo_children():
                child.bind("<Return>", search)
        search(keep=True)

    def edit(self, row=None):
        w = tk.Toplevel(self.root)
        self.theme.window(w)
        w.title("Catalog record")
        w.grab_set()
        owned = (
            row
            and self.s.rows("select origin from catalog where id=?", row[0])[0][0]
            is None
        )
        label(
            w,
            "  Edit as a new candidate to preserve the source."
            if row and not owned
            else "  Unverified candidate",
        )
        vs = [
            field(bar(w), k.title(), row[i + 1] if row else "", width=46)
            for i, k in enumerate(FIELDS[:6])
        ]

        def save():
            d = dict(zip(FIELDS, [v.get().strip() for v in vs]))
            d["address"] = address(d["address"])
            d["source"] = d["source"] or "Manual"
            if owned:
                with self.s.db:
                    self.s.db.execute(
                        "update catalog set address=?,city=?,country=?,region=?,provider=?,source=? where id=?",
                        (*d.values(), row[0]),
                    )
                self.s.index = None
            else:
                self.s.add([d])
            w.destroy()
            self.browse_options = ("", "", "All entries")
            self.browse_city = None
            self.filters = ["", "", "", "", False]
            self.go(3)

        btn(bar(w), "Save candidate", save, True)

    def import_list(self):
        path = files.askopenfilename(filetypes=[("Server lists", "*.json *.csv")])
        if path:
            with open(path, encoding="utf-8-sig", newline="") as f:
                data = (
                    json.load(f)
                    if path.lower().endswith(".json")
                    else list(csv.DictReader(f))
                )
            for r in data:
                r["source"] = r.get("source") or Path(path).name
            self.s.add(data)
            self.browse_options = ("", "", "All entries")
            self.browse_city = None
            self.filters = ["", "", "Candidate", "", False]
            self.go(3)

    def frequencies(self):
        w = tk.Toplevel(self.root)
        self.theme.window(w)
        w.title("PingDiff • Previously observed addresses")
        windowing.center_dialog(self.root, w, 940, 500)
        label(
            w,
            "   Game events, not match counts. Addresses can belong to sign-in, chat or other services.",
        )
        Grid(
            w,
            "Remote IP|Allowed|Blocked|First seen|Last seen|Catalog match",
            self.s.frequencies(),
            height=10,
        )

    def connection_check(self, selected=None):
        import webbrowser

        w = tk.Toplevel(self.root)
        self.theme.window(w)
        windowing.center_dialog(self.root, w, 930, 710)
        w.minsize(860, 650)
        w.title("PingDiff   /   Data center checks")
        body = t.Frame(w, padding=16)
        body.pack(fill="both", expand=True)
        label(body, "Did COD connect to a data center?", 16, WHITE, True)
        label(
            body,
            "Choose the location you tried. Leave unknown numbers blank. For game events, start Live before you queue.",
        )
        f = bar(body)
        cities = sorted(
            {
                r[0]
                for r in self.s.rows("select distinct city from catalog where city!=''")
            }
        )
        value = self.s.get("last_attempt_city", "")
        if self.active == 7:
            visible = self.picker.visible_cities()
            if len(visible) == 1 and visible[0] in self.picker.city:
                value = self.picker.city[visible[0]][0]
        city = field(
            f,
            "Location tried",
            selected or value,
            [selected] if selected else cities,
            24,
            bool(selected),
        )
        ping = field(f, "In-game ping (ms)", width=18)
        limit = field(f, "Searching under (ms)", width=19)
        actions = bar(body)
        failed = btn(actions, "COD error", lambda: record("COD error"), True)
        success = btn(actions, "Connected", lambda: record("Connected"))
        btn(
            actions,
            "Activision status ↗",
            lambda: webbrowser.open("https://support.activision.com/onlineservices"),
        )
        status = label(
            body,
            "Checks are read-only. A location you tried may differ from where COD placed you.",
        )
        detail = tk.Text(
            body,
            height=13,
            wrap="word",
            font=("Segoe UI", 10),
            bg=PANEL,
            fg=WHITE,
            relief="flat",
            padx=12,
            pady=8,
        )
        detail.pack(fill="x")
        g = Grid(
            body,
            "Time|Location tried|Outcome|COD ms|Search ms|Provider ms|Blocked UDP",
            height=3,
        )
        data = []

        def display(*_):
            if not data or not g.w.selection():
                return
            row = data[int(g.w.selection()[0])]
            detail.config(state="normal")
            detail.delete("1.0", "end")
            detail.insert("end", attempts.describe(row, data))
            detail.config(state="disabled")

        g.w.bind("<<TreeviewSelect>>", display)

        def refresh():
            data[:] = [
                row
                for row in attempts.history(self.s)
                if not selected or row[2] == selected
            ]
            g.fill(
                [
                    (stamp, name, out, ms, cap, d["ping"], d["blocked"])
                    for stamp, out, name, ms, cap, live, d in data
                ]
            )
            if data:
                g.w.selection_set("0")
                display()
            else:
                detail.insert(
                    "end",
                    "No checks saved yet.\n\nWhen the game shows the data center message, click COD error.\nOnce a connection works, click Connected for a comparison.\n\nUse the COD ping field for actual latency only. The search limit is a separate number.\nChecks use the listed provider target when available, plus two websites.\nA successful website test cannot confirm that matchmaking is online.",
                )
                detail.config(state="disabled")

        def record(out):
            if self.busy:
                status.config(text="Wait for the current test to finish.")
                return
            name = city.get().strip()
            if not name:
                name = "Unknown"
            name = next((n for n in cities if n.casefold() == name.casefold()), name)

            def number(v):
                x = v.get().strip()
                if not x:
                    return None
                if not x.isdecimal() or len(x) > 5:
                    raise ValueError("Use milliseconds or leave the field blank.")
                return int(x)

            ms, cap = number(ping), number(limit)
            stamp = now()
            since = (datetime.fromisoformat(stamp) - timedelta(minutes=2)).isoformat(
                " ", timespec="seconds"
            )
            live = (
                "Off"
                if not self.rec
                else "On"
                if self.rec.running and not self.rec.error
                else "Interrupted"
            )
            ranges = {
                r[0]
                for r in self.s.rows(
                    "select address,source from catalog where city=? and status in ('Community','Infrastructure')",
                    name,
                )
                if not is_ping_target(r[0], r[1])
            }
            path = self.s.get("game") or ""
            self.s.set("last_attempt_city", name)
            status.config(
                text="Checking connection evidence… You may close this window."
            )
            for b in [failed, success]:
                b.config(state="disabled")

            def work():
                import sqlite3, time
                from contextlib import closing

                if live == "On":
                    time.sleep(2.2)
                with closing(sqlite3.connect(self.s.path / "studio.db")) as db:
                    events = db.execute(
                        "select * from events where stamp between ? and ? and program='cod.exe' collate nocase and protocol='udp' collate nocase",
                        (since, stamp),
                    ).fetchall()
                return attempts.check(name, ranges, path, events)

            def done(d):
                attempts.save(self.s, stamp, out, name, ms, cap, live, d)
                if self.active == 7:
                    self.picker.refresh()
                if not w.winfo_exists():
                    return
                for b in [failed, success]:
                    b.config(state="normal")
                ping.set("")
                limit.set("")
                status.config(
                    text="Saved locally. Select any row below to compare checks."
                )
                refresh()

            self.job(work, done, "Checking data center connection…")

        refresh()

    def connections(self):
        label(
            self.page,
            "Use Start Live to record game connections. This log also includes sign-ins and background services.",
        )
        f = bar(self.page)
        btn(f, "Stop Live" if self.rec else "Start Live", self.toggle, True)
        btn(f, "Frequent addresses", self.frequencies)
        btn(f, "COD checks", self.connection_check)
        btn(
            f,
            "Export",
            lambda: self.loggrid.save(lambda: self.s.connection_rows(self.query)),
        )
        btn(f, "Open files", lambda: os.startfile(self.s.path))
        search = bar(self.page)
        v = field(search, "Search events", self.query, width=38)
        self.log_pages = [None]
        self.log_next = None
        self.log_revision = None
        self.log_timer = None

        def navigate(older):
            if older and self.log_next is not None:
                self.log_pages.append(self.log_next)
            elif not older and len(self.log_pages) > 1:
                self.log_pages.pop()
            self.logs()

        self.log_count = t.Label(search, style="Muted.TLabel")
        self.log_count.pack(side="left", padx=12)
        self.log_older = t.Button(
            search, text="Older  ›", command=lambda: navigate(True)
        )
        self.log_older.pack(side="right", ipady=3)
        self.log_newer = t.Button(
            search, text="‹  Newer", command=lambda: navigate(False)
        )
        self.log_newer.pack(side="right", padx=6, ipady=3)
        self.loggrid = Grid(self.page, EVENTS)

        def refresh(*_):
            if self.log_timer is not None:
                self.page.after_cancel(self.log_timer)
            self.query = v.get()
            self.log_pages = [None]
            self.log_timer = self.page.after(160, self.logs)

        v.trace_add("write", refresh)
        self.logs()

    def logs(self, automatic=False):
        if self.active != 4:
            return
        if automatic:
            if (
                self.log_timer is not None
                or len(self.log_pages) > 1
                or self.loggrid.w.yview()[0] > 0
            ):
                return
        elif self.log_timer is not None:
            self.page.after_cancel(self.log_timer)
            self.log_timer = None
        revision = self.s.rows("select max(rowid) from events")[0][0]
        if automatic and self.log_revision == revision:
            return
        self.log_revision = revision
        rows = self.s.connection_rows(self.query, self.log_pages[-1], 251)
        self.log_next = rows[249][0] if len(rows) > 250 else None
        self.loggrid.fill(row[1:] for row in rows[:250])
        self.loggrid.w.yview_moveto(0)
        self.log_newer.config(state="normal" if len(self.log_pages) > 1 else "disabled")
        self.log_older.config(state="normal" if self.log_next else "disabled")
        offset = (len(self.log_pages) - 1) * 250
        self.log_count.config(
            text=f"Events {offset + 1}–{offset + min(250, len(rows))}"
            if rows
            else "No matching events"
        )

    def detect_install(self):
        def found(result):
            if result and not self.s.get("game"):
                platform, path = result
                self.s.set("platform", platform)
                self.s.set("game", path)
                if self.active == 7:
                    self.picker.path = path
                    self.picker.sync()
                if self.active == 6:
                    self.go(6)
                self.status.config(
                    text=f"Found cod.exe via {platform}. Change it in Settings."
                )

        def worker():
            result = game.discover()
            self.root.after(0, found, result)

        threading.Thread(target=worker, daemon=True).start()

    def watch_game(self):
        if self.watch_busy or self.s.get("auto_live") != "1":
            return
        self.watch_busy = True

        def worker():
            try:
                result = game.running()
            except Exception:
                logging.exception("Checking game status")
                result = None
            try:
                self.root.after(0, self.game_state, result)
            except (tk.TclError, RuntimeError):
                # The app may have closed while Windows was listing processes.
                self.watch_busy = False

        threading.Thread(target=worker, daemon=True).start()

    def game_state(self, running):
        self.watch_busy = False
        if self.s.get("auto_live") != "1" or running is None:
            return
        if not running:
            self.manual_pause = False
        if self.busy or self.writing or getattr(self, "stopping", False):
            return
        if running and not self.rec and not self.manual_pause:
            if hasattr(self, "root") and self.root.grab_current():
                return
            self.manual_pause = True
            self.toggle(automatic=True)
        elif not running and self.rec and self.auto_session:
            try:
                self.toggle(automatic=True)
            except Exception:
                self.auto_session = False
                raise

    def set_auto_live(self, var):
        if var.get() and not msg.askokcancel(
            "Auto Live",
            "While PingDiff is open, check for cod.exe and record when it runs? Windows connection auditing is enabled system-wide during recording. PingDiff restores the previous audit settings when the game exits.",
        ):
            var.set(False)
        self.s.set("auto_live", "1" if var.get() else "0")
        self.manual_pause = False
        if not var.get() and self.auto_session and self.rec:
            self.toggle(automatic=True)

    def stop_live(self, automatic=False):
        import queue

        if self.stopping:
            return
        self.stopping = True
        if not automatic:
            self.manual_pause = True
        self.auto_session = False
        self.ind.config(text="     ●   Stopping Live…", fg=DIM)
        rec = self.rec
        replies = queue.SimpleQueue()

        def stop():
            try:
                rec.stop()
            except Exception as error:
                logging.exception("Stopping Live")
                replies.put(error)
            else:
                replies.put(None)

        def finish():
            try:
                error = replies.get_nowait()
            except queue.Empty:
                self.root.after(80, finish)
                return
            self.stopping = False
            if error is not None:
                self.exit_after_stop = False
                self.ind.config(text="     ●   Retry Stop Live", fg=RED)
                raise error
            self.rec = None
            self.ind.config(text="", fg=DIM)
            if self.exit_after_stop:
                self.exit_after_stop = False
                self.close()
            else:
                self.update_live_controls()

        threading.Thread(target=stop, daemon=True).start()
        self.root.after(80, finish)

    def toggle(self, automatic=False):
        if self.busy and not self.rec:
            raise ValueError("Wait for the current operation to finish.")
        if self.rec:
            self.stop_live(automatic)
            return
        else:
            if not self.is_admin:
                raise ValueError(
                    "Close PingDiff, right-click PingDiff.exe and choose Run as administrator to start live detection."
                )
            if not automatic and not msg.askokcancel(
                "Record connections",
                "Temporarily enable success and failure auditing for Windows Filtering Platform connections system-wide? The Security log may grow. Stop to restore the previous flags.",
            ):
                return
            self.live_start = self.s.rows("select coalesce(max(rowid),0) from events")[
                0
            ][0]
            s = copy.copy(self.s)
            revision = self.s.catalog_revision()
            cached = getattr(self, "live_index", None)
            if cached is not None and cached[0] == revision:
                s.index = cached[1]
            else:
                s.index = None
                s.find("127.0.0.1")
                self.live_index = revision, s.index
            r = recorder.Recorder(
                str(s.path), {game.EXE}, game.folder_hint(s.get("game")), s
            )
            r.start()
            self.rec = r
            self.auto_session = automatic
            self.ind.config(text="     ●   Live", fg="#58dbb0")
        self.update_live_controls()

    def update_live_controls(self):
        if self.active == 4:
            self.go(4)
        elif self.active == 7:
            view = self.picker
            view.live_button.config(text="Stop Live" if self.rec else "Start Live")
            if self.rec:
                view.update_live()
            else:
                view.globe.live = None
                if self.show_globe:
                    view.globe.request_draw()
            view.update_footer(len(view.filtered))

    def tick(self):
        self.watch_game()
        minute = datetime.now().minute
        if self.active == 7 and getattr(self, "clock_minute", None) != minute:
            self.picker.clock()
            self.clock_minute = minute
        if self.rec and not self.stopping:
            if not self.rec.running:
                self.ind.config(text="     ●   Recorder stopped", fg=RED)
            if self.rec.error:
                self.status.config(text=self.rec.error)
            if self.active == 7:
                self.picker.update_live()
            if self.active == 4 and not self.loggrid.w.selection():
                self.logs(automatic=True)
            if self.active == 0:
                self.go(0)
        self.root.after(3500, self.tick)

    def copy_rule_error(self):
        if self.rule_error:
            self.root.clipboard_clear()
            self.root.clipboard_append(self.rule_error)
            self.status.config(text="Copied firewall diagnostic.")

    def refresh_rules(self, deadline_ms=16000, completed=None, expected=None):
        import time, queue

        if self.checking:
            return
        if self.writing or (self.busy and self.rules is not None):
            self.status.config(text="Retry after the current operation finishes.")
            return
        initial_read = self.rules is None and not self.rule_error and not completed
        self.checking = True
        self.rule_error = None
        self.rules = None
        self.rule_message = "Reading firewall rules…"
        self.walltext.set("Reading…")
        if self.active == 7:
            if self.inflight:
                self.fire_badge.config(text="●   Checking changes", fg=GOLD)
                self.picker.update_footer(len(self.picker.filtered))
            elif initial_read and not self.picker.known:
                self.fire_badge.config(text="●   Checking firewall", fg=GOLD)
                self.picker.update_footer(len(self.picker.filtered))
            else:
                self.picker.sync()
        elif self.active == 5:
            self.go(5)
        replies = queue.SimpleQueue()
        deadline = time.monotonic() + deadline_ms / 1000

        def read():
            try:
                try:
                    rows = fw.current()
                except (ConnectionError, BlockingIOError, TimeoutError):
                    if deadline - time.monotonic() < 2:
                        raise
                    time.sleep(.25)
                    rows = fw.current()
                # Normalize the read-back here so large rule sets don't stall Tk.
                verified = expected is not None and fw.same_rules(rows, expected)
                replies.put((rows, None, verified))
            except Exception as e:
                logging.exception("Reading PingDiff firewall rules")
                replies.put((None, e, False))

        def poll():
            try:
                rows, error, verified = replies.get_nowait()
            except queue.Empty:
                if time.monotonic() < deadline:
                    self.root.after(12 if expected is not None else 25, poll)
                    return
                rows, error, verified = None, TimeoutError(), False
                logging.warning("Firewall check deadline reached")
            self.checking = False
            self.rules = rows
            if self.inflight:
                # Reconcile both the submitted choices and any newer edits.
                # Selector.sync removes only choices confirmed by Windows.
                _, _, submitted = self.inflight
                self.inflight = None
                # Shared ranges can intentionally leave a city partially blocked.
                # A verified plan is complete. Keep any newer edits separate.
                if not verified:
                    for key, want in submitted.items():
                        self.location_edits.setdefault(key, want)
            if completed:
                completed(verified if expected is not None else rows)
            if error is not None:
                self.rule_message, self.rule_error = fw.read_error(error, self.is_admin)
                self.walltext.set("Unavailable")
            else:
                self.rule_message = f"{len(rows)} managed rules"
                self.walltext.set(str(sum(x["enabled"] == "True" for x in rows)))
            if self.active == 5:
                self.go(5)
            elif self.active == 7:
                self.picker.sync()

        threading.Thread(target=read, daemon=True).start()
        self.root.after(12 if expected is not None else 25, poll)

    def wall(self):
        label(
            self.page,
            "Outbound UDP    /    Apply changes between matches to avoid disconnecting.",
            10,
            RED,
            True,
        )
        label(
            self.page,
            "Allow replaces matching PingDiff entries. Broader blocks may still win. Rules persist after closing PingDiff.",
        )
        f = bar(self.page)
        btn(f, "Refresh rules", self.refresh_rules)
        if self.rule_error:
            btn(f, "Copy error", self.copy_rule_error)
        btn(f, "Enable", lambda: toggle("True"))
        btn(f, "Disable", lambda: toggle("False"))
        btn(f, "Restore previous", lambda: restore())
        btn(f, "Emergency disable all", lambda: toggle("False", True), True)
        label(
            self.page,
            "Staged from Explorer    /    "
            + str(len(self.pending))
            + " IPs or ranges    •    "
            + (self.s.get("game") or "Choose cod.exe in Settings"),
        )
        f = bar(self.page)
        for a in ["Allow", "Block"]:
            btn(f, a + " staged", lambda a=a: propose(a))
        btn(f, "Clear staging", lambda: (self.pending.clear(), self.go(5)))
        label(
            f,
            "   "
            + (
                self.rule_message
                if self.rules is None
                else str(len(self.rules)) + " managed rules"
            ),
        )
        grid = Grid(
            self.page,
            "Name|Action|Enabled|Program|Addresses",
            [
                (r["name"], r["action"], r["enabled"], r["program"], len(r["ips"]))
                for r in self.rules or []
            ],
        )

        def ready():
            if self.rules is None:
                raise ValueError(
                    "Refresh rules first. Administrator access may be required."
                )
            return self.rules

        def propose(a):
            path = self.s.get("game")
            if not Path(path).is_file() or Path(path).name.lower() != "cod.exe":
                raise ValueError("Select cod.exe in Settings first.")
            self.preview(fw.plan(ready(), a, self.pending, path))

        def toggle(v, all_rules=False):
            new = copy.deepcopy(ready())
            ids = None if all_rules else [r[0] for r in grid.selected()]
            for x in new:
                if ids is None or x["name"] in ids:
                    x["enabled"] = v
            self.preview(new)

        def restore():
            ready()
            rows = self.s.rows(
                "select config from snapshots order by rowid desc limit 1"
            )
            if not rows:
                raise ValueError("No previous configuration saved.")
            self.preview(json.loads(rows[0][0]))

        btn(bar(self.page), "Inspect addresses", lambda: self.preview(ready(), True))
        grid.w.bind("<Double-1>", lambda e: self.preview(ready(), True))

    def preview(self, new, view=False, locations=""):
        if not view and (self.rec or self.busy or self.checking):
            self.status.config(
                text="Stop Live and wait for background tasks before applying changes."
            )
            return
        old = self.rules
        if not view:
            removed, added = fw.changes(old, new)
            if not removed and not added:
                msg.showinfo(
                    "PingDiff", "These rules already match. No firewall changes needed."
                )
                return
        w = tk.Toplevel(self.root)
        self.theme.window(w)
        windowing.center_dialog(self.root, w, 860, 610)
        w.title(
            "PingDiff   /   Review changes"
            if locations
            else "PingDiff   /   Firewall rules"
        )
        w.bind("<Escape>", lambda event: w.destroy())
        w.grab_set()
        label(
            w,
            "   Changing servers during a match may disconnect you. Apply between matches. Changes affect all network profiles.",
            10,
            RED,
            True,
        )

        staged = self.location_edits.copy() if locations else None

        def commit():
            if self.rules is not old or (
                staged is not None and self.location_edits != staged
            ):
                w.destroy()
                self.status.config(
                    text="Your selection or rules changed. Review them again before applying."
                )
                return
            if self.busy or self.rec or self.checking:
                raise ValueError("Stop recording and wait for background tasks first.")
            if not self.is_admin:
                raise ValueError("Run as administrator to apply.")
            w.destroy()
            import time

            started = time.perf_counter()
            self.last_apply = ""
            self.rules = None
            self.writing = True
            self.undo_steps.clear()
            self.redo_steps.clear()
            self.rule_message = "Applying firewall changes…"
            self.walltext.set("Unchecked")
            if locations:
                self.inflight = (self.picker.path, self.picker.current.copy(), staged)
                self.location_edits.clear()
                self.draft_snapshot = {}
                self.picker.sync()
            else:
                self.go(5)

            def apply():
                import sqlite3
                from types import SimpleNamespace

                db = sqlite3.connect(self.s.path / "studio.db", timeout=10)
                try:
                    return fw.apply(SimpleNamespace(db=db), old, new)
                finally:
                    db.close()

            def recheck():
                self.writing = False
                self.refresh_rules()

            def success(method):
                self.writing = False

                def verified(matches):
                    seconds = time.perf_counter() - started

                    if not matches:
                        self.status.config(
                            text="Could not verify changes. Check Settings → Firewall before playing."
                        )
                        return
                    self.last_apply = f"Applied in {seconds:.2f} s"
                    self.status.config(
                        text=f"{self.last_apply}   •   {method}   •   Verified"
                    )

                self.status.config(text="Verifying saved rules…")
                self.refresh_rules(completed=verified, expected=new)

            self.job(
                apply,
                success,
                f"Applying changes… {len(old) - len(removed)} rules unchanged",
                on_error=recheck,
            )

        f = bar(w)
        btn(f, "Close", w.destroy)
        if not view:
            btn(f, "I am outside a match  •  Apply", commit, True)
        box = tk.Text(w, bg=PANEL, fg=WHITE, wrap="word")
        scroll = t.Scrollbar(w, command=box.yview)
        scroll.pack(side="right", fill="y")
        box.config(yscrollcommand=scroll.set)
        box.pack(fill="both", expand=True)

        def details():
            box.config(state="normal")
            box.insert(
                "end",
                "CURRENT\n"
                + json.dumps(old, indent=2)
                + ("" if view else "\n\nPROPOSED\n" + json.dumps(new, indent=2)),
            )
            box.config(state="disabled")
            if locations:
                more.destroy()

        if locations:
            box.config(
                font=("Segoe UI", 11),
                padx=20,
                pady=14,
                bd=0,
                highlightthickness=0,
                spacing3=2,
            )
            box.tag_configure("heading", font=("Bahnschrift", 17, "bold"), spacing3=8)
            box.tag_configure(
                "block",
                foreground=RED,
                font=("Segoe UI Semibold", 12),
                spacing1=12,
                spacing3=6,
            )
            box.tag_configure(
                "open",
                foreground="#64ddbb",
                font=("Segoe UI Semibold", 12),
                spacing1=12,
                spacing3=6,
            )
            box.tag_configure("muted", foreground=DIM, font=("Segoe UI", 10))
            box.tag_configure(
                "alert",
                foreground="#ffc36c",
                font=("Segoe UI Semibold", 11),
                spacing1=8,
            )
            picker = self.picker
            hidden = len(staged.keys() - picker.match_keys)
            remaining = sum(not picker.is_blocked(k) for k in picker.city)
            box.insert(
                "end",
                f"Review {len(staged)} location change"
                + ("s" if len(staged) != 1 else "")
                + "\n",
                "heading",
            )
            if hidden:
                box.insert(
                    "end",
                    f"{hidden} outside your current filters. All changes below will be applied.\n",
                    "alert",
                )
            if not remaining:
                box.insert(
                    "end",
                    "Every listed location is marked for blocking. Matchmaking may fail.\n",
                    "alert",
                )
            for flag, title, tag in (
                (False, "Unblock", "open"),
                (True, "Block", "block"),
            ):
                rows = {}
                for key, want in staged.items():
                    if want == flag:
                        name, cc = picker.city[key]
                        rows.setdefault(COUNTRIES.get(cc, cc or "Other"), []).append(
                            name
                        )
                if rows:
                    box.insert(
                        "end", f"{title}   ·   {sum(map(len, rows.values()))}\n", tag
                    )
                    for country, names in sorted(rows.items()):
                        box.insert("end", country + "    ", "muted")
                        box.insert("end", ", ".join(sorted(names)) + "\n")
            for line in locations.splitlines():
                if line.startswith("Excluded "):
                    box.insert("end", line + "\n", "alert")
            box.insert("end", "\nGame    " + self.s.get("game") + "\n", "muted")
            box.insert(
                "end",
                "Rules stay active after closing PingDiff. Shared networks and other firewall rules can affect access.\n\n",
                "muted",
            )
            box.config(state="disabled")
            more = btn(f, "Show rule details", details)
        else:
            details()

    def check_updates(self, manual=False):
        import queue

        if self.updating:
            return
        self.updating = True
        if manual:
            self.status.config(text="Checking GitHub…")
        replies = queue.SimpleQueue()

        def worker():
            try:
                replies.put((updates.check(), None))
            except Exception as exc:
                replies.put((None, exc))

        def poll():
            try:
                info, err = replies.get_nowait()
            except queue.Empty:
                self.root.after(150, poll)
                return
            self.updating = False
            if err:
                if manual:
                    self.status.config(text="Could not check GitHub. Try again later.")
                return
            self.update_info = info
            if info:
                self.update_button.config(text="Update to " + info[0])
                self.update_button.pack(side="right", padx=14, pady=8)
                if manual:
                    self.status.config(
                        text="Update available. Select the new version at the top."
                    )
            else:
                self.update_button.pack_forget()
                if manual:
                    self.status.config(
                        text="PingDiff " + __version__ + " is up to date."
                    )

        threading.Thread(target=worker, daemon=True).start()
        self.root.after(150, poll)

    def get_update(self):
        info = self.update_info
        if not info:
            return
        if self.busy:
            self.status.config(text="Wait for the current task to finish.")
            return
        if getattr(sys, "frozen", False):
            if self.rec:
                self.status.config(text="Stop Live before updating.")
                return

            def installed(dest):
                self.update_button.pack_forget()
                self.update_info = None
                note = (
                    "Reopen PingDiff to use the update."
                    if dest == Path(sys.executable)
                    else f"Windows locked this EXE. Close it and open {dest}"
                )
                msg.showinfo("Verified update", note)

            self.job(
                lambda: updates.install(info, sys.executable),
                installed,
                "Verifying and installing update…",
            )
            return
        path = files.asksaveasfilename(
            title="Save verified PingDiff update as a new file",
            initialfile="PingDiff-" + info[0] + ".exe",
            defaultextension=".exe",
            filetypes=[("Windows app", "*.exe")],
        )
        if not path:
            return

        def saved(dest):
            msg.showinfo(
                "Verified download",
                f"Saved {dest}\n\nClose this version and open the new EXE. Your settings stay on this PC.",
            )

        self.job(
            lambda: updates.download(info, path),
            saved,
            "Downloading and verifying PingDiff…",
        )

    def settings(self):
        s = self.s
        if len(windowing.screens()) > 1:
            btn(
                self.page_header, "Move to next display", self.layout.move
            ).pack_configure(side="right")
        layout = t.Frame(self.page)
        layout.pack(fill="both", expand=True, pady=(5, 0))
        layout.columnconfigure(0, weight=1, uniform="col")
        layout.columnconfigure(1, weight=1, uniform="col")

        def section(row, col, title, icon):
            frame = tk.Frame(
                layout,
                bg=PANEL,
                padx=18,
                pady=14,
                highlightthickness=1,
                highlightbackground="#2b303a",
            )
            frame.grid(
                row=row,
                column=col,
                sticky="nsew",
                padx=(0, 7) if col == 0 else (7, 0),
                pady=(0, 12),
            )
            label(
                frame,
                " " + title,
                14,
                WHITE,
                True,
                bg=PANEL,
                image=self.theme.art[icon],
                compound="left",
            )
            return frame

        def line(parent):
            f = tk.Frame(parent, bg=PANEL)
            f.pack(fill="x", pady=(8, 0))
            return f

        def note(parent, text):
            return label(parent, text, 10, bg=PANEL, justify="left", wraplength=435)

        def switch(parent, title, key, fn=None):
            var = tk.BooleanVar(
                value=s.get(key, "1" if key in ("auto_update", "motion") else "0")
                == "1"
            )

            def save():
                if fn:
                    fn(var)
                else:
                    s.set(key, "1" if var.get() else "0")

            t.Checkbutton(
                parent,
                text=title,
                variable=var,
                command=save,
                style="Panel.TCheckbutton",
            ).pack(anchor="w", pady=3)

        styles = t.Style()
        styles.configure("Panel.TCheckbutton", background=PANEL)
        styles.map("Panel.TCheckbutton", background=[("active", PANEL)])
        game_box = section(0, 0, "Game installation", "servers")
        path = s.get("game")
        note(game_box, path or "Choose your platform and locate cod.exe.")
        platform = tk.StringVar(value=s.get("platform", "Steam"))
        f = line(game_box)
        t.Combobox(
            f,
            textvariable=platform,
            values=game.PLATFORMS,
            state="readonly",
            width=14,
            style="Filter.TCombobox",
        ).pack(side="left", ipady=4, padx=(0, 8))

        def choose(auto):
            location = (
                game.find(platform.get())
                if auto
                else files.askopenfilename(
                    parent=self.root, filetypes=[("Call of Duty", "cod.exe")]
                )
            )
            if location and Path(location).name.lower() == "cod.exe":
                if self.inflight:
                    self.status.config(text="Wait for verification before changing game installations.")
                    return
                if self.location_edits and location != path:
                    if not msg.askokcancel(
                        "Change game",
                        "Changing game installations clears pending choices. Continue?",
                        parent=self.root,
                    ):
                        return
                    self.location_edits.clear()
                    self.undo_steps.clear()
                    self.redo_steps.clear()
                    self.draft_snapshot = {}
                s.set("game", location)
                s.set("platform", platform.get())
                self.go(6)
            elif auto:
                self.status.config(
                    text="Game not found. Click Browse and choose cod.exe."
                )

        btn(f, "Detect game", lambda: choose(True))
        btn(f, "Browse", lambda: choose(False))

        prefs = section(0, 1, "Preferences", "sliders")
        switch(prefs, "Check for updates when PingDiff opens", "auto_update")
        switch(
            prefs, "Start Live when Call of Duty opens", "auto_live", self.set_auto_live
        )

        def motion(var):
            s.set("motion", "1" if var.get() else "0")

        switch(prefs, "Rotate the globe until I interact with it", "motion", motion)

        tools = section(1, 0, "Troubleshooting", "pulse")
        note(tools, "Check recent connections, ping results and firewall rules.")
        for group in [
            [("Connection log", 4), ("Ping history", 2), ("Firewall", 5)],
            [("Explorer", 3), ("Diagnostics", 0), ("COD checks", None)],
        ]:
            f = line(tools)
            for title, page in group:
                btn(
                    f,
                    title,
                    self.connection_check
                    if page is None
                    else lambda page=page: self.go(page),
                )

        data = section(1, 1, "Updates and data", "world")
        note(data, "PingDiff " + __version__ + "    •    Windows")
        f = line(data)
        btn(f, "Check updates", lambda: self.check_updates(True))
        btn(f, "Open data folder", lambda: os.startfile(s.path))

        def sync(rl):
            s.sync(rl)
            if self.active == 6:
                self.go(6)
            self.status.config(text="Catalog updated. Historical ranges retained.")

        btn(
            line(data),
            "Update provider lists",
            lambda: self.job(
                lambda: regions.update(str(s.path)), sync, "Updating server locations…"
            ),
        )

        def recover():
            if self.rec:
                raise ValueError("Stop recording first.")
            if msg.askokcancel(
                "Restore",
                "Only continue if no other instance is recording. Restore the saved connection audit flags?",
            ):
                msg.showinfo(
                    "PingDiff",
                    "Restored."
                    if recorder.restore_stale(s.path)
                    else "No pending recovery.",
                )
                self.go(6)

        if (s.path / "connection-audit.txt").exists() and not self.rec:
            f = bar(self.page)
            btn(f, "Restore audit flags", recover)
            label(f, "Recover Windows auditing after an interrupted recording.")
        else:
            label(
                self.page,
                "Ctrl+F   Search          Ctrl+Z   Undo          Ctrl+Y   Redo          Esc   Clear search filters",
                10,
            )

    def close(self):
        if self.inflight:
            self.status.config(text="Wait for Windows to finish checking your changes.")
            return
        if self.ping_run:
            self.stop_ping(closing=not self.rec)
        if self.busy:
            self.status.config(
                text="Wait for the current operation to finish before closing."
            )
            return
        if self.rec:
            self.exit_after_stop = True
            self.stop_live()
            return
        if not self.test:
            try:
                self.layout.remember()
            except Exception:
                logging.exception("Saving window position")
        self.s.db.close()
        self.root.destroy()


def smoke(path):
    root = tk.Tk()
    root.withdraw()
    errors = []

    def unexpected(*args, **kwargs):
        raise AssertionError("Unexpected dialog")

    ask.askinteger = ask.askstring = msg.askyesno = msg.askokcancel = unexpected
    root.report_callback_exception = lambda typ, e, tb: errors.append(e)
    a = App(root, path, True)
    root.update()
    assert a.active == 7
    view = a.picker
    assert len(view.visible_cities()) == len(view.city)
    view.q.set("Chicago")
    view.bulk(True)
    assert len(a.location_edits) == len(view.city)
    view.toggle("us-chicago")
    assert "us-chicago" not in a.location_edits
    view.bulk(False)
    assert not a.location_edits
    view.toggle("us-virginia")
    view.q.set("Chicago")
    assert view.tree.get_children() == ("us-chicago",)
    view.toggle("us-chicago")
    assert len(a.location_edits) == 2
    view.toggle("us-chicago")
    assert len(a.location_edits) == 1
    view.q.set("")
    a.go(7)
    assert a.picker.tree.set("us-virginia", "status") == "Will block"
    a.picker.reset()
    assert not a.location_edits
    for i in list(range(7)) + [2, 3, 1, 2, 0]:
        a.go(i)
        root.update()
        if i == 3:
            g = a.catalog
            g.w.selection_set("0")
            assert len(g.selected()) == 1
            g.w.selection_add("1")
            assert len(g.selected()) == 2
            for city in ("Chicago", "Dallas"):
                idx = next(
                    i
                    for i, r in enumerate(a.locations.data)
                    if r[0].startswith(city + " ·")
                )
                a.locations.w.selection_set(str(idx))
                root.update()
                assert g.data and all(r[2] == city for r in g.data)
                assert not g.w.selection()
            a.locations.w.selection_set("0")
            root.update()
            assert len({r[2] for r in g.data}) > 1
    assert (
        a.s.rows(
            "select count(*) from catalog where source in ('geomate','cod_server_list')"
        )[0][0]
        == 10331
    )
    a.next_target = ("127.0.0.1", "Loopback")
    a.go(2)
    root.update()
    root.after(130, root.quit)
    root.mainloop()
    if errors:
        raise errors[0]
    a.close()


def main():
    if "--check-audit-read" in sys.argv:
        try:
            recorder.read_flags()
        except PermissionError:
            sys.exit(5)
        except Exception:
            sys.exit(1)
        return
    if "--check-saved-rules" in sys.argv:
        try:
            fw.saved_rules()
        except Exception:
            sys.exit(1)
        return
    if "--smoke" in sys.argv:
        try:
            with tempfile.TemporaryDirectory() as p:
                smoke(p)
        except Exception:
            logging.exception("Smoke test")
            sys.exit(1)
        return
    path = Path(os.environ["LOCALAPPDATA"]) / "PingDiff"
    path.mkdir(exist_ok=True)
    logging.basicConfig(
        filename=path / "pingdiff.log",
        level=logging.INFO,
        format="%(asctime)s %(message)s",
    )
    try:
        ctypes.windll.shell32.SetCurrentProcessExplicitAppUserModelID(
            "OnlyCredit.PingDiff"
        )
        root = tk.Tk()
        root.withdraw()
        root.configure(bg=BG)
        app = App(root, path)
        root.deiconify()
        root.mainloop()
    except Exception as e:
        logging.exception("Startup")
        msg.showerror("PingDiff", str(e))
