"""
JJ Storybook — CustomTkinter edition.

A bright, whimsical picture-book look, built around a tall strip of artwork that
stands full height down the right-hand edge of the window:
  * butter-cream background, thick cartoon-ink outlines and hard drop shadows,
  * a string of bunting across the top,
  * a bouncy multicoloured heading with a little cat-face badge,
  * pastel "sticker" cards with a coloured title tab,
  * a trail of paw prints, filled in rainbow colours, as the progress bar,
  * amber Run button, tomato-red Abort button.

It has the same function names as the other JJ styles (apply_theme, card, status_chip,
warning_button, log_box, AccentButton, MenuBar, dark_menu), so an app can switch by
changing its import.

How to use in a CustomTkinter app:

    import customtkinter as ctk
    import jj_storybook_ctk as jj

    jj.apply_theme()                              # BEFORE creating the main window
    app = ctk.CTk()
    jj.SideArt(app, "strip.jpg").pack(side="right", fill="y")   # pack this FIRST
    main = ctk.CTkFrame(app, fg_color="transparent"); main.pack(side="left", fill="both", expand=True)
    jj.Bunting(main).pack(fill="x")
    bar = jj.MenuBar(main)
    head = jj.Heading(main, "PLEX", "Cat-a-Log", "your movies, all in a row"); head.pack(fill="x")
    sticker, body = jj.card(main, "Files", tint=jj.MINT, tab=jj.TOMATO)
    trail = jj.PawTrail(main); trail.pack(fill="x"); trail.set(0.4)
    head.set_busy(True)                           # the letters bounce;  head.celebrate() = party

Run this file directly to see a demo window. Requires: pip install customtkinter Pillow
(tested with CustomTkinter 6.0)
"""

import math
import os
import sys
import time
import tkinter as tk
import tkinter.font as tkfont
from tkinter import Menu

import customtkinter as ctk

# ---------------------------------------------------------------- palette
BG = "#fff3d1"          # butter-cream window background
INK = "#3a2a1e"         # the cartoon outline colour, and the main text
WHITE = "#fffdf5"       # entry fields, plain buttons
CARD = "#fffaf0"
CARD_2 = "#ffe9b0"      # raised items, About's coffee card
INSET = "#fffdf5"
BORDER = INK
TEXT = INK
MUTED = "#7a6551"       # secondary text
DISABLED = "#a09375"
FAINT = "#8f7f68"
# pastel sticker fills
MINT, SKY, PEACH, LILAC, BUTTER = "#c9ecb4", "#bde4f4", "#ffd6ad", "#e3d4f7", "#ffe58a"
# bright accents (title tabs, heading letters, paws, bunting)
TOMATO, TEAL, PLUM, SUN, BLUE, PINK = "#e4572e", "#13a89e", "#8e5bd9", "#ffc233", "#2f7fe8", "#ff5d8f"
GOLD = "#f5a000"        # Plex amber: Run button and checkmarks' friend
GOLD_HOVER = "#ffb62e"
GOLD_INK = INK
ABORT, ABORT_HOVER = "#d62828", "#ef4444"
GREEN = "#1f9d55"       # OK / found
AMBER = "#c2570c"       # warnings (dark enough to read on cream)
RED = "#d62828"         # errors
LINK = "#b4470b"
SELECTED = "#ffd966"    # menu / dropdown hover
HOVER = "#ffe8a3"       # hover on plain buttons
SCROLL, SCROLL_HOVER = "#e0c58a", "#c9a85a"
DISABLED_FILL, DISABLED_EDGE = "#eadfc4", "#bdae8c"
WARN_FILL, WARN_HOVER = "#ffd43b", "#ffe066"
RAINBOW = (TOMATO, SUN, TEAL, BLUE, PLUM, PINK)

# Fonts differ by platform: Tk silently swaps a missing font for another one.
if sys.platform == "win32":
    UI_FONT, MONO_FONT = "Trebuchet MS", "Consolas"
elif sys.platform == "darwin":
    UI_FONT, MONO_FONT = "Trebuchet MS", "Menlo"
else:
    UI_FONT, MONO_FONT = "DejaVu Sans", "DejaVu Sans Mono"
_HEAD_CHOICES = ("Comic Sans MS", "Segoe Print", "Ink Free", "Comic Neue", "Comic Relief", "Chilanka",
                 "Purisa", "Trebuchet MS")     # the last few are for Linux (fonts-comic-neue, fonts-chilanka...)
_head_family = []


# ---------------------------------------------------------------- helpers
def _scale(widget):
    """How much bigger than 'design size' pixels are on this screen (DPI x text size).
    Plain tk widgets aren't scaled by CustomTkinter, so the drawn pieces do it themselves."""
    try:
        return ctk.ScalingTracker.get_widget_scaling(widget)
    except Exception:
        return 1.0


def head_font(widget):
    """The first installed font of the whimsical headline fonts (needs a window to exist)."""
    if not _head_family:
        have = set(tkfont.families(widget))
        _head_family.append(next((f for f in _HEAD_CHOICES if f in have), UI_FONT))
    return _head_family[0]


def _ink_on(colour):
    """Dark lettering on a light colour, white on a dark one."""
    r, g, b = (int(colour[i:i + 2], 16) for i in (1, 3, 5))
    return INK if (0.299 * r + 0.587 * g + 0.114 * b) > 150 else "#ffffff"


def _line(s, n=1.0):
    return max(1, round(n * s))


# ---------------------------------------------------------------- theme
def apply_theme():
    """Load CustomTkinter's theme, then recolour it. Every widget made afterwards picks it
    up. Call before creating the main window."""
    ctk.set_appearance_mode("light")
    ctk.set_default_color_theme("blue")
    theme = ctk.ThemeManager.theme

    def put(widget, **values):
        for key, value in values.items():
            theme[widget][key] = [value, value] if isinstance(value, str) and value != "transparent" else value

    put("CTk", fg_color=BG)
    put("CTkToplevel", fg_color=BG)
    put("CTkFrame", corner_radius=16, fg_color=CARD, top_fg_color=CARD_2, border_color=INK)
    put("CTkButton", corner_radius=12, border_width=2, fg_color=WHITE, hover_color=HOVER,
        border_color=INK, text_color=INK, text_color_disabled=DISABLED)
    put("CTkLabel", text_color=INK)
    put("CTkEntry", corner_radius=10, border_width=2, fg_color=WHITE, border_color=INK,
        text_color=INK, placeholder_text_color=FAINT)
    put("CTkCheckBox", corner_radius=6, border_width=2, fg_color=TEAL, border_color=INK,
        hover_color="#0e8a82", checkmark_color="#ffffff", text_color=INK, text_color_disabled=DISABLED)
    put("CTkSwitch", fg_color=SCROLL, progress_color=TEAL, button_color=INK,
        button_hover_color=INK, text_color=INK, text_color_disabled=DISABLED)
    put("CTkRadioButton", fg_color=TEAL, border_color=INK, hover_color="#0e8a82",
        text_color=INK, text_color_disabled=DISABLED)
    put("CTkProgressBar", fg_color=DISABLED_FILL, progress_color=GOLD, border_color=INK)
    put("CTkSlider", fg_color=DISABLED_FILL, progress_color=GOLD, button_color=TOMATO, button_hover_color=ABORT_HOVER)
    put("CTkOptionMenu", corner_radius=10, fg_color=WHITE, button_color=SUN, button_hover_color=GOLD_HOVER,
        text_color=INK, text_color_disabled=DISABLED)
    put("CTkComboBox", corner_radius=10, border_width=2, fg_color=WHITE, border_color=INK,
        button_color=SUN, button_hover_color=GOLD_HOVER, text_color=INK, text_color_disabled=DISABLED)
    put("CTkScrollbar", button_color=SCROLL, button_hover_color=SCROLL_HOVER)
    put("CTkSegmentedButton", corner_radius=10, border_width=2, fg_color=DISABLED_FILL, selected_color=GOLD,
        selected_hover_color=GOLD_HOVER, unselected_color=WHITE, unselected_hover_color=HOVER,
        text_color=INK, text_color_disabled=DISABLED)
    put("CTkTextbox", corner_radius=14, border_width=2, fg_color=INSET, border_color=INK, text_color=INK,
        scrollbar_button_color=SCROLL, scrollbar_button_hover_color=SCROLL_HOVER)
    put("CTkScrollableFrame", label_fg_color=CARD_2)
    put("DropdownMenu", fg_color=WHITE, hover_color=SELECTED, text_color=INK)
    theme["CTkFont"]["family"] = UI_FONT


# ---------------------------------------------------------------- the artwork down the right edge
class SideArt(tk.Canvas):
    """A tall picture standing flush against the right edge of the window, always the full
    height of the window (its shape kept: the width follows). Pack it FIRST, side="right",
    fill="y", and pack the rest of the app in a frame beside it."""

    def __init__(self, parent, path, bg=BG):
        super().__init__(parent, bg=bg, width=1, highlightthickness=0, bd=0)
        self._src, self._h, self._photo, self._job = None, 0, None, None
        try:
            from PIL import Image
            self._src = Image.open(path).convert("RGB")
        except Exception:
            pass                      # no picture, no strip: the app still works
        self.bind("<Configure>", self._changed)

    def _changed(self, event):
        if self._src is None or event.height < 100 or event.height == self._h:
            return
        if self._job:
            self.after_cancel(self._job)
        self._job = self.after(40, self._render)      # wait out a window drag

    def _render(self):
        from PIL import Image, ImageTk
        self._job = None
        h = self.winfo_height()
        if h < 100 or h == self._h:
            return
        self._h = h
        w = max(1, round(h * self._src.width / self._src.height))
        self._photo = ImageTk.PhotoImage(self._src.resize((w, h), Image.LANCZOS))
        self.configure(width=w)
        self.delete("all")
        self.create_image(0, 0, image=self._photo, anchor="nw")


# ---------------------------------------------------------------- bunting
class Bunting(tk.Canvas):
    """A string of rainbow pennants swagged across the top."""

    def __init__(self, parent, height=22, bg=BG):
        super().__init__(parent, bg=bg, highlightthickness=0, bd=0)
        self.configure(height=round(height * _scale(self)))
        self.bind("<Configure>", lambda e: self._draw(e.width))

    def _draw(self, w):
        s = _scale(self)
        self.delete("all")
        n = max(1, round(w / (170 * s)))
        swag, top, sag, per = w / n, 3 * s, 7 * s, 5

        def y(x):
            return top + sag * math.sin(math.pi * ((x % swag) / swag))
        pts = []
        for i in range(int(w / (3 * s)) + 2):
            x = min(i * 3 * s, w)
            pts += [x, y(x) if x < w else top]
        self.create_line(pts, fill=INK, width=_line(s, 1.6), smooth=False)
        k = 0
        for sw in range(n):
            for j in range(per):
                cx = sw * swag + (j + 0.5) * swag / per
                half = swag / per * 0.38
                x0, x1 = cx - half, cx + half
                self.create_polygon(x0, y(x0), x1, y(x1), cx, y(cx) + 14 * s,
                                    fill=RAINBOW[k % len(RAINBOW)], outline=INK, width=_line(s, 1.5))
                k += 1
        for sw in range(n + 1):
            x = sw * swag
            self.create_oval(x - 3 * s, top - 3 * s, x + 3 * s, top + 3 * s, fill=SUN, outline=INK, width=_line(s, 1.5))


# ---------------------------------------------------------------- the heading
class Heading(tk.Canvas):
    """The app's name in bouncy, outlined, multicoloured letters beside a little cat-face
    badge (a nod to Plex's chevron). set_busy(True/False) changes how lively the bounce is;
    celebrate() makes the letters jump for a couple of seconds."""

    def __init__(self, parent, first="PLEX", second="Cat-a-Log", tagline="", height=80, bg=BG):
        super().__init__(parent, bg=bg, highlightthickness=0, bd=0)
        self.first, self.second, self.tagline, self._h = first, second, tagline, height
        self.configure(height=round(height * _scale(self)))
        self._letters, self._phase = [], 0.0
        self._mode, self._busy, self._flash_until, self._timer = "idle", False, 0.0, None
        self.bind("<Configure>", lambda e: self._draw(e.width, e.height))
        self.bind("<Destroy>", self._stop, add="+")
        self._tick()

    def set_busy(self, busy):
        self._busy = busy
        if self._mode != "party":
            self._mode = "busy" if busy else "idle"

    def celebrate(self, seconds=2.4):
        self._mode, self._flash_until = "party", time.monotonic() + seconds

    # -- drawing
    def _cat_badge(self, x0, y0, s):
        """A dark rounded square with ears, whiskers and an amber chevron."""
        size = 50 * s
        x1, y1 = x0 + size, y0 + size
        ear = "#2b2c30"
        for sign, ex in ((1, x0), (-1, x1)):
            a = (ex + sign * 3 * s, y0 + 6 * s)
            b = (ex + sign * 8 * s, y0 - 13 * s)
            c = (ex + sign * 24 * s, y0 + 2 * s)
            self.create_polygon(*a, *b, *c, fill=ear, outline=INK, width=_line(s, 2))
            self.create_polygon(ex + sign * 8 * s, y0 + 1 * s, ex + sign * 10 * s, y0 - 6 * s,
                                ex + sign * 17 * s, y0 + 1 * s, fill=PINK, outline="")
        self.create_polygon(x0 + 14 * s, y0, x1 - 14 * s, y0, x1, y0, x1, y0 + 14 * s, x1, y1 - 14 * s, x1, y1,
                            x1 - 14 * s, y1, x0 + 14 * s, y1, x0, y1, x0, y1 - 14 * s, x0, y0 + 14 * s, x0, y0,
                            smooth=True, fill=ear, outline=INK, width=_line(s, 2))
        cx, cy = (x0 + x1) / 2, (y0 + y1) / 2 + 2 * s
        chev = [(-8, -14), (-2, -14), (10, 0), (-2, 14), (-8, 14), (4, 0)]
        self.create_polygon([c for px, py in chev for c in (cx + px * s * 0.95, cy + py * s * 0.95)],
                            fill=GOLD, outline="")
        for dy, tilt in ((-6, -5), (2, 0), (10, 5)):             # whiskers, both sides
            for sign, edge in ((-1, x0), (1, x1)):
                self.create_line(edge, cy + dy * s, edge + sign * 15 * s, cy + (dy + tilt) * s, fill=INK, width=_line(s, 1.8))

    def _sparkle(self, x, y, r, colour):
        k = r * 0.28
        self.create_polygon(x, y - r, x + k, y - k, x + r, y, x + k, y + k, x, y + r, x - k, y + k, x - r, y, x - k, y - k,
                            fill=colour, outline=INK, width=1)

    def _draw(self, w, h):
        if w < 60 or h < 40:
            return
        s = _scale(self)
        self.delete("all")
        family = head_font(self)
        text = self.first + " " + self.second
        badge_w, gap, whisk, spacing = 50 * s, 18 * s, 15 * s, 1.5 * s
        size = 46 * s
        while True:                       # shrink the lettering until the whole heading fits the width
            font = tkfont.Font(family=family, size=-round(size), weight="bold")
            widths = [font.measure(ch) for ch in text]
            title_w = sum(widths) + spacing * (len(text) - 1)
            total = badge_w + 2 * whisk + gap + title_w
            if total <= w - 56 * s or size <= 24 * s:
                break
            size -= 2 * s
        gx = (w - total) / 2
        self._cat_badge(gx + whisk, h * 0.30, s)
        x = gx + 2 * whisk + badge_w + gap
        cy = h * 0.46
        radius = 2.6 * s
        offsets = [(radius * math.cos(a * math.pi / 6), radius * math.sin(a * math.pi / 6)) for a in range(12)]
        self._letters = []
        for i, (ch, cw) in enumerate(zip(text, widths)):
            colour = GOLD if i < len(self.first) else RAINBOW[(i - len(self.first)) % len(RAINBOW)]
            ids = []
            if ch != " ":
                cxl = x + cw / 2
                for dx, dy in offsets:
                    ids.append((self.create_text(cxl + dx, cy + dy, text=ch, font=font, fill=INK, angle=0), dx, dy))
                ids.append((self.create_text(cxl, cy, text=ch, font=font, fill=colour, angle=0), 0, 0))
                self._letters.append({"x": cxl, "y": cy, "ids": ids, "tilt": (-5, 4, -3, 5)[i % 4], "i": i})
            x += cw + spacing
        if self.tagline:
            tag = tkfont.Font(family=UI_FONT, size=-round(13 * s), slant="italic", weight="bold")
            self.create_text(gx + 2 * whisk + badge_w + gap + title_w / 2, h * 0.9, text=self.tagline, font=tag, fill=MUTED)
        left_edge, right_edge = gx - 4 * s, gx + total + 4 * s          # twinkles sit just outside the title group
        for side, dx, fy, r, col in ((-1, 14, 0.26, 9, SUN), (-1, 34, 0.7, 5, PINK), (1, 14, 0.22, 10, TEAL),
                                     (1, 30, 0.66, 6, SUN), (1, 8, 0.9, 4, PLUM)):
            edge = left_edge if side < 0 else right_edge
            self._sparkle(edge + side * dx * s, h * fy, r * s, col)
        self._apply()

    # -- the bounce
    def _apply(self):
        s = _scale(self)
        amp, wob = {"idle": (2.2, 2.5), "busy": (6.0, 6.0), "party": (12.0, 12.0)}[self._mode]
        for L in self._letters:
            wave = math.sin(self._phase + L["i"] * 0.75)
            y = L["y"] - abs(wave) * amp * s if self._mode == "party" else L["y"] + wave * amp * s
            angle = L["tilt"] + wob * math.sin(self._phase * 0.9 + L["i"] * 1.1)
            for item, dx, dy in L["ids"]:
                self.coords(item, L["x"] + dx, y + dy)
                self.itemconfigure(item, angle=angle)

    def _tick(self):
        if self._mode == "party" and time.monotonic() > self._flash_until:
            self._mode = "busy" if self._busy else "idle"
        speed, delay = {"idle": (0.28, 110), "busy": (0.55, 45), "party": (0.9, 40)}[self._mode]
        self._phase += speed
        self._apply()
        self._timer = self.after(delay, self._tick)

    def _stop(self, _event=None):
        if self._timer:
            try:
                self.after_cancel(self._timer)
            except tk.TclError:
                pass
            self._timer = None


# ---------------------------------------------------------------- paw-print progress bar
class PawTrail(tk.Canvas):
    """A progress bar of paw prints walking along the window. Each one is coloured in as the
    job moves on. Use set(0..1)."""

    def __init__(self, parent, height=40, bg=BG):
        super().__init__(parent, bg=bg, highlightthickness=0, bd=0)
        self._value = 0.0
        self.configure(height=round(height * _scale(self)))
        self.bind("<Configure>", lambda e: self._draw())

    def set(self, value):
        self._value = max(0.0, min(1.0, value))
        self._draw()

    def _paw(self, cx, cy, s, fill, outline, dash=None):
        lw = _line(s, 1.6)
        kw = {"fill": fill, "outline": outline, "width": lw}
        if dash:
            kw["dash"] = dash
        self.create_oval(cx - 8 * s, cy - 2 * s, cx + 8 * s, cy + 9 * s, **kw)
        for dx, dy in ((-10, -5), (-3.6, -10.5), (3.6, -10.5), (10, -5)):
            self.create_oval(cx + (dx - 3.4) * s, cy + (dy - 3.8) * s, cx + (dx + 3.4) * s, cy + (dy + 3.8) * s, **kw)

    def _draw(self):
        w, h = self.winfo_width(), self.winfo_height()
        if w < 80:
            return
        s = _scale(self)
        self.delete("all")
        left, right = 18 * s, w - 58 * s
        n = max(4, int((right - left) // (34 * s)))
        done = self._value * n
        for i in range(n):
            cx = left + i * (right - left) / (n - 1)
            cy = h / 2 + (5 * s if i % 2 else -4 * s)
            if i + 1 <= done + 1e-9:
                self._paw(cx, cy, s, RAINBOW[i % len(RAINBOW)], INK)
            elif i < done:
                self._paw(cx, cy, s, "#ffe9b0", INK)            # the one being coloured in right now
            else:
                self._paw(cx, cy, s, BG, "#cdb88a", dash=(round(3 * s), round(2 * s)))
        pct = f"{round(self._value * 100)}%" if self._value > 0 else ""
        self.create_text(w - 8 * s, h / 2, text=pct, anchor="e", fill=INK,
                         font=(UI_FONT, -round(15 * s), "bold"))


# ---------------------------------------------------------------- building blocks
def card(parent, title=None, tint=MINT, tab=TOMATO, **pack):
    """A pastel sticker with a thick ink outline and a hard drop shadow. With a title, a
    coloured tab sits at the top left. Returns (card, body): put widgets in body.
    The card is packed with `pack` (default: fill x, 12px gap below)."""
    wrap = ctk.CTkFrame(parent, fg_color="transparent", corner_radius=0)
    wrap.pack(**(pack or {"fill": "x", "pady": (0, 8)}))
    shadow = ctk.CTkFrame(wrap, fg_color=INK, corner_radius=18, border_width=0)
    off = round(5 * _scale(wrap))        # plain Tk placement: CustomTkinter won't take width/height here
    tk.Place.place_configure(shadow, x=off, y=off, relwidth=1, relheight=1, width=-off, height=-off)
    frame = ctk.CTkFrame(wrap, fg_color=tint, border_width=3, border_color=INK, corner_radius=18)
    frame.pack(fill="both", expand=True, padx=(0, 5), pady=(0, 5))
    body = ctk.CTkFrame(frame, fg_color="transparent")
    body.pack(fill="both", expand=True, padx=16, pady=(10 if title else 12, 12))
    if title:
        pill = ctk.CTkFrame(body, fg_color=tab, border_width=2, border_color=INK, corner_radius=14)
        pill.pack(anchor="w", pady=(0, 8))
        ctk.CTkLabel(pill, text=title, text_color=_ink_on(tab), anchor="w",
                     font=ctk.CTkFont(family=head_font(parent), size=15, weight="bold")
                     ).pack(padx=14, pady=(1, 3))
    return frame, body


def status_chip(parent, text=""):
    """Pill holding a status dot and its text (e.g. "connected"). Returns (dot, label).
    Colour the dot with dot.configure(text_color=GREEN / AMBER / RED)."""
    chip = ctk.CTkFrame(parent, fg_color=WHITE, border_width=2, border_color=INK, corner_radius=14)
    chip.pack(side="left", padx=(8, 0))
    dot = ctk.CTkLabel(chip, text="●", font=ctk.CTkFont(size=13), width=14)
    dot.pack(side="left", padx=(10, 4), pady=2)
    label = ctk.CTkLabel(chip, text=text, font=ctk.CTkFont(size=12, weight="bold"), text_color=MUTED)
    label.pack(side="left", padx=(0, 12), pady=2)
    return dot, label


def warning_button(parent, text, command=None, **kwargs):
    """Sunny yellow button for "read this first" information."""
    return ctk.CTkButton(parent, text="⚠  " + text, command=command,
                         fg_color=WARN_FILL, hover_color=WARN_HOVER, border_color=INK,
                         text_color=INK, font=ctk.CTkFont(size=12, weight="bold"), **kwargs)


def log_box(parent, **kwargs):
    """A sheet of notepaper: monospaced ink text on cream, with a thick outline."""
    return ctk.CTkTextbox(parent, font=ctk.CTkFont(family=MONO_FONT, size=12), **kwargs)


class AccentButton(ctk.CTkButton):
    """Chunky action button: kind="primary" (Plex amber, e.g. Run) or "danger" (tomato red,
    e.g. Abort). Both have an ink outline. They turn flat beige while disabled, so a button
    never looks clickable when it isn't."""

    COLOURS = {"primary": (GOLD, GOLD_HOVER, INK), "danger": (ABORT, ABORT_HOVER, "#ffffff")}

    def __init__(self, *args, kind="primary", **kwargs):
        self._accent, hover, ink = self.COLOURS[kind]
        kwargs.setdefault("font", ctk.CTkFont(size=14, weight="bold"))
        kwargs.setdefault("height", 38)
        super().__init__(*args, hover_color=hover, border_width=2, border_color=INK, text_color=ink,
                         text_color_disabled=DISABLED, **kwargs)
        self._apply_state()

    def _apply_state(self):
        disabled = self.cget("state") == "disabled"
        super().configure(fg_color=DISABLED_FILL if disabled else self._accent,
                          border_color=DISABLED_EDGE if disabled else INK)

    def configure(self, require_redraw=False, **kwargs):
        super().configure(require_redraw=require_redraw, **kwargs)
        if "state" in kwargs:
            self._apply_state()


def dark_menu(root):
    """A drop-down / right-click menu (tkinter.Menu) in the storybook colours."""
    return Menu(root, tearoff=0, bg=WHITE, fg=INK, activebackground=SELECTED,
                activeforeground=INK, disabledforeground=DISABLED,
                borderwidth=2, relief="solid", activeborderwidth=0, font=(UI_FONT, 10))


class MenuBar(ctk.CTkFrame):
    """Menu bar made of buttons that open the drop-down menus (Windows' own bar can't be
    coloured). Alt+letter still opens a menu.

        bar = MenuBar(main_frame)
        file_menu = bar.add_menu("File", "f")
        file_menu.add_command(label="Exit", command=...)

    For an Exit item, close via app.after(10, app.destroy) so the menu finishes closing first."""

    def __init__(self, parent):
        super().__init__(parent, fg_color="transparent", corner_radius=0)
        self.pack(fill="x", padx=8, pady=(2, 0))
        self._app = parent.winfo_toplevel()

    def add_menu(self, label, key=None):
        menu = dark_menu(self._app)
        btn = ctk.CTkButton(self, text=label, width=10, height=28, corner_radius=10,
                            fg_color="transparent", hover_color=SELECTED, border_width=0,
                            text_color=INK, font=ctk.CTkFont(size=13, weight="bold"))
        btn.pack(side="left", padx=(0, 2))

        def reset_highlight(_event=None):
            try:
                btn.configure(fg_color="transparent")
            except tk.TclError:
                pass  # the window was closed while the menu was open

        menu.bind("<Unmap>", reset_highlight, add="+")

        def open_menu(_event=None):
            btn.configure(fg_color=SELECTED)
            try:
                menu.tk_popup(btn.winfo_rootx(), btn.winfo_rooty() + btn.winfo_height() + 2)
                menu.grab_release()
            except tk.TclError:
                pass
            if sys.platform == "win32":  # there, tk_popup waits until the menu closes
                reset_highlight()
            return "break"

        btn.configure(command=open_menu)
        if key:
            self._app.bind_all(f"<Alt-{key.lower()}>", open_menu)
            self._app.bind_all(f"<Alt-{key.upper()}>", open_menu)
        return menu


# ---------------------------------------------------------------- demo
def _demo(art_path=None):
    apply_theme()
    app = ctk.CTk()
    app.title("JJ Storybook - demo")
    app.geometry("1000x820")
    if art_path:
        SideArt(app, art_path).pack(side="right", fill="y")
    main = ctk.CTkFrame(app, fg_color="transparent", corner_radius=0)
    main.pack(side="left", fill="both", expand=True)

    Bunting(main).pack(fill="x")
    bar = MenuBar(main)
    bar.add_menu("File", "f").add_command(label="Exit", command=lambda: app.after(10, app.destroy))
    chips = ctk.CTkFrame(bar, fg_color="transparent")
    chips.pack(side="right")
    dot, _ = status_chip(chips, "connected")
    dot.configure(text_color=GREEN)
    head = Heading(main, "PLEX", "Cat-a-Log", "your movies, all in a row")
    head.pack(fill="x", padx=12, pady=(4, 6))

    body = ctk.CTkFrame(main, fg_color="transparent")
    body.pack(fill="both", expand=True, padx=12, pady=(0, 12))
    _c, files = card(body, "Files", MINT, TOMATO)
    for label, ph in (("Input:", "Select input file..."), ("Output:", "Auto-generated or browse...")):
        row = ctk.CTkFrame(files, fg_color="transparent")
        row.pack(fill="x", pady=3)
        ctk.CTkLabel(row, text=label, width=80, anchor="w").pack(side="left")
        ctk.CTkEntry(row, placeholder_text=ph).pack(side="left", fill="x", expand=True, padx=6)
        ctk.CTkButton(row, text="Browse", width=80).pack(side="left")
    _c, opts = card(body, "Options", SKY, PLUM)
    row = ctk.CTkFrame(opts, fg_color="transparent")
    row.pack(fill="x", pady=4)
    ctk.CTkCheckBox(row, text="Keep subtitles").pack(side="left", padx=(0, 16))
    ctk.CTkOptionMenu(row, values=["MKV", "MOV", "MP4"], width=120).pack(side="left", padx=(0, 16))
    warning_button(row, "Important Information", width=200).pack(side="left")
    actions = ctk.CTkFrame(opts, fg_color="transparent")
    actions.pack(anchor="e", pady=(8, 0))
    run = AccentButton(actions, text="Run", width=150)
    run.pack(side="left", padx=(0, 8))
    abort = AccentButton(actions, text="Abort", width=110, kind="danger", state="disabled")
    abort.pack(side="left")

    trail = PawTrail(body)
    trail.pack(fill="x", pady=(0, 6))
    log = log_box(body)
    log.pack(fill="both", expand=True)
    log.insert("end", "Press Run: the letters bounce and the paw prints fill in. Abort stops it.\n")

    state = {"running": False, "value": 0.0}

    def step():
        if not state["running"]:
            return
        state["value"] += 0.01
        trail.set(state["value"])
        if state["value"] >= 1:
            stop(done=True)
        else:
            app.after(60, step)

    def start():
        state.update(running=True, value=0.0)
        run.configure(state="disabled"); abort.configure(state="normal")
        head.set_busy(True)
        log.insert("end", "Running...\n")
        step()

    def stop(done=False):
        state["running"] = False
        run.configure(state="normal"); abort.configure(state="disabled")
        head.set_busy(False)
        if done:
            head.celebrate()
        trail.set(0)
        log.insert("end", "Finished.\n" if done else "Aborted.\n")

    run.configure(command=start)
    abort.configure(command=stop)
    app.mainloop()


if __name__ == "__main__":
    # python jj_storybook_ctk.py [picture]   (with no picture, one beside this file is used, if there is one)
    here = os.path.join(os.path.dirname(os.path.abspath(__file__)), "film strip cat 04.jpg")
    _demo(sys.argv[1] if len(sys.argv) > 1 else here if os.path.exists(here) else None)
