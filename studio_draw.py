"""
Canvas-Zeichenhelfer im „TV-Studio“-Look.

Der tkinter-Canvas kennt weder Verläufe noch Alpha. Deshalb:
    - radialer Hintergrund = gestapelte, konzentrische Ovale
    - plastische Kachel   = Verlaufsstreifen + Lichtlinie oben + dunkle Kante unten + Schatten
    - Text mit Schatten   = zwei Text-Items übereinander

Alle Farben kommen aus den Studio-Slots in `resources.py`.
"""

import tkinter as tk

import resources as r
from anim import blend


# ---------------------------------------------------------------------------
# Radialer Hintergrund
# ---------------------------------------------------------------------------

_MID_STOP = 0.45   # Position der Mittelfarbe (wie im Mockup: center 0 %, mid 45 %, edge 100 %)
_COVER = 0.8       # Radius-Faktor des äußersten Ovals (deckt alle Ecken ab)


def _bg_color(frac, colors):
    center, mid, edge = colors
    if frac >= _MID_STOP:
        return blend(mid, edge, (frac - _MID_STOP) / (1 - _MID_STOP))
    return blend(center, mid, frac / _MID_STOP)


def _default_colors():
    return (r.BG_CENTER, r.BG_MID, r.BG_EDGE)


def radial_background(canvas, w, h, tag, colors=None, steps=40):
    """Zeichnet den Studio-Hintergrund. Gibt die Oval-IDs (außen → innen) zurück."""
    colors = colors or _default_colors()
    cx, cy = 0.5 * w, 0.42 * h
    ids = []
    fracs = getattr(canvas, "_bg_fracs", None)
    if fracs is None:
        fracs = canvas._bg_fracs = {}
    for i in range(steps):
        frac = 1.0 - i / steps
        rx, ry = frac * _COVER * w, frac * _COVER * h
        oid = canvas.create_oval(cx - rx, cy - ry, cx + rx, cy + ry,
                                 fill=_bg_color(frac, colors), outline="", tags=(tag,))
        fracs[oid] = frac
        ids.append(oid)
    return ids


def recolor_background(canvas, ids, t, base="#000000", colors=None):
    """Färbt den Hintergrund auf blend(base, Zielfarbe, t) — z. B. Fade-in aus Schwarz."""
    colors = colors or _default_colors()
    fracs = getattr(canvas, "_bg_fracs", {})
    for oid in ids:
        target = _bg_color(fracs.get(oid, 1.0), colors)
        canvas.itemconfig(oid, fill=blend(base, target, t))


# ---------------------------------------------------------------------------
# Kachel + Text
# ---------------------------------------------------------------------------

def draw_tile(canvas, x, y, w, h, tag, top=None, bottom=None, edge=None,
              outline=None, bands=8):
    """Plastische Kachel: Schatten, Verlauf, Lichtlinie oben, dunkle Kante unten."""
    top = top or r.TILE_TOP
    bottom = bottom or r.TILE_BOTTOM
    edge = edge or r.TILE_EDGE
    if w <= 0 or h <= 0:
        return
    canvas.create_rectangle(x, y + 3, x + w, y + h + 3, fill=edge, outline="", tags=(tag,))
    band_h = h / bands
    for i in range(bands):
        color = blend(top, bottom, i / max(1, bands - 1))
        y0 = y + i * band_h
        canvas.create_rectangle(x, y0, x + w, y0 + band_h + 1, fill=color,
                                outline="", tags=(tag,))
    canvas.create_line(x, y + 1, x + w, y + 1, fill=blend(top, "#ffffff", 0.25),
                       width=2, tags=(tag,))
    canvas.create_line(x, y + h - 1, x + w, y + h - 1,
                       fill=blend(bottom, "#000000", 0.35), width=2, tags=(tag,))
    if outline:
        canvas.create_rectangle(x, y, x + w, y + h, outline=outline, width=2, tags=(tag,))


def shadow_text(canvas, x, y, text, font, fill, tag, offset=2, shadow="#000000", **kw):
    """Text mit Schlagschatten. Gibt (Schatten-ID, Text-ID) zurück."""
    sid = canvas.create_text(x + offset, y + offset, text=text, font=font,
                             fill=shadow, tags=(tag,), **kw)
    tid = canvas.create_text(x, y, text=text, font=font, fill=fill, tags=(tag,), **kw)
    return sid, tid


# ---------------------------------------------------------------------------
# Theme-Mini-Vorschau (DESIGN-Tab)
# ---------------------------------------------------------------------------

def draw_theme_preview(canvas, x, y, w, h, theme, tag):
    """Mini-Board (4×3, zwei Felder beantwortet), Score-Leiste und offene Frage.

    Farben kommen ausschließlich aus `theme` (nicht aus r.*). Alles bleibt in
    (x, y, x+w, y+h) — der Hintergrund ist deshalb aus verschachtelten
    Rechtecken statt aus Ovalen.
    """
    t = theme
    tags = (tag,)
    rings = 14
    for i in range(rings):
        f = 1 - i / rings
        col = blend(t["BG_MID"], t["BG_EDGE"], (f - 0.45) / 0.55) if f >= 0.45 \
            else blend(t["BG_CENTER"], t["BG_MID"], f / 0.45)
        ix, iy = (1 - f) * w / 2, (1 - f) * h / 2
        canvas.create_rectangle(x + ix, y + iy, x + w - ix, y + h - iy, fill=col,
                                outline="", tags=tags)
    pad = 0.04 * w
    gx = x + pad
    gw = w - 2 * pad
    gap = 0.015 * w
    col_w = (gw - 3 * gap) / 4
    yy = y + 0.04 * h
    cat_h, tile_h, vgap = 0.08 * h, 0.12 * h, 0.022 * h
    small = -max(6, int(cat_h * 0.42))
    for i, name in enumerate(("GESCH.", "SPORT", "FIRMA", "MUSIK")):
        cx = gx + i * (col_w + gap)
        canvas.create_rectangle(cx, yy, cx + col_w, yy + cat_h, fill=t["CAT_BG"],
                                outline="", tags=tags)
        canvas.create_rectangle(cx, yy + cat_h - 2, cx + col_w, yy + cat_h,
                                fill=t["ACCENT"], outline="", tags=tags)
        canvas.create_text(cx + col_w / 2, yy + cat_h / 2, text=name, fill="#ffffff",
                           font=(r.FONT, small), tags=tags)
    yy += cat_h + vgap
    answered = {(0, 2), (1, 1)}
    for row, value in enumerate((100, 200, 300)):
        for i in range(4):
            cx = gx + i * (col_w + gap)
            if (row, i) in answered:
                canvas.create_rectangle(cx, yy, cx + col_w, yy + tile_h, fill=t["DIM"],
                                        outline=t["CAT_BG"], tags=tags)
            else:
                draw_tile(canvas, cx, yy, col_w, tile_h, tag, top=t["TILE_TOP"],
                          bottom=t["TILE_BOTTOM"], edge=t["TILE_EDGE"], bands=4)
                shadow_text(canvas, cx + col_w / 2, yy + tile_h / 2, str(value),
                            (r.FONT, -max(7, int(tile_h * 0.45)), "bold"), t["ACCENT"], tag,
                            offset=1)
        yy += tile_h + vgap
    bar_h = 0.09 * h
    canvas.create_rectangle(gx, yy, gx + gw, yy + bar_h, fill=t["BG_EDGE"], outline="",
                            tags=tags)
    canvas.create_line(gx, yy, gx + gw, yy, fill=t["ACCENT"], width=2, tags=tags)
    for i, (name, pts) in enumerate((("Rot", 400), ("Blau", 200), ("Grün", 0))):
        cx = gx + gw * (i + 0.5) / 3
        canvas.create_text(cx, yy + bar_h / 2, text=f"{name} {pts}", fill="#ffffff",
                           font=(r.FONT, small), tags=tags)
    yy += bar_h + vgap
    q_h = y + h - 0.04 * h - yy
    draw_tile(canvas, gx, yy, gw, q_h, tag, top=t["TILE_TOP"], bottom=t["TILE_BOTTOM"],
              edge=t["TILE_EDGE"], bands=4)
    canvas.create_text(gx + gw / 2, yy + q_h * 0.42, text="WANN FIEL DIE BERLINER MAUER?",
                       fill="#ffffff", width=gw - 10, justify="center",
                       font=(r.FONT, -max(7, int(q_h * 0.2)), "bold"), tags=tags)
    canvas.create_text(gx + gw / 2, yy + q_h * 0.8, text="GESCHICHTE · 200",
                       fill=t["ACCENT"], font=(r.FONT, small), tags=tags)


# ---------------------------------------------------------------------------
# StudioButton (für die Settings)
# ---------------------------------------------------------------------------

class StudioButton(tk.Canvas):
    """Plastischer Button als kleiner Canvas: primary (gold), secondary (Kachel), tab."""

    LIFT = 2

    def __init__(self, parent, text, command, kind="secondary", width=120, height=36,
                 font_size=14, bg=None):
        super().__init__(parent, width=width, height=height + 4, highlightthickness=0,
                         bg=bg or r.DIM, cursor="hand2")
        self.text = text
        self.command = command
        self.kind = kind
        self.bw, self.bh = width, height
        self.font_size = font_size
        self.active = False
        self.hover = False
        self.bind("<Enter>", lambda e: self._set_hover(True))
        self.bind("<Leave>", lambda e: self._set_hover(False))
        self.bind("<ButtonRelease-1>", self._release)
        self.bind("<Configure>", self._resize)
        self._draw()

    def _resize(self, event):
        self._set_size(event.width, event.height - 4)

    def _set_size(self, bw, bh):
        bw, bh = int(bw), int(bh)
        if (bw, bh) != (self.bw, self.bh) and bw > 0 and bh > 0:
            self.bw, self.bh = bw, bh
            self._draw()

    def place(self, **kw):
        """Wie Canvas.place — übernimmt width/height sofort in die Zeichnung."""
        self._set_size(kw.get("width", self.bw), kw.get("height", self.bh + 4) - 4)
        super().place(**kw)

    def _colors(self):
        if self.kind == "primary":
            acc = r.ACCENT
            return (blend(acc, "#ffffff", 0.25), blend(acc, "#000000", 0.15),
                    blend(acc, "#000000", 0.45), r.DIM)
        if self.kind == "tab":
            if self.active:
                return (blend(r.TILE_TOP, "#ffffff", 0.08), r.TILE_TOP, r.TILE_EDGE, r.ACCENT)
            fg = r.ACCENT if self.hover else r.LABEL_GRAY
            return (r.TILE_BOTTOM, blend(r.TILE_BOTTOM, "#000000", 0.2), r.TILE_EDGE, fg)
        return (r.TILE_TOP, r.TILE_BOTTOM, r.TILE_EDGE, r.ACCENT)

    def _draw(self):
        self.delete("all")
        top, bottom, edge, fg = self._colors()
        dy = 0 if self.hover else self.LIFT
        draw_tile(self, 0, dy, self.bw, self.bh - 3, "btn", top=top, bottom=bottom, edge=edge,
                  bands=5)
        self.create_text(self.bw / 2, dy + (self.bh - 3) / 2, text=self.text, fill=fg,
                         font=(r.FONT, self.font_size, "bold"), tags=("btn",))

    def _set_hover(self, on):
        self.hover = on
        self._draw()

    def set_active(self, active):
        self.active = active
        self._draw()

    def set_text(self, text):
        self.text = text
        self._draw()

    def _release(self, event):
        if event is not None and not (0 <= event.x <= self.bw and 0 <= event.y <= self.bh + 4):
            return
        if self.command:
            self.command()
