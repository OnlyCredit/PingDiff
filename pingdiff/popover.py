"""In-window menus that inherit PingDiff's palette."""

import tkinter as tk
from tkinter import ttk
from .theme import dark_title_bar

BG = "#191c24"


class Menu:
    def __init__(self, parent):
        self.root = parent.root if isinstance(parent, Menu) else parent.winfo_toplevel()
        self.items = []

    def add_command(self, label, command=None, state="normal", detail=""):
        self.items.append((label, command, detail))

    def add_separator(self):
        self.items.append(None)

    def add_cascade(self, label, menu):
        self.items.append((label, menu, "›"))

    def invoke(self, label):
        for row in self.items:
            if row and row[0] == label:
                return row[1]()

    def destroy(self):
        self.items.clear()

    def tk_popup(self, x, y):
        root = self.root
        old = root.focus_get()
        x -= root.winfo_rootx()
        y -= root.winfo_rooty()
        panel = tk.Frame(
            root, bg=BG, highlightbackground="#414653", highlightthickness=1
        )
        chosen = []

        def close(e=None):
            panel.destroy()
            return "break"

        def outside(e):
            if not (0 <= e.x < panel.winfo_width() and 0 <= e.y < panel.winfo_height()):
                return close()

        def render(menu):
            for child in panel.winfo_children():
                child.destroy()
            canvas = tk.Canvas(panel, bg=BG, bd=0, highlightthickness=0)
            body = tk.Frame(canvas, bg=BG, padx=6, pady=6)
            canvas.create_window(0, 0, window=body, anchor="nw")
            rows = []

            def select(fn):
                if isinstance(fn, Menu):
                    render(fn)
                else:
                    chosen.append(fn)
                    close()

            def highlight(i, scroll=False):
                for j, (row, fn) in enumerate(rows):
                    for widget in (row, *row.winfo_children()):
                        widget.configure(bg="#38303e" if i == j else BG)
                canvas.index_active = i
                if scroll:
                    row = rows[i][0]
                    pos = row.winfo_y()
                    if pos < canvas.canvasy(0) or pos + 40 > canvas.canvasy(
                        canvas.winfo_height()
                    ):
                        canvas.yview_moveto(max(0, pos - 10) / body.winfo_reqheight())

            items = (
                menu.items
                if menu is self
                else [("‹   Back", self, ""), None, *menu.items]
            )
            for item in items:
                if not item:
                    tk.Frame(body, height=1, bg="#343945").pack(fill="x", pady=4)
                    continue
                label, fn, detail = item
                row = tk.Frame(
                    body, bg=BG, cursor="hand2" if fn else "", padx=10, pady=7
                )
                row.pack(fill="x")
                if detail:
                    tk.Label(
                        row, text=detail, fg="#aeb6c6", bg=BG, font=("Segoe UI", 9)
                    ).pack(side="right", padx=(20, 0))
                tk.Label(
                    row,
                    text=label,
                    bg=BG,
                    fg="#ff8898"
                    if isinstance(fn, Menu) and fn is not self
                    else "#f1f3fb"
                    if fn
                    else "#a0aabc",
                    font=("Segoe UI Semibold", 10),
                ).pack(side="left")
                if fn:
                    idx = len(rows)
                    rows.append((row, fn))
                    for widget in (row, *row.winfo_children()):
                        widget.bind("<Enter>", lambda e, i=idx: highlight(i))
                        widget.bind("<Button-1>", lambda e, f=fn: select(f))
            body.update_idletasks()
            w = max(265, body.winfo_reqwidth())
            h = min(body.winfo_reqheight(), root.winfo_height() - 40, 410)
            if h < body.winfo_reqheight():
                bar = ttk.Scrollbar(panel, command=canvas.yview)
                bar.pack(side="right", fill="y")
                canvas.config(yscrollcommand=bar.set)
                for row in body.winfo_children():
                    for child in (row, *row.winfo_children()):
                        child.bind(
                            "<MouseWheel>",
                            lambda e: canvas.yview_scroll(
                                -1 if e.delta > 0 else 1, "units"
                            ),
                        )
            canvas.itemconfigure(1, width=w)
            canvas.config(
                width=w,
                height=h,
                scrollregion=(0, 0, w, body.winfo_reqheight()),
                yscrollincrement=18,
            )
            canvas.pack()
            panel.update_idletasks()
            panel.place(
                x=max(8, min(x, root.winfo_width() - panel.winfo_reqwidth() - 12)),
                y=max(8, min(y + 6, root.winfo_height() - h - 14)),
            )
            panel.lift()
            panel.bind(
                "<Down>",
                lambda e: highlight((canvas.index_active + 1) % len(rows), True),
            )
            panel.bind(
                "<Up>", lambda e: highlight((canvas.index_active - 1) % len(rows), True)
            )
            panel.bind("<Return>", lambda e: select(rows[canvas.index_active][1]))
            panel.bind("<Escape>", close if menu is self else lambda e: render(self))
            panel.bind("<Tab>", close)
            highlight(0)

        panel.bind("<ButtonPress>", outside)
        panel.bind("<FocusOut>", close)
        render(self)
        panel.focus_set()
        panel.grab_set()
        root.wait_window(panel)
        if old and old.winfo_exists():
            old.focus_set()
        if chosen:
            chosen[0]()


def askstring(title, prompt, parent):
    win = tk.Toplevel(parent, bg="#101114")
    win.withdraw()
    win.title(title)
    win.transient(parent)
    win.resizable(False, False)
    box = ttk.Frame(win, padding=20)
    box.pack()
    ttk.Label(box, text=prompt, style="Title.TLabel").pack(anchor="w")
    name = tk.StringVar()
    entry = ttk.Entry(box, textvariable=name, width=36)
    entry.pack(pady=15, ipady=4)
    result = []

    def save(e=None):
        if 0 < len(name.get().strip()) <= 36:
            result.append(name.get().strip())
            win.destroy()

    button = ttk.Button(box, text="Save", style="Accent.TButton", command=save)
    button.pack(side="right")
    ttk.Button(box, text="Cancel", command=win.destroy).pack(side="right", padx=8)

    def validate(*args):
        button.config(
            state="normal" if 0 < len(name.get().strip()) <= 36 else "disabled"
        )

    name.trace_add("write", validate)
    validate()
    ttk.Label(box, text="36 characters max", style="Muted.TLabel").pack(side="left")
    win.bind("<Return>", save)
    win.bind("<Escape>", lambda e: win.destroy())
    dark_title_bar(win, True)
    win.geometry(
        f"+{parent.winfo_rootx() + (parent.winfo_width() - win.winfo_reqwidth()) // 2}+{parent.winfo_rooty() + (parent.winfo_height() - win.winfo_reqheight()) // 2}"
    )
    win.deiconify()
    win.grab_set()
    entry.focus_set()
    parent.wait_window(win)
    return result[0] if result else None
