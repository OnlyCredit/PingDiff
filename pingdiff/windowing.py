"""Per-display placement and resize coalescing for the Windows desktop."""

import ctypes
from ctypes import wintypes as wt
import json
import logging
import tkinter as tk


class GUIThreadInfo(ctypes.Structure):
    _fields_ = [
        ("cbSize", wt.DWORD),
        ("flags", wt.DWORD),
        ("handles", wt.HWND * 6),
        ("caret", wt.RECT),
    ]


def sizing():
    """Check the resize loop of this UI thread only, never another program."""
    info = GUIThreadInfo()
    info.cbSize = ctypes.sizeof(info)
    tid = ctypes.windll.kernel32.GetCurrentThreadId()
    return bool(
        ctypes.windll.user32.GetGUIThreadInfo(tid, ctypes.byref(info))
        and info.flags & 2
    )


def screens():
    try:
        import win32api

        return [
            tuple(win32api.GetMonitorInfo(handle)["Work"])
            for handle, _, _ in win32api.EnumDisplayMonitors()
        ]
    except Exception:
        logging.debug("Monitor information unavailable", exc_info=True)
        return []


def fit(area, width, height, x=None, y=None):
    """Keep the title bar and window edges inside the work area, including negative origins."""
    left, top, right, bottom = area
    width = min(width, max(1, right - left - 20))
    height = min(height, max(1, bottom - top - 52))
    if x is None or y is None:
        x = left + (right - left - width - 16) // 2
        y = top + (bottom - top - height - 44) // 2
    x = max(left, min(x, right - width - 16))
    y = max(top, min(y, bottom - height - 44))
    return width, height, x, y


def display_for(areas, x, y):
    return next(
        (area for area in areas if area[0] <= x < area[2] and area[1] <= y < area[3]),
        None,
    )


def geometry(values):
    w, h, x, y = values
    # The leading + makes a negative coordinate absolute in Tk's geometry syntax.
    return f"{w}x{h}+{x}+{y}"


def center_dialog(parent, child, width, height):
    cx = parent.winfo_rootx() + parent.winfo_width() // 2
    cy = parent.winfo_rooty() + parent.winfo_height() // 2
    area = display_for(screens(), cx, cy)
    if area:
        child.geometry(
            geometry(
                fit(area, width, height, cx - width // 2 - 8, cy - height // 2 - 22)
            )
        )
    else:
        child.geometry(f"{width}x{height}")


class WindowLayout:
    def __init__(self, root, store, test=False):
        self.root = root
        self.store = store
        self.normal = None
        self.zoomed = False
        self.pending = None
        self.size = None
        self.requested = None
        if not test:
            self.restore()
        self.body = tk.Frame(root, bg=root.cget("bg"))
        self.body.place(x=0, y=0, width=root.winfo_width(), height=root.winfo_height())
        # Bind only the root. A toplevel bind alone also receives events from
        # each of its children during layout.
        tag = "WindowLayout" + str(id(self))
        root.bindtags((tag, *root.bindtags()))
        root.bind_class(tag, "<Configure>", self.configure)
        self.fit_body()
        if self.zoomed:
            root.after_idle(lambda: root.state("zoomed"))

    def restore(self):
        try:
            data = json.loads(self.store.get("window_position", "null"))
            if not data:
                return
            w, h, x, y, zoom = data
            if not all(type(v) is int and abs(v) < 100000 for v in (w, h, x, y)):
                return
            if w < 1100 or h < 660:
                return
            area = display_for(screens(), x + w // 2, y + h // 2)
            if area:
                self.normal = fit(area, w, h, x, y)
                self.root.geometry(geometry(self.normal))
                self.zoomed = zoom is True
        except (ValueError, TypeError, KeyError):
            logging.debug("Skipping invalid window geometry")

    def configure(self, event):
        size = event.width, event.height
        if size == self.requested or min(size) < 2:
            return
        self.requested = size
        if self.pending is None:
            self.settle()

    def settle(self):
        self.pending = None
        if sizing():
            self.pending = self.root.after(32, self.settle)
        else:
            self.fit_body()

    def fit_body(self):
        if self.pending is not None:
            self.root.after_cancel(self.pending)
            self.pending = None
        size = self.root.winfo_width(), self.root.winfo_height()
        if size != self.size:
            self.body.place_configure(width=size[0], height=size[1])
            self.size = size

    def remember(self):
        root = self.root
        state = root.state()
        if state not in ("normal", "zoomed"):
            return
        self.zoomed = state == "zoomed"
        if not self.zoomed:
            self.normal = (
                root.winfo_width(),
                root.winfo_height(),
                root.winfo_x(),
                root.winfo_y(),
            )
        elif self.normal is None:
            area = display_for(
                screens(),
                root.winfo_rootx() + root.winfo_width() // 2,
                root.winfo_rooty() + root.winfo_height() // 2,
            )
            if area:
                self.normal = fit(area, 1240, 790)
        if self.normal:
            self.store.set("window_position", json.dumps([*self.normal, self.zoomed]))

    def move(self):
        areas = screens()
        if len(areas) < 2:
            return
        r = self.root
        current = display_for(
            areas,
            r.winfo_rootx() + r.winfo_width() // 2,
            r.winfo_rooty() + r.winfo_height() // 2,
        )
        target = areas[(areas.index(current) + 1) % len(areas)] if current else areas[0]
        zoomed = r.state() == "zoomed"
        if zoomed:
            r.state("normal")
        w, h = (1240, 790) if zoomed else (r.winfo_width(), r.winfo_height())
        self.normal = fit(target, w, h)
        r.geometry(geometry(self.normal))
        if zoomed:
            r.after_idle(lambda: r.state("zoomed"))
