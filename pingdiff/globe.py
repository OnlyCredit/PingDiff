"""Offline orthographic globe. Natural Earth public-domain 1:110m land outlines."""

import json
from time import monotonic
import tkinter as tk
from pathlib import Path
from math import radians, sin, cos, hypot
from functools import lru_cache

DATA = Path(__file__).resolve().parent.parent / "data"
PLACES = json.loads((DATA / "places.json").read_text())


def vector(lat, lon):
    a, b = radians(lat), radians(lon)
    return cos(a) * sin(b), sin(a), cos(a) * cos(b)


@lru_cache(maxsize=1)
def geography():
    land = json.loads((DATA / "land.json").read_text())
    grid = [[(x, y) for x in range(-180, 181, 4)] for y in range(-60, 61, 30)]
    grid += [[(x, y) for y in range(-90, 91, 3)] for x in range(-180, 180, 30)]
    return [
        (color, [vector(y, x) for x, y in line])
        for lines, color in [(grid, "#20354c"), (land, "#517793")]
        for line in lines
    ]


@lru_cache(maxsize=1)
def overview():
    # At overview scale keep coastline vertices about one pixel apart.
    paths = []
    for color, line in geography():
        if len(line) < 3:
            paths.append((color,line))
            continue
        points = [line[0]]
        a,b,c = line[0]
        for x,y,z in line[1:-1]:
            if (x-a)**2+(y-b)**2+(z-c)**2 > .000036:
                points.append((x,y,z))
                a,b,c = x,y,z
        points.append(line[-1])
        paths.append((color,points))
    return paths


@lru_cache(maxsize=1)
def sites():
    return {k: vector(*v) for k, v in PLACES.items()}


class Globe(tk.Canvas):
    def __init__(self, picker):
        super().__init__(
            picker.a.page, bg="#10151f", width=365, height=100, highlightthickness=0
        )
        self.p = picker
        self.lat, self.lon = 22, -62
        self.zoom = 1
        self.points = []
        self.live = None
        self.selected = None
        self.origin = None
        self.spin_job = None
        self.bind("<Unmap>", lambda e: self.stop_spin())
        self.viewport = self.view = self.overlay = None
        self.paths = {}
        self.pending_draw = None
        self.bind("<Configure>", self.request_draw)
        self.bind("<Button-1>", self.press)
        self.bind("<B1-Motion>", self.drag)
        self.bind("<ButtonRelease-1>", self.release)
        self.bind("<Motion>", self.hover)
        self.bind("<Leave>", lambda e: self.delete("tip"))
        self.bind("<MouseWheel>", self.scroll)
        self.bind("<Button-3>", self.reset)

    def stop_spin(self):
        if self.spin_job is not None:
            self.after_cancel(self.spin_job)
            self.spin_job = None

    def start_spin(self):
        self.stop_spin()
        self.last_frame = monotonic()
        self.spin_job = self.after(350, self.rotate)

    def rotate(self):
        self.spin_job = None
        if not self.winfo_ismapped() or not self.p.a.show_globe:
            return
        # Don't redraw a decorative animation behind a game or dialog.
        if self.focus_displayof() is None or self.grab_current() is not None:
            self.last_frame = monotonic()
            self.spin_job = self.after(1200, self.rotate)
            return
        now = monotonic()
        elapsed = min(.09, now-self.last_frame)
        self.last_frame = now
        self.lon = (self.lon + elapsed*5.8 / self.zoom + 180) % 360 - 180
        self.draw()
        self.spin_job = self.after(60, self.rotate)

    def reset(self, e):
        self.stop_spin()
        self.zoom = 1
        self.lat, self.lon = 22, -62
        self.draw()

    def scroll(self, e):
        self.stop_spin()
        self.zoom = max(1, min(8, self.zoom * (1.25 if e.delta > 0 else 0.8)))
        self.draw()

    def press(self, e):
        self.stop_spin()
        self.origin = (e.x, e.y, self.lat, self.lon)
        self.moved = False

    def drag(self, e):
        if not self.origin:
            return
        x, y, a, b = self.origin
        if hypot(e.x - x, e.y - y) < 4 and not self.moved:
            return
        self.moved = True
        self.lat = max(-89, min(89, a + (e.y - y) * 0.42 / self.zoom))
        self.lon = b - (e.x - x) * 0.42 / self.zoom
        self.request_draw()

    def near(self, e):
        return sorted(
            (hypot(x - e.x, y - e.y), k)
            for x, y, k in self.points
            if hypot(x - e.x, y - e.y) < 9
        )

    def hover(self, e):
        self.delete("tip")
        hits = self.near(e)
        self.config(cursor="hand2" if hits else "fleur")
        if hits:
            k = hits[0][1]
            name = self.p.city[k][0]
            self.caption(name + "   •   " + self.p.tree.set(k, "status"), 20, "tip")

    def release(self, e):
        if not self.origin:
            return
        self.origin = None
        hits = self.near(e)
        if self.moved or not hits:
            return
        k = hits[0][1]
        self.selected = k
        if len(hits) > 1:
            menu = self.p.menu(self)
            for _, key in hits:
                menu.add_command(
                    label=self.p.city[key][0] + "    " + self.p.tree.set(key, "status"),
                    command=lambda key=key: self.choose(key),
                )
            try:
                menu.tk_popup(e.x_root, e.y_root)
            finally:
                menu.destroy()
        else:
            self.choose(k)

    def choose(self, k):
        self.selected = k
        self.p.a.collapsed.discard(self.p.city[k][1])
        self.p.toggle(k)
        self.center(k)
        if not self.p.tree.exists(k):
            return
        self.p.tree.focus(k)
        self.p.tree.see(k)

    def fly_to(self, k):
        self.stop_spin()
        if k not in PLACES or not self.winfo_ismapped():
            return self.center(k)
        lat, lon = self.lat, self.lon
        target_lat, target_lon = PLACES[k]
        dx = (target_lon-lon+180)%360-180
        dy = target_lat-lat
        duration = min(.42, .16 + hypot(dx,dy)*.0016)
        started = monotonic()
        self.selected = k

        def frame():
            self.spin_job = None
            progress = (monotonic()-started)/duration
            if progress >= 1 or self.focus_displayof() is None:
                return self.center(k)
            ease = progress*progress*(3-2*progress)
            self.lat, self.lon = lat+dy*ease, lon+dx*ease
            self.draw()
            self.spin_job = self.after(25, frame)
        frame()

    def center(self, k):
        self.stop_spin()
        if k in PLACES:
            self.lat, self.lon = PLACES[k]
            self.selected = k
            self.draw()

    def caption(self, text, y, tag):
        x = self.winfo_width() / 2
        self.create_rectangle(
            0, y - 14, x * 2, y + 14, fill="#10151f", outline="", tags=tag
        )
        self.create_text(
            x, y, text=text, fill="#e3edf9", font=("Segoe UI", 10, "bold"), tags=tag
        )

    def request_draw(self, e=None):
        if self.pending_draw is None:
            self.pending_draw = self.after_idle(self.draw)

    def draw(self, e=None):
        if self.pending_draw is not None:
            self.after_cancel(self.pending_draw)
            self.pending_draw = None
        if not self.winfo_ismapped() and e is None:
            return
        self.delete("tip")
        w, h = self.winfo_width(), self.winfo_height()
        if min(w, h) < 80:
            self.points = []
            self.viewport = None
            self.delete("all")
            return
        cx, cy = w / 2, h / 2
        r = max(12, min(cx - 15, cy - 44)) * self.zoom
        sa, ca = sin(radians(self.lat)), cos(radians(self.lat))
        sb, cb = sin(radians(self.lon)), cos(radians(self.lon))

        def project(x, y, z):
            depth = x * sb + z * cb
            if depth * ca + y * sa < 0:
                return None
            return cx + r * (x * cb - z * sb), cy - r * (y * ca - depth * sa)

        viewport = (w, h, r)
        if self.viewport != viewport:
            old = self.viewport
            self.viewport = viewport
            self.overlay = None
            self.delete("overlay")
            if old is None:
                self.view = None
                self.paths.clear()
                self.delete("all")
                self.disks = []
                for d, color in [(7, "#152133"), (3, "#21374c"), (0, "#102239")]:
                    self.disks.append(
                        (
                            d,
                            self.create_oval(
                                cx - r - d,
                                cy - r - d,
                                cx + r + d,
                                cy + r + d,
                                fill=color,
                                outline="#3e5e78" if d == 0 else "",
                            ),
                        )
                    )
            else:
                for d, item in self.disks:
                    self.coords(item, cx - r - d, cy - r - d, cx + r + d, cy + r + d)
                # At the same viewing angle all projected points move by
                # the same translation and scale. Let Tk transform them in bulk.
                if self.view == (old, self.lat, self.lon):
                    ow, oh, oradius = old
                    if oradius != r:
                        self.scale("coast", ow / 2, oh / 2, r / oradius, r / oradius)
                    self.move("coast", cx - ow / 2, cy - oh / 2)
                    self.view = (viewport, self.lat, self.lon)

        # Keep projected outlines during list changes. During rotation, update
        # existing canvas lines and avoid building tuples for every vertex.
        view = (viewport, self.lat, self.lon)
        if view != self.view:
            self.view = view
            self.overlay = None
            self.delete("overlay")
            counts = {}

            def stroke(color, path):
                n = counts.get(color, 0)
                pool = self.paths.setdefault(color, [])
                if n == len(pool):
                    pool.append(self.create_line(*path, fill=color, tags="coast"))
                else:
                    self.coords(pool[n], *path)
                counts[color] = n + 1

            rc, rs, ra, rb = r * cb, r * sb, r * ca, r * sa
            for color, line in (overview() if r <= 215 else geography()):
                path = []
                for x, y, z in line:
                    depth = x * sb + z * cb
                    if depth * ca + y * sa >= 0:
                        path.append(cx + x * rc - z * rs)
                        path.append(cy - y * ra + depth * rb)
                    elif path:
                        if len(path) > 2:
                            stroke(color, path)
                        path = []
                if len(path) > 2:
                    stroke(color, path)
            for color, pool in self.paths.items():
                while len(pool) > counts.get(color, 0):
                    self.delete(pool.pop())

        markers = []
        for k in self.p.visible_cities():
            if k not in sites():
                continue
            pt = project(*sites()[k])
            if not pt:
                continue
            x, y = pt
            if not (0 < x < w and 34 < y < h - 36):
                continue
            markers.append((x, y, k, self.p.tree.set(k, "status")))
        overlay = (markers, self.live, self.selected)
        if self.overlay == overlay:
            return
        self.overlay = overlay
        self.delete("overlay")
        self.points = []
        for x, y, k, status in markers:
            self.points.append((x, y, k))
            color = {
                "Blocked": "#ff5365",
                "Will block": "#ff5365",
                "Partly blocked": "#ffbd60",
                "Unknown": "#c1d6ed",
            }.get(status, "#55e6b2")
            self.create_oval(
                x - 4,
                y - 4,
                x + 4,
                y + 4,
                fill=color,
                outline="#0a1420",
                tags="overlay",
            )
        for x, y, k in self.points:
            if k == self.live or k == self.selected:
                self.create_oval(
                    x - 9,
                    y - 9,
                    x + 9,
                    y + 9,
                    outline="#ffca5b" if k == self.live else "white",
                    width=2,
                    tags="overlay",
                )
        k = self.live or self.selected
        self.caption(
            (("Latest event   •   " if self.live else "") + self.p.city[k][0])
            if k
            else "Server locations",
            20,
            ("title", "overlay"),
        )
        self.create_rectangle(
            0, h - 35, w, h, fill="#10151f", outline="", tags="overlay"
        )
        self.create_text(
            cx,
            h - 18,
            text="Drag to rotate   ·   Scroll to zoom   ·   Right-click to reset",
            fill="#a4b4c9",
            font=("Segoe UI", 9),
            tags="overlay",
        )
