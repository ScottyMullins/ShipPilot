"""Window shell shared by the setup, maintenance and acceptance pages."""

import gc
import sys
import tkinter as tk
from pathlib import Path
from queue import Empty, Queue
from threading import Thread

from pilot import desktop_locale
from pilot.delivery_wizard_paint import (
    AMBER,
    DEEP,
    EDGE,
    INK,
    LATE,
    MINT,
    OFF,
    PAPER,
    RAIL,
    RED,
    ROSE,
    STATE,
    SUB,
    TEAL,
    WARM,
    Pen,
    Press,
    Rich,
    Slide,
    Stop,
    Train,
)

__all__ = ["AMBER", "EDGE", "INK", "MINT", "PAPER", "RED", "SUB", "TEAL", "Shell", "problem"]
LATIN = "Barlow", "Barlow Semi Condensed"


def problem(error):
    if isinstance(error, ValueError) and str(error).strip():
        return " ".join(str(error).split())[:200]
    if isinstance(error, PermissionError):
        return "操作被拒绝。请确认正在使用正确的 Windows 账户，并检查目录权限。"
    if isinstance(error, OSError):
        return "文件或服务不可用。请检查路径、磁盘空间和运行状态后重试。"
    return "操作未完成。请重试，或到「体检」里核查运行环境。"


def load_fonts():
    """Lend the open Latin font to this window only. Nothing is installed on the PC."""
    folder = Path(__file__).with_name("fonts")
    if sys.platform != "win32":
        return True
    try:
        import ctypes

        add = ctypes.windll.gdi32.AddFontResourceExW
        return all(add(str(f), 0x10, 0) for f in sorted(folder.glob("*.ttf")))
    except (AttributeError, OSError):
        return False


class Tongue(Press):
    """One of the two language names at the foot of the line."""

    chosen = False

    def margin(self):
        return 11

    def sketch(self, pen, w, h):
        if self.chosen:
            pen.box(0, self.px(4), w, h - self.px(4), h, "#ffffff", OFF, self.px(1))
        if self.focus_get() == self:
            pen.box(0, self.px(2), w, h - self.px(2), h, None, LATE, self.px(2))
        self.create_text(
            w / 2,
            h / 2,
            text=self.shown,
            fill=INK if self.chosen or self.over else SUB,
            font=self.shell.font(14, self.chosen, self.shown),
        )


class Pick(Press):
    """One value of a short choice."""

    def __init__(self, shell, parent, text, var, value):
        self.var, self.value = var, value
        super().__init__(shell, parent, text, lambda: var.set(value))
        var.trace_add("write", lambda *_: self._refresh())

    def margin(self):
        return 24

    def sketch(self, pen, w, h):
        on, off = self.var.get() == self.value, self["state"] == "disabled"
        pen.box(
            self.px(1),
            self.px(2),
            w - self.px(1),
            h - self.px(2),
            h,
            MINT if on else "#ffffff",
            TEAL if on or self.over else OFF,
            self.px(2 if on else 1),
        )
        if self.focus_get() == self:
            pen.box(0, 0, w, h, h, None, LATE, self.px(2))
        pen.disc(self.px(19), h / 2, self.px(6), TEAL if on else "#ffffff", TEAL if on else OFF, self.px(2))
        self.create_text(
            self.px(33),
            h / 2,
            text=self.shown,
            anchor="w",
            fill="#7d8a9d" if off else INK,
            font=self.shell.font(14, on, self.shown),
        )


class Shell:
    """All Tk calls run in the GUI thread, including completion handlers."""

    def __init__(self, root, api, ops):
        self.tk = root
        self.language = desktop_locale.language()
        self.api = api
        self.ops = ops
        self.canvas: tk.Canvas
        self.busy = False
        self.closed_version = False
        self.done: Queue = Queue()
        self.actions: dict[str, Press] = {}
        self.controls: list = []
        self.vars: dict[str, tk.StringVar] = {}
        self.nav: dict[str, Stop] = {}
        self.section = ""
        self.latin = load_fonts()
        self.scale = min(3.0, max(1.0, round(root.winfo_fpixels("1i") / 96, 2)))
        x = self.px
        sw, sh = root.winfo_screenwidth(), root.winfo_screenheight()
        w, h = min(sw - x(24), x(1080)), min(sh - x(94), x(740))
        root.geometry(f"{w}x{h}+{(sw - w) // 2}+{max(x(8), (sh - h - x(48)) // 2)}")
        root.minsize(min(x(860), w), min(x(520), h))
        root.title(self.tr("发货留证"))
        root.configure(bg=PAPER)
        root.protocol("WM_DELETE_WINDOW", self.close)
        root.bind("<MouseWheel>", self._wheel)
        root.bind("<FocusIn>", self._reveal, add=True)
        root.bind("<Prior>", lambda _: self.canvas.yview_scroll(-1, "pages"))
        root.bind("<Next>", lambda _: self.canvas.yview_scroll(1, "pages"))
        root.report_callback_exception = lambda _, exc, __: self.notice(problem(exc), True)
        self.icon = self._logo(48, "#17263c")
        root.iconphoto(False, self.icon)

        self.rail = tk.Frame(root, bg=RAIL, width=x(232), bd=0)
        self.rail.pack(side="left", fill="y")
        self.rail.pack_propagate(False)
        head = self.row(self.rail, top=24, bottom=18, pad=22)
        self.logo = self._logo(30)
        tk.Label(head, image=self.logo, bg=RAIL, bd=0).pack(side="left", padx=(0, x(11)))
        name = tk.Frame(head, bg=RAIL)
        name.pack(side="left")
        self.label(name, "发货留证", 18, INK, True).pack(anchor="w")
        self.place = self.label(name, "本机 · WH1", 13, SUB)
        self.place.configure(wraplength=x(148))
        self.place.pack(anchor="w")
        foot = self.row(self.rail, bottom=16, pad=20, side="bottom")
        choices = self.row(foot, bottom=8)
        self.languages = {}
        for locale, title in (("en", "English"), ("zh-CN", "中文")):
            button = Tongue(self, choices, title, lambda key=locale: self.choose(key))
            button.chosen = locale == self.language
            tk.Canvas.configure(button, height=x(34))
            button.pack(side="left", padx=(0, x(4)))
            self.languages[locale] = button
        self.version_text = self.label(foot, "", 13, SUB)
        self.version_text.pack(anchor="w")
        self.wrap(self.label(foot, "模拟业务 · 生产未开放", 13, AMBER, True)).pack(fill="x", pady=(x(3), 0))
        self.line = tk.Frame(self.rail, bg=RAIL)
        self.line.pack(fill="x")

        main = tk.Frame(root, bg=PAPER)
        main.pack(side="left", fill="both", expand=True)
        strip = self.row(main, top=28, pad=40)
        self.title = self.label(strip, "", 15, SUB)
        self.title.pack(side="left")
        footer = self.row(main, side="bottom")
        self.progress = Train(self, footer)
        self.status = self.label(footer, "", 14, SUB)
        self.status.pack(side="left", fill="x", expand=True, padx=(x(40), x(10)), pady=x(11))
        self.wrap(self.status)
        tk.Frame(main, bg=EDGE, height=1).pack(side="bottom", fill="x")
        self.canvas = tk.Canvas(
            main, bg=PAPER, highlightthickness=0, bd=0, yscrollincrement=x(14), takefocus=False
        )
        self.bar = Slide(self, main, self.canvas.yview)
        self.canvas.configure(yscrollcommand=self._scrolled)
        self.canvas.pack(side="left", fill="both", expand=True)
        liner = tk.Frame(self.canvas, bg=PAPER)
        self.body = tk.Frame(liner, bg=PAPER)
        self.body.pack(fill="x", padx=x(40), pady=(x(2), x(30)))
        window = self.canvas.create_window(0, 0, window=liner, anchor="nw")
        self.canvas.bind("<Configure>", lambda e: self.canvas.itemconfigure(window, width=e.width))
        liner.bind("<Configure>", lambda _: self.canvas.configure(scrollregion=self.canvas.bbox("all")))

    def _logo(self, size, ground=""):
        """A line that turns back on itself, with one stop on it."""
        side = self.px(size)
        pen, unit = Pen(side, side, ground or RAIL), side / 26
        at = lambda *v: tuple((n * 0.72 + 3.6 if ground else n) * unit for n in v)  # noqa: E731
        width = unit * (3.3 if ground else 4.4)
        curve = [17, 7]
        for step in range(1, 13):
            import math

            turn = -math.pi / 2 + math.pi * step / 12
            curve += [17 + 5.8 * math.cos(turn), 12.8 + 5.8 * math.sin(turn)]
        pen.path(at(4, 7, *curve, 11, 18.6), "#31a892" if ground else TEAL, width)
        spot = at(6.4, 18.6)
        pen.disc(*spot, width * 1.2, "#ffffff", "#6f8fdc" if ground else "#2c4a86", width * 0.75)
        return pen.photo(self.tk)

    def _scrolled(self, low, high):
        self.bar.set(low, high)
        if float(low) <= 0 and float(high) >= 1:
            self.bar.place_forget()
        else:
            self.bar.place(in_=self.canvas, relx=1, rely=0, relheight=1, anchor="ne")

    def tr(self, value):
        # Text with names in it arrives as a function. It translates the rest and leaves the names alone.
        return value(self.tr) if callable(value) else desktop_locale.translate(value, self.language)

    def caption(self, widget, source):
        widget.source_text = source
        text = self.tr(source)
        style = getattr(widget, "style", None)
        if style:
            widget.configure(text=text, font=self.font(*style, text))
        else:
            widget.configure(text=text)
        return widget

    def choose(self, locale):
        if locale not in self.languages:
            return
        self.language = locale
        self.tk.title(self.tr("发货留证"))
        for key, button in self.languages.items():
            button.chosen = key == locale
            button.paint()

        # Repaint labels in place. Rebuilding pages can discard an unfinished
        # pairing form or cause a second deployment request.
        def repaint(parent):
            for widget in parent.winfo_children():
                if hasattr(widget, "source_text"):
                    self.caption(widget, widget.source_text)
                elif hasattr(widget, "paint"):
                    widget.paint()
                repaint(widget)

        repaint(self.tk)
        if not desktop_locale.save(locale):
            self.notice(
                "语言仅在本次运行中生效。"
                if locale == "zh-CN"
                else "Language changed for this session only.",
                True,
            )

    def px(self, value):
        return int(round(self.scale * value))

    def font(self, size, bold=False, text=None):
        """Figures and English use the open font. Chinese keeps the font that Windows made for it."""
        plain = text is not None and all(ord(c) < 256 for c in text)
        family = LATIN[size >= 24] if plain and self.latin else "Microsoft YaHei UI"
        return family, -self.px(size + (1 if plain and self.latin else 0)), "bold" if bold else "normal"

    def _wheel(self, event):
        if self.bar.winfo_ismapped():
            self.canvas.yview_scroll(-3 if event.delta > 0 else 3, "units")

    def _reveal(self, event):
        w = event.widget
        if not str(w).startswith(str(self.body) + "."):
            return
        y = w.winfo_rooty() - self.canvas.winfo_rooty()
        delta = y + w.winfo_height() - self.canvas.winfo_height()
        if y < 0 or delta > 0:
            height = self.canvas.bbox("all")[3]
            top = self.canvas.canvasy(0) + (y - self.px(12) if y < 0 else delta + self.px(12))
            self.canvas.yview_moveto(max(top, 0) / max(height, 1))

    def row(self, parent=None, *, top=0, bottom=0, pad=0, bg="", side="top"):
        parent = parent or self.body
        w = tk.Frame(parent, bg=bg or parent["bg"], bd=0)
        w.pack(side=side, fill="x", padx=self.px(pad), pady=(self.px(top), self.px(bottom)))
        return w

    def panel(self, heading="", *, top=22):
        """A part of the page. A thin rule sets it off, so nothing needs a box."""
        self.row(top=top, bg=EDGE).configure(height=1)
        w = self.row(top=16)
        if heading:
            self.note(w, heading, INK, bold=True, size=17, top=0)
        return w

    def label(self, parent, text, size=14, color=INK, bold=False, bg="", pad=0, vertical=0):
        widget = tk.Label(
            parent,
            text=text,
            anchor="w",
            justify="left",
            bd=0,
            padx=self.px(pad),
            pady=self.px(vertical),
            fg=color,
            bg=bg or parent["bg"],
        )
        widget.style = size, bold
        return self.caption(widget, text)

    def wrap(self, label):
        label.configure(wraplength=self.px(490))
        label.bind("<Configure>", lambda e: label.configure(wraplength=max(20, e.width - self.px(2))))
        return label

    def note(self, parent, text, color=SUB, *, size=15, bold=False, top=5):
        if "**" in text:
            value = Rich(self, parent, size, color)
            self.caption(value, text)
        else:
            value = self.wrap(self.label(parent, text, size, color, bold))
        value.pack(fill="x", pady=(self.px(top), 0))
        return value

    def tip(self, text, tone="", *, top=14, parent=None):
        """Something to mind before going on."""
        color, ground = {"": (LATE, WARM), "bad": (RED, ROSE), "good": (TEAL, MINT)}[tone]
        box = self.row(parent, top=top, bg=ground)
        tk.Frame(box, bg=color, width=self.px(4)).pack(side="left", fill="y")
        inner = tk.Frame(box, bg=ground)
        inner.pack(side="left", fill="x", expand=True, padx=self.px(14), pady=(self.px(5), self.px(10)))
        self.note(inner, text, INK, size=14)
        return box

    def figures(self, items, *, top=26):
        """A row of numbers, each with a name above and one line below. A unit is set small beside its number."""
        self.row(top=top, bg=EDGE).configure(height=1)
        box = self.row(top=16)
        for i, (name, value, hint) in enumerate(items):
            box.columnconfigure(i, weight=1, uniform="figure")
            cell = tk.Frame(box, bg=PAPER)
            cell.grid(row=0, column=i, sticky="new", padx=(0, self.px(14)))
            self.label(cell, name, 14, SUB).pack(anchor="w")
            line = tk.Frame(cell, bg=PAPER)
            line.pack(anchor="w")
            number, _, unit = value.partition("|")
            self.label(line, number, 26, INK, True).pack(side="left")
            if unit:
                self.label(line, unit, 15, SUB).pack(
                    side="left", padx=(self.px(5), 0), pady=(self.px(7), 0)
                )
            self.wrap(self.label(cell, hint, 13, SUB)).pack(fill="x")
        return box

    def button(self, parent, text, command, key, *, type_="plain", side="left", enabled=True, big=False):
        def invoke():
            if not self.busy and (not self.closed_version or key == "close"):
                command()

        w = Press(self, parent, self.tr(text), invoke, type_, big)
        self.caption(w, text)
        w.pack(side=side, padx=(0, self.px(10)) if side == "left" else (self.px(10), 0))
        self.actions[key] = w
        if enabled:
            self.controls.append(w)
        else:
            w.configure(state="disabled")
        return w

    def stops(self, items):
        """Lay the line at the side. Each page is one stop and has no other way in."""
        marks = {key: stop.mark for key, stop in self.nav.items()}
        for stop in self.nav.values():
            stop.destroy()
        self.nav.clear()
        previous = None
        for i, (key, text, command) in enumerate(items):

            def invoke(action=command):
                if not self.busy and not self.closed_version:
                    action()

            before = (lambda stop: lambda: stop.mark == "PASS")(previous) if previous else bool
            w = Stop(self, self.line, self.tr(text), invoke, (i == 0, i == len(items) - 1, before))
            self.caption(w, text)
            w.mark = marks.get(key, "")
            w.pack(fill="x")
            self.nav[key] = previous = w

    def mark(self, key, status):
        if key in self.nav:
            self.nav[key].mark = status
            for stop in self.nav.values():
                stop.paint()

    def input(self, parent, key, label, value="", browse=None):
        self.note(parent, label, INK, bold=True, top=12, size=14)
        row = self.row(parent, top=5)
        var = tk.StringVar(master=self.tk, value=value)
        self.vars[key] = var
        if browse:
            self.button(row, "选择文件", lambda: self.pick(var, browse), key + "_pick", side="right")
        frame = tk.Frame(
            row, bg="#ffffff", highlightbackground=OFF, highlightcolor=TEAL, highlightthickness=1
        )
        frame.pack(fill="x", expand=True, side="left")
        w = tk.Entry(
            frame,
            textvariable=var,
            bd=0,
            font=self.font(15),
            fg=INK,
            bg="#ffffff",
            readonlybackground="#ffffff",
            disabledbackground="#f1f4f8",
            insertbackground=TEAL,
            width=1,
            selectbackground=TEAL,
            selectforeground="#ffffff",
            relief="flat",
            highlightthickness=0,
        )
        w.pack(fill="x", padx=self.px(11), pady=self.px(8))
        w.bind("<FocusIn>", lambda _: frame.configure(highlightbackground=TEAL))
        w.bind("<FocusOut>", lambda _: frame.configure(highlightbackground=OFF))
        self.controls.append(w)
        return w

    def pick(self, var, browse):
        path = browse()
        if path:
            var.set(path)

    def choice(self, parent, key, values, default):
        var = tk.StringVar(master=self.tk, value=default)
        self.vars[key] = var
        row = self.row(parent, top=10)
        for value, label in values:
            b = Pick(self, row, self.tr(label), var, value)
            self.caption(b, label)
            b.pack(side="left", padx=(0, self.px(9)))
            self.controls.append(b)
        return var

    def page(self, section, heading, help_text, status="", above=""):
        self.tk.focus_set()
        for widget in self.body.winfo_children():
            widget.destroy()
        self.actions.clear()
        self.controls.clear()
        self.vars.clear()
        self.section = section
        for key, stop in self.nav.items():
            stop.active = section == key
            stop.paint()
        self.caption(self.title, above or self.nav[section].source_text.strip())
        self.note(self.body, heading, INK, size=32, bold=True, top=0)
        if help_text:
            self.note(self.body, help_text, top=4, size=16)
        self.notice(status or "只在本机操作。请保管好凭据和备份。")
        self.canvas.yview_moveto(0)

    def notice(self, text, error=False):
        self.caption(self.status, text).configure(fg=RED if error else SUB)

    def close(self):
        if self.busy:
            self.notice("操作进行中，请等结果返回再关闭。", True)
        else:
            self.tk.destroy()

    def _running(self, on):
        self.busy = on
        for widget in [*self.nav.values(), *self.controls]:
            if widget.winfo_exists():
                widget.configure(state="disabled" if on else "normal")
        if on:
            self.progress.pack(side="right", padx=self.px(28))
            self.progress.start()
        else:
            self.progress.stop()
            self.progress.pack_forget()

    def run(self, caption, task, success):
        """Serialize writes, keep dialogs on Tk's thread, and retain the form on errors."""
        if self.busy or self.closed_version:
            return
        self._running(True)
        self.notice(caption)

        def work():
            try:
                result = task()
            except Exception as e:
                self.done.put((False, problem(e)))
            else:
                self.done.put((True, result))

        def poll():
            try:
                ok, value = self.done.get_nowait()
            except Empty:
                self.tk.after(50, poll)
                return
            self._running(False)
            if ok:
                success(value)
            else:
                self.notice(value, True)

        # Collect old pages here, before a worker can finalize Tk variables off-thread.
        gc.collect()
        Thread(target=work, daemon=True).start()
        self.tk.after(50, poll)

    def tone(self, status):
        return DEEP if status == "PASS" else AMBER if status == "WARN" else STATE.get(status, SUB)
