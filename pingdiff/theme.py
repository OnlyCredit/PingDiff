"""Light and dark look that follows the Windows app theme setting."""

from __future__ import annotations

import ctypes
import os
import sys
import tkinter as tk
import winreg
from tkinter import font as tkfont
from tkinter import ttk

# Fixed PingDiff palette: near-black surfaces with a clear red accent.
LIGHT = {
    "bg": "#0b0b0d", "surface": "#151518", "text": "#f4f4f5", "muted": "#a1a1aa", "line": "#303036",
    "button": "#202024", "button_hover": "#2b2b31", "accent": "#e11d2e", "accent_hover": "#f02b3d",
    "on_accent": "#ffffff", "select": "#3a171c", "blocked": "#ff5263", "quiet": "#f87171",
    "changed": "#3b2023", "heading": "#19191d", "field": "#151518",
}
DARK = LIGHT


def icon_path() -> str | None:
    """assets/icon.ico, next to the package or inside the packaged .exe."""
    base = getattr(sys, "_MEIPASS", os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
    path = os.path.join(base, "assets", "icon.ico")
    return path if os.path.exists(path) else None


def set_window_icon(win: tk.Misc, ico: str) -> None:
    """Gives the window its own big and small icon (WM_SETICON). The taskbar uses these,
    and Tk only sets a fallback icon that the Windows 11 taskbar ignores."""
    try:
        u = ctypes.windll.user32
        u.LoadImageW.restype = ctypes.c_void_p
        u.SendMessageW.argtypes = [ctypes.c_void_p, ctypes.c_uint, ctypes.c_void_p, ctypes.c_void_p]
        win.update_idletasks()
        hwnd = u.GetParent(win.winfo_id())
        for which, metric in ((1, 11), (0, 49)):  # ICON_BIG/SM_CXICON, ICON_SMALL/SM_CXSMICON
            size = u.GetSystemMetrics(metric)
            hicon = u.LoadImageW(None, ico, 1, size, size, 0x10)  # IMAGE_ICON, LR_LOADFROMFILE
            if hicon:
                u.SendMessageW(hwnd, 0x80, which, hicon)  # WM_SETICON
    except Exception:
        pass


def windows_dark() -> bool:
    try:
        with winreg.OpenKey(winreg.HKEY_CURRENT_USER,
                            r"Software\Microsoft\Windows\CurrentVersion\Themes\Personalize") as k:
            return winreg.QueryValueEx(k, "AppsUseLightTheme")[0] == 0
    except OSError:
        return False


def dark_title_bar(win: tk.Misc, dark: bool) -> None:
    """Asks Windows 10/11 to draw a dark title bar for this window."""
    try:
        win.update_idletasks()
        hwnd = ctypes.windll.user32.GetParent(win.winfo_id())
        value = ctypes.c_int(1 if dark else 0)
        for attr in (20, 19):  # DWMWA_USE_IMMERSIVE_DARK_MODE (new, old)
            if ctypes.windll.dwmapi.DwmSetWindowAttribute(hwnd, attr, ctypes.byref(value), 4) == 0:
                break
    except Exception:
        pass


def _box(p: dict, kind: str, width: int = 16) -> tk.PhotoImage:
    """A 16x16 check box image: 'off', 'on' or 'part'. Extra width is empty space on the right."""
    size = 16
    img = tk.PhotoImage(width=width, height=size)
    fill = p["accent"] if kind != "off" else p["field"]
    border = p["accent"] if kind != "off" else p["muted"]
    img.put(fill, to=(2, 2, 14, 14))
    for i in range(2, 14):  # border
        for x, y in ((i, 2), (i, 13), (2, i), (13, i)):
            img.put(border, (x, y))
    mark = p["on_accent"]
    if kind == "on":
        for x, y in ((5, 8), (6, 9), (7, 10), (8, 9), (9, 8), (10, 7), (11, 6),
                     (5, 7), (6, 8), (7, 9), (8, 8), (9, 7), (10, 6), (11, 5)):
            img.put(mark, (x, y))
    elif kind == "part":
        img.put(mark, to=(5, 7, 11, 9))
    return img


def _location_icon(p, kind, night):
    """Draw one cached 16px crescent beside the checkbox. Keep all labels aligned."""
    image = _box(p, kind, 37)
    if not night:
        return image

    def inside(x, y):
        outer = (x - 7.7)**2 + (y - 8.3)**2 <= 7.1**2
        cutout = (x - 10.7)**2 + (y - 5.4)**2 < 6.2**2
        star = (abs(x - 11.8) / 2.7)**0.65 + (abs(y - 4.6) / 3.4)**0.65 <= 1
        return (outer and not cutout) or star

    # Smooth edges on the dark row backgrounds without requiring an emoji font.
    offsets = tuple((i + .5) / 6 for i in range(6))
    for y in range(16):
        for x in range(16):
            coverage = sum(inside(x + dx, y + dy) for dx in offsets for dy in offsets) / 36
            if coverage:
                gold = (255, 238 - y * 3, 167 - y * 6)
                rgb = tuple(round(29 + (channel - 29) * coverage) for channel in gold)
                image.put("#%02x%02x%02x" % rgb, (21 + x, y))
    return image


def _favorite_icon(base):
    """Add a small gold star after the checkbox and optional moon."""
    x = 40 if base.width() > 20 else 20
    image = tk.PhotoImage(width=x + 16, height=16)
    image.tk.call(str(image), "copy", str(base))
    for y, (start, end) in enumerate(((7,8),(7,8),(6,9),(6,9),(5,10),(0,15),(1,14),
                                       (3,12),(4,11),(4,11),(4,11),(3,12),(3,12),(3,12),(2,13))):
        for i in range(start,end+1):
            if y < 11 or abs(2*i-15) >= (y-10)*2:
                image.put("#ffce63",(x+i,y+1))
    return image


class Theme:
    def __init__(self, root: tk.Tk):
        self.dark = True
        self.p = DARK if self.dark else LIGHT
        self.root = root
        self.boxes = {k: _box(self.p, k) for k in ("off", "on", "part")}
        self.location_icons = {
            (kind, night): _location_icon(self.p, kind, night)
            for kind in self.boxes for night in (False, True)
        }
        self.favorite_icons = {
            (kind, night): _favorite_icon(self.location_icons[kind, True] if night else self.boxes[kind])
            for kind in self.boxes for night in (False, True)
        }
        self._check = {k: _box(self.p, k, 22) for k in ("off", "on")}
        self._style()
        self.window(root)
        ico = icon_path()
        if ico:
            root.iconbitmap(default=ico)  # title bar of every window
            set_window_icon(root, ico)    # taskbar button

    def window(self, win: tk.Misc) -> None:
        win.configure(bg=self.p["bg"])
        dark_title_bar(win, self.dark)

    def _style(self) -> None:
        p = self.p
        for name in ("TkDefaultFont", "TkTextFont", "TkHeadingFont", "TkMenuFont"):
            tkfont.nametofont(name).configure(family="Segoe UI", size=10)
        s = ttk.Style(self.root)
        s.theme_use("clam")
        s.configure(".", background=p["bg"], foreground=p["text"], fieldbackground=p["field"],
                    bordercolor=p["line"], lightcolor=p["bg"], darkcolor=p["bg"], troughcolor=p["bg"],
                    focuscolor=p["accent"], selectbackground=p["select"], selectforeground=p["text"],
                    insertcolor=p["text"], font=("Segoe UI", 10))
        s.configure("TFrame", background=p["bg"])
        s.configure("Card.TFrame", background=p["surface"])
        s.configure("TLabel", background=p["bg"], foreground=p["text"])
        s.configure("Muted.TLabel", foreground=p["muted"])
        s.configure("Heading.TLabel", font=("Segoe UI", 10, "bold"))
        s.configure("Title.TLabel", font=("Segoe UI", 13, "bold"))
        s.configure("Link.TLabel", foreground=p["accent"], font=("Segoe UI", 10, "underline"))
        s.configure("Badge.TLabel", background=p["accent"], foreground=p["on_accent"],
                    font=("Segoe UI", 9, "bold"), anchor="center", padding=(5, 0))

        s.configure("TButton", background=p["button"], foreground=p["text"], bordercolor=p["line"],
                    lightcolor=p["button"], darkcolor=p["button"], padding=(10, 3), relief="flat", width=-6)
        s.map("TButton", background=[("pressed", p["button_hover"]), ("active", p["button_hover"])],
              lightcolor=[("active", p["button_hover"])], darkcolor=[("active", p["button_hover"])])
        s.configure("Accent.TButton", background=p["accent"], foreground=p["on_accent"],
                    bordercolor=p["accent"], lightcolor=p["accent"], darkcolor=p["accent"],
                    font=("Segoe UI", 10, "bold"))
        s.map("Accent.TButton", background=[("pressed", p["accent_hover"]), ("active", p["accent_hover"])],
              lightcolor=[("active", p["accent_hover"])], darkcolor=[("active", p["accent_hover"])])

        # Check boxes use the same images as the location list.
        s.element_create("GL.indicator", "image", self._check["off"], ("selected", self._check["on"]))
        s.layout("TCheckbutton", [("Checkbutton.padding", {"sticky": "nswe", "children": [
            ("GL.indicator", {"side": "left", "sticky": ""}),
            ("Checkbutton.label", {"side": "left", "sticky": "nswe"})]})])
        s.configure("TCheckbutton", background=p["bg"], foreground=p["text"], padding=(0, 2))
        s.map("TCheckbutton", background=[("active", p["bg"])])
        s.configure("TEntry", fieldbackground=p["field"], foreground=p["text"], bordercolor=p["line"],
                    lightcolor=p["field"], darkcolor=p["field"], padding=(6, 3))
        s.map("TEntry", fieldbackground=[("readonly", p["field"])])
        s.configure("TCombobox", fieldbackground=p["field"], background=p["button"], foreground=p["text"],
                    arrowcolor=p["text"], bordercolor=p["line"], lightcolor=p["field"], darkcolor=p["field"],
                    padding=(6, 3))
        s.map("TCombobox", fieldbackground=[("readonly", p["field"])], foreground=[("readonly", p["text"])],
              selectbackground=[("readonly", p["field"])], selectforeground=[("readonly", p["text"])])
        self.root.option_add("*TCombobox*Listbox.background", p["surface"])
        self.root.option_add("*TCombobox*Listbox.foreground", p["text"])
        self.root.option_add("*TCombobox*Listbox.selectBackground", p["select"])
        self.root.option_add("*TCombobox*Listbox.selectForeground", p["text"])

        s.configure("TNotebook", background=p["bg"], bordercolor=p["line"], tabmargins=(0, 4, 0, 0))
        s.configure("TNotebook.Tab", background=p["bg"], foreground=p["muted"], padding=(14, 6),
                    bordercolor=p["line"], lightcolor=p["bg"])
        s.map("TNotebook.Tab", background=[("selected", p["surface"])], foreground=[("selected", p["text"])],
              lightcolor=[("selected", p["surface"])], expand=[("selected", (0, 0, 0, 0))],
              padding=[("selected", (14, 6))])
        # Same height for both tabs, and no dotted focus box on the tab text.
        s.layout("TNotebook.Tab", [("Notebook.tab", {"sticky": "nswe", "children": [
            ("Notebook.padding", {"side": "top", "sticky": "nswe", "children": [
                ("Notebook.label", {"side": "top", "sticky": ""})]})]})])

        s.configure("Treeview", background=p["surface"], fieldbackground=p["surface"], foreground=p["text"],
                    bordercolor=p["line"], lightcolor=p["surface"], darkcolor=p["surface"], rowheight=26,
                    font=("Segoe UI", 10))
        s.map("Treeview", background=[("selected", p["select"])], foreground=[("selected", p["text"])])
        s.configure("Treeview.Heading", background=p["heading"], foreground=p["muted"], relief="flat",
                    bordercolor=p["line"], lightcolor=p["heading"], darkcolor=p["heading"],
                    font=("Segoe UI", 9, "bold"), padding=(6, 4))
        s.map("Treeview.Heading", background=[("active", p["button_hover"])])
        s.configure("Vertical.TScrollbar", background=p["button"], troughcolor=p["bg"], bordercolor=p["bg"],
                    arrowcolor=p["muted"], lightcolor=p["button"], darkcolor=p["button"])
        s.configure("TSeparator", background=p["line"])
