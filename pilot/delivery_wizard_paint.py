"""Smooth shapes for the setup and maintenance window.

Tk draws jagged circles and cannot round a corner, so Pillow draws every shape four times larger and
shrinks it. Text stays with Tk, because Windows renders small Chinese type more sharply itself.
"""

import re
import tkinter as tk
from io import BytesIO
from math import cos, pi, sin
from tkinter import font as fonts

from PIL import Image, ImageDraw

INK, SUB, PAPER, RAIL, EDGE, OFF = "#17263c", "#54637a", "#fbfcfd", "#eef2f7", "#dfe5ec", "#c3ccd8"
TEAL, DEEP, MINT, BLUE = "#0f7a6c", "#0a5f54", "#e7f3f0", "#2c4a86"
LATE, AMBER, WARM, RED, ROSE = "#e08a1e", "#9a5400", "#fff3e0", "#ac352a", "#fdf0ed"
STATE = {"PASS": TEAL, "WARN": LATE, "FAIL": RED, "SKIP": OFF, "": OFF}
FINE = 4

# Line drawings on a 24 by 24 grid.
ICONS = {
    "screen": [(3, 5, 21, 5, 21, 16, 3, 16, 3, 5), (12, 16, 12, 20), (8, 20, 16, 20)],
    "data": [(4, 6, 20, 6, 20, 18, 4, 18, 4, 6), (4, 12, 20, 12), (8, 9, 9, 9), (8, 15, 9, 15)],
    "cloud": [(7, 18, 17, 18, 20, 15, 18, 11, 15, 10, 13, 7, 9, 7, 7, 11, 4, 13, 5, 17, 7, 18)],
    "hub": [
        (12, 4, 12, 9),
        (5, 20, 5, 15, 19, 15, 19, 20),
        (12, 9, 12, 15),
        (9, 4, 15, 4, 15, 9, 9, 9, 9, 4),
    ],
    "station": [
        (4, 20, 20, 20, 18, 13, 6, 13, 4, 20),
        (5, 10, 19, 10),
        (12, 10, 12, 13),
        (9, 5, 15, 5, 15, 10, 9, 10, 9, 5),
    ],
    "tick": [(5, 12.5, 10, 17.5, 19.5, 7)],
    "bang": [(12, 5, 12, 13.5), (12, 18, 12, 18.4)],
    "arrow": [(4, 12, 20, 12), (14, 6, 20, 12, 14, 18)],
}


class Pen:
    """Draws in window pixels on a picture that is four times finer."""

    def __init__(self, width, height, ground):
        self.size = max(1, int(width)), max(1, int(height))
        self.picture = Image.new("RGB", (self.size[0] * FINE, self.size[1] * FINE), ground)
        self.draw = ImageDraw.Draw(self.picture)

    def box(self, x0, y0, x1, y1, radius=0.0, fill=None, line=None, width=1.0):
        if x1 > x0 and y1 > y0:
            self.draw.rounded_rectangle(
                [v * FINE for v in (x0, y0, x1 - 1 / FINE, y1 - 1 / FINE)],
                min(radius, (x1 - x0) / 2, (y1 - y0) / 2) * FINE,
                fill,
                line,
                round(width * FINE) if line else 0,
            )

    def disc(self, x, y, r, fill=None, line=None, width=1.0):
        self.draw.ellipse(
            [v * FINE for v in (x - r, y - r, x + r, y + r)], fill, line, round(width * FINE) if line else 0
        )

    def path(self, points, color, width):
        pairs = [(points[i] * FINE, points[i + 1] * FINE) for i in range(0, len(points), 2)]
        self.draw.line(pairs, color, round(width * FINE), "curve")
        r = width * FINE / 2
        for x, y in (pairs[0], pairs[-1]):
            self.draw.ellipse([x - r, y - r, x + r, y + r], color)

    def dots(self, x0, x1, y, color, size, step):
        while x0 <= x1:
            self.disc(x0, y, size / 2, color)
            x0 += step

    def arc(self, x, y, r, start, stop, color, width):
        self.draw.arc(
            [v * FINE for v in (x - r, y - r, x + r, y + r)], start, stop, color, round(width * FINE)
        )

    def icon(self, name, x, y, size, color, width):
        unit = size / 24
        for line in ICONS[name]:
            moved = [(x if i % 2 == 0 else y) + (v - 12) * unit for i, v in enumerate(line)]
            self.path(moved, color, width)

    def photo(self, master):
        data = BytesIO()
        self.picture.resize(self.size, Image.Resampling.LANCZOS).save(data, "PNG")
        return tk.PhotoImage(master=master, data=data.getvalue())


class Painted(tk.Canvas):
    """A canvas that draws itself again whenever its size, state or language changes."""

    def __init__(self, shell, parent, height, width=1, focus=False):
        super().__init__(
            parent,
            bg=parent["bg"],
            highlightthickness=0,
            bd=0,
            takefocus=focus,
            height=shell.px(height),
            width=width,
        )
        self.shell, self.px, self.picture = shell, shell.px, None
        self.bind("<Configure>", lambda _: self.paint())

    def paint(self):
        w, h = self.winfo_width(), self.winfo_height()
        if w < 4 or h < 4:
            return
        self.delete("all")
        pen = Pen(w, h, self["bg"])
        self.sketch(pen, w, h)
        self.picture = pen.photo(self)
        self.tag_lower(self.create_image(0, 0, image=self.picture, anchor="nw"))

    def sketch(self, pen, w, h):
        raise NotImplementedError

    def words(self, x, y, value, size=14, color=INK, bold=False, anchor="center", width=0, **extra):
        shown = self.shell.tr(value)
        return self.create_text(
            x,
            y,
            text=shown,
            fill=color,
            font=self.shell.font(size, bold, shown if callable(value) else value),
            anchor=anchor,
            width=width,
            **extra,
        )


class Press(Painted):
    """A button. It answers to the same calls as a Tk button."""

    LOOKS = {
        # ground, words, ground under the pointer, border
        "primary": (TEAL, "#ffffff", DEEP, ""),
        "plain": ("#ffffff", INK, MINT, OFF),
        "danger": ("#ffffff", RED, ROSE, "#dfa99e"),
        "link": ("", TEAL, MINT, ""),
    }

    def __init__(self, shell, parent, text, command, look="plain", big=False):
        super().__init__(shell, parent, 50 if big else 40, focus=True)
        self.command, self.look, self.big, self.over = command, look, big, False
        self.shown = ""
        self.configure(cursor="hand2", text=text)
        self.bind("<Button-1>", lambda _: self.focus_set())
        self.bind("<ButtonRelease-1>", self._release)
        for key in ("<Return>", "<space>"):
            self.bind(key, lambda _: self.invoke())
        for event, over in (("<Enter>", True), ("<Leave>", False)):
            self.bind(event, lambda _, o=over: self._hover(o))
        for event in ("<FocusIn>", "<FocusOut>"):
            self.bind(event, lambda _: self.after_idle(self._refresh))

    def _refresh(self):
        if self.winfo_exists():
            self.paint()

    def _hover(self, over):
        self.over = over
        self.paint()

    def _release(self, event):
        if 0 <= event.x < self.winfo_width() and 0 <= event.y < self.winfo_height():
            self.invoke()

    def invoke(self):
        if self["state"] != "disabled":
            self.command()

    def configure(self, cnf=None, **options):
        text = options.pop("text", None)
        if text is not None:
            self.shown = text
            size = fonts.Font(root=self, font=self.shell.font(16 if self.big else 14, True, text)).measure(
                text
            )
            self.shown_width = size + self.px(self.margin() * 2)
            super().configure(width=self.shown_width)
        result = super().configure(cnf, **options) if cnf or options or text is None else None
        if text is not None or "state" in options:
            self._refresh()
        return result

    config = configure

    def margin(self):
        return 26 if self.big else 6 if self.look == "link" else 17

    def cget(self, key):
        return self.shown if key == "text" else super().cget(key)

    __getitem__ = cget

    def sketch(self, pen, w, h):
        ground, color, over, border = self.LOOKS[self.look]
        off = self["state"] == "disabled"
        if off:
            ground, color, border = ("" if self.look == "link" else "#e6ebf1"), "#7d8a9d", ""
        elif self.over:
            ground, border = over, border and TEAL
        edge = self.px(2)
        if ground:
            pen.box(edge, edge, w - edge, h - edge, h, ground, border or None, self.px(1))
        if self.focus_get() == self and not off:
            pen.box(0, 0, w, h, h, None, LATE, self.px(2))
        self.create_text(
            w / 2,
            h / 2,
            text=self.shown,
            fill=color,
            font=self.shell.font(16 if self.big else 14, True, self.shown),
        )


class Stop(Press):
    """One stop of the line at the side. The line is solid where that part of this PC is in order."""

    def __init__(self, shell, parent, text, command, place):
        self.spot, self.active, self.mark = place, False, ""
        super().__init__(shell, parent, text, command)
        tk.Canvas.configure(self, height=shell.px(48))

    def margin(self):
        return 30

    def sketch(self, pen, w, h):
        x, mid, line = self.px(34), h / 2, self.px(7)
        if self.active or self.over:
            pen.box(
                self.px(10),
                self.px(4),
                w - self.px(12),
                h - self.px(4),
                h,
                "#ffffff" if self.active else "#e4eaf2",
            )
        first, last, before = self.spot
        if not first:
            pen.path((x, 0, x, mid), TEAL if before() else OFF, line)
        if not last:
            pen.path((x, mid, x, h), TEAL if self.mark == "PASS" else OFF, line)
        color = STATE[self.mark]
        ring = self.px(12 if self.active else 9)
        if self.mark in ("PASS", "WARN", "FAIL") and not self.active:
            pen.disc(x, mid, self.px(11), color)
            pen.icon(
                "tick" if self.mark == "PASS" else "bang", x, mid, self.px(15), "#ffffff", self.px(2.2)
            )
        else:
            pen.disc(x, mid, ring, "#ffffff", TEAL if self.active and not self.mark else color, self.px(5))
        if self.focus_get() == self:
            pen.box(self.px(8), self.px(2), w - self.px(10), h - self.px(2), h, None, LATE, self.px(2))
        tone = "#7d8a9d" if self["state"] == "disabled" else INK if self.active else SUB
        self.create_text(
            self.px(60),
            mid,
            text=self.shown,
            anchor="w",
            fill=tone,
            font=self.shell.font(15, self.active, self.shown),
        )


# A line breaks between Chinese characters or after a space, but never before closing punctuation.
PIECE = re.compile(r"[「（《“]*(?:[!-~\u00a0-\u00ff]+|[^\s])[，。；：、！？）》」”…]*[ \u3000]*|\s+")


class Rich(tk.Canvas):
    """Text that wraps, with the words between **stars** in bold."""

    def __init__(self, shell, parent, size=14, color=SUB, strong=INK):
        super().__init__(
            parent, bg=parent["bg"], highlightthickness=0, bd=0, takefocus=False, height=1, width=1
        )
        self.shell, self.point, self.shown = shell, size, ""
        self.colors, self.room = (color, strong), 0
        self.bind("<Configure>", lambda e: e.width != self.room and self._lay(e.width))

    def configure(self, cnf=None, **options):
        text = options.pop("text", None)
        if text is not None:
            self.shown = text
            self._lay(self.room or self.shell.px(560))
        return super().configure(cnf, **options) if cnf or options else None

    config = configure

    def cget(self, key):
        return self.shown.replace("**", "") if key == "text" else super().cget(key)

    __getitem__ = cget

    def _lay(self, room):
        self.room = room
        self.delete("all")
        kinds = [
            fonts.Font(root=self, font=self.shell.font(self.point, bold, self.shown))
            for bold in (False, True)
        ]
        rows, x = [[]], 0
        for i, part in enumerate(self.shown.split("**")):
            for piece in PIECE.findall(part):
                size = kinds[i % 2].measure(piece)
                if x and x + kinds[i % 2].measure(piece.rstrip()) > room:
                    rows.append([])
                    x = 0
                if rows[-1] and rows[-1][-1][0] == i % 2:
                    rows[-1][-1][1] += piece
                else:
                    rows[-1].append([i % 2, piece])
                x += size
        step = round(kinds[0].metrics("linespace") * 1.24)
        for n, runs in enumerate(rows):
            x = 0
            for bold, text in runs:
                self.create_text(
                    x, step * n + step / 2, text=text, anchor="w", font=kinds[bold], fill=self.colors[bold]
                )
                x += kinds[bold].measure(text)
        if int(super().cget("height")) != step * len(rows):
            super().configure(height=step * len(rows))
        self.kinds = kinds


class Route(Painted):
    """Places joined by a line, such as this PC, its database and the cloud."""

    def __init__(self, shell, parent, places):
        super().__init__(shell, parent, 132)
        self.places = places

    def sketch(self, pen, w, h):
        n, y, r = len(self.places), self.px(38), self.px(27)
        gap = min(self.px(250), (w - self.px(150)) / max(n - 1, 1))
        spots = [self.px(75) + i * gap for i in range(n)]
        for i in range(n - 1):
            link = self.places[i + 1].get("link")
            a, b = spots[i] + r, spots[i + 1] - r
            if link:
                pen.path((a, y, b, y), TEAL if link == "on" else OFF, self.px(9))
            else:
                pen.dots(a + self.px(12), b - self.px(8), y, OFF, self.px(8), self.px(19))
        for x, place in zip(spots, self.places, strict=True):
            on, bad = place.get("on"), place.get("bad")
            tone = LATE if bad else TEAL if on is not None else OFF
            pen.disc(x, y, r, tone if on else "#ffffff", tone, self.px(6))
            pen.icon(place["icon"], x, y, self.px(28), "#ffffff" if on else tone, self.px(2.4))
            self.words(x, y + self.px(48), place["name"], 15, INK, True)
            self.words(x, y + self.px(71), place["note"], 13, AMBER if bad else SUB)


class Ring(Painted):
    """One piece of the ring for each check, in the colour of its result."""

    def __init__(self, shell, parent, results, size=176):
        super().__init__(shell, parent, size, shell.px(size))
        self.results = results

    def sketch(self, pen, w, h):
        r, n = min(w, h) / 2 - self.px(9), len(self.results)
        if not n:
            pen.arc(w / 2, h / 2, r, 0, 360, OFF, self.px(15))
            self.words(w / 2, h / 2, "还没体检", 16, SUB, True)
            return
        gap = 0 if n == 1 else min(5, 90 / n)
        for i, status in enumerate(self.results):
            start = -90 + 360 / n * i + gap / 2
            pen.arc(w / 2, h / 2, r, start, start + 360 / n - gap, STATE[status], self.px(15))
        good = sum(s == "PASS" for s in self.results)
        self.words(w / 2, h / 2 - self.px(8), f"{good} / {n}", 32, INK, True)
        self.words(w / 2, h / 2 + self.px(22), "项通过", 13, SUB)


class Meter(Painted):
    """Shares of one whole, side by side."""

    def __init__(self, shell, parent, parts, height=30):
        super().__init__(shell, parent, height)
        self.parts = [p for p in parts if p[0] > 0]

    def sketch(self, pen, w, h):
        total, x, gap = sum(p[0] for p in self.parts), 0.0, self.px(3)
        room = w - gap * (len(self.parts) - 1)
        wide = [max(self.px(5), room * size / total) for size, _ in self.parts]
        spare = sum(wide) - room
        for i, (_, color) in enumerate(self.parts):
            size = wide[i] - (spare if wide[i] == max(wide) else 0)
            pen.box(x, 0, x + size, h, self.px(6), color)
            x += size + gap


class Timeline(Painted):
    """Backups on a time line. The newest stands at the right end."""

    def __init__(self, shell, parent, moments, first, last):
        super().__init__(shell, parent, 86)
        self.moments, self.ends = moments, (first, last)

    def sketch(self, pen, w, h):
        y, left, right = self.px(30), self.px(16), w - self.px(18)
        pen.path((left, y, right, y), TEAL if self.moments else OFF, self.px(7))
        for share, manual in self.moments:
            x = left + (right - left) * share
            pen.disc(x, y, self.px(9), "#ffffff" if manual else TEAL, TEAL, self.px(4))
        if self.moments:
            pen.disc(right, y, self.px(17), "#cfe6e1")
            pen.disc(right, y, self.px(11), "#ffffff", TEAL, self.px(5))
        self.words(self.px(2), y + self.px(36), self.ends[0], 13, SUB, anchor="w")
        self.words(w - self.px(2), y + self.px(36), self.ends[1], 13, INK, True, anchor="e")


class Course(Painted):
    """The acceptance items as the stops of two lines."""

    def __init__(self, shell, parent, lines):
        super().__init__(shell, parent, 74 * len(lines) + 6)
        self.lines = lines

    def sketch(self, pen, w, h):
        most = max(len(items) for _, items in self.lines)
        gap = (w - self.px(150)) / max(most - 1, 1)
        for row, (name, items) in enumerate(self.lines):
            y = self.px(24 + row * 74)
            self.words(self.px(2), y, name, 14, INK, True, anchor="w")
            spots = [self.px(124) + i * gap for i in range(len(items))]
            for i in range(len(items) - 1):
                done = items[i][1] == "PASS" and items[i + 1][1] in ("PASS", "NOW")
                pen.path((spots[i], y, spots[i + 1], y), TEAL if done else OFF, self.px(7))
            for x, (label, status) in zip(spots, items, strict=True):
                if status in ("PASS", "FAIL", "WARN"):
                    pen.disc(x, y, self.px(11), STATE[status])
                    pen.icon(
                        "tick" if status == "PASS" else "bang", x, y, self.px(15), "#ffffff", self.px(2.2)
                    )
                elif status == "NOW":
                    pen.disc(x, y, self.px(16), "#cfe6e1")
                    pen.disc(x, y, self.px(11), "#ffffff", TEAL, self.px(5))
                else:
                    pen.disc(x, y, self.px(9), "#ffffff", OFF, self.px(4))
                self.words(x, y + self.px(26), label, 13, INK if status == "NOW" else SUB, status == "NOW")


class Seal(Painted):
    """The result of checking a package, as a stamp."""

    def __init__(self, shell, parent, text, good):
        super().__init__(shell, parent, 128, shell.px(230))
        self.text, self.good = text, good

    def sketch(self, pen, w, h):
        color, turn = TEAL if self.good else RED, -8 * pi / 180
        for grow, width in ((0, 4), (-9, 1.5)):
            a, b = self.px(92 + grow), self.px(37 + grow)
            corners = [(-a, -b), (a, -b), (a, b), (-a, b), (-a, -b)]
            flat = [
                v
                for x, y in corners
                for v in (w / 2 + x * cos(turn) - y * sin(turn), h / 2 + x * sin(turn) + y * cos(turn))
            ]
            pen.path(flat, color, self.px(width))
        self.words(w / 2, h / 2, self.text, 24, color, True, angle=8)


class Train(Painted):
    """Something is running. A square travels along a short line."""

    def __init__(self, shell, parent):
        super().__init__(shell, parent, 22, shell.px(110))
        self.step, self.job = 0, ""

    def start(self):
        if not self.job:
            self._move()

    def _move(self):
        self.step = (self.step + 1) % 60
        self.paint()
        self.job = self.after(45, self._move)

    def stop(self):
        if self.job:
            self.after_cancel(self.job)
        self.job = ""

    def sketch(self, pen, w, h):
        y, end = h / 2, w - self.px(8)
        pen.path((self.px(8), y, end, y), OFF, self.px(5))
        x = self.px(8) + (end - self.px(8)) * (0.5 - cos(self.step / 60 * 2 * pi) / 2)
        pen.box(x - self.px(7), y - self.px(7), x + self.px(7), y + self.px(7), self.px(3), LATE)


class Slide(tk.Canvas):
    """A slim scroll bar in the colours of the page."""

    def __init__(self, shell, parent, move):
        super().__init__(
            parent, width=shell.px(12), height=1, bg=PAPER, highlightthickness=0, bd=0, takefocus=False
        )
        self.shell, self.move, self.ends, self.held = shell, move, (0.0, 1.0), None
        self.bind("<Configure>", lambda _: self.show())
        self.bind("<Button-1>", self._take)
        self.bind("<B1-Motion>", self._drag)

    def set(self, low, high):
        self.ends = float(low), float(high)
        self.show()

    def show(self):
        self.delete("all")
        h, r = self.winfo_height(), self.shell.px(3)
        top, end = (max(r, min(h - r, v * h)) for v in self.ends)
        self.create_line(
            self.shell.px(6),
            top + r,
            self.shell.px(6),
            max(end - r, top + r + 1),
            fill=OFF,
            width=r * 2,
            capstyle="round",
        )

    def _take(self, event):
        at = event.y / max(self.winfo_height(), 1)
        low, high = self.ends
        self.held = at - low if low <= at <= high else (high - low) / 2
        self._drag(event)

    def _drag(self, event):
        if self.held is not None:
            self.move("moveto", max(0.0, event.y / max(self.winfo_height(), 1) - self.held))


class Card(Press):
    """A large choice with an icon, a name and one line about it."""

    def __init__(self, shell, parent, icon, name, hint, command, chosen):
        self.icon, self.name, self.hint, self.chosen = icon, name, hint, chosen
        super().__init__(shell, parent, name, command)
        tk.Canvas.configure(self, height=shell.px(168), width=shell.px(180))

    def configure(self, cnf=None, **options):
        text = options.pop("text", None)
        if text is not None:
            self.shown = text
            self._refresh()
        return tk.Canvas.configure(self, cnf, **options) if cnf or options else None

    config = configure

    def sketch(self, pen, w, h):
        edge = self.px(2)
        pen.box(
            edge,
            edge,
            w - edge,
            h - edge,
            self.px(14),
            MINT if self.chosen else "#ffffff",
            TEAL if self.chosen or self.over else OFF,
            self.px(3 if self.chosen else 1),
        )
        if self.focus_get() == self:
            pen.box(0, 0, w, h, self.px(15), None, LATE, self.px(2))
        x, y = self.px(42), self.px(42)
        pen.disc(x, y, self.px(22), TEAL if self.chosen else "#eef2f7")
        pen.icon(self.icon, x, y, self.px(25), "#ffffff" if self.chosen else INK, self.px(2.2))
        spot = w - self.px(32)
        pen.disc(
            spot,
            y,
            self.px(10),
            TEAL if self.chosen else "#ffffff",
            TEAL if self.chosen else OFF,
            self.px(2.5),
        )
        if self.chosen:
            pen.icon("tick", spot, y, self.px(14), "#ffffff", self.px(2.4))
        self.words(self.px(20), self.px(88), self.shown, 17, INK, True, anchor="w")
        self.words(self.px(20), self.px(106), self.hint, 13, SUB, anchor="nw", width=w - self.px(38))


def amount(size):
    """A file size in the largest unit that keeps it readable."""
    for unit in ("B", "KB", "MB", "GB"):
        if size < 1024 or unit == "GB":
            return f"{size:.0f} {unit}" if unit in ("B", "KB") or size >= 100 else f"{size:.1f} {unit}"
        size /= 1024
    return ""
