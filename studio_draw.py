"""
Canvas-Zeichenhelfer im „TV-Studio“-Look.

Der tkinter-Canvas kennt weder Verläufe noch Alpha. Deshalb:
    - radialer Hintergrund = gestapelte, konzentrische Ovale
    - plastische Kachel   = Verlaufsstreifen + Lichtlinie oben + dunkle Kante unten + Schatten
    - Text mit Schatten   = zwei Text-Items übereinander

Alle Farben kommen aus den Studio-Slots in `resources.py`.
"""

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
