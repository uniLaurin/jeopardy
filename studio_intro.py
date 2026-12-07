"""
Studio-Intro: „LAURIN PRESENTS“ (clean) → N-Monogramm im Pixel-Look mit
Glitch, das heranzoomt, sich dreht und zu einem Punkt kollabiert.

Das Monogramm wird auf einem groben Raster (PIXEL_W × PIXEL_H) berechnet und
als waagerechte „Runs“ gezeichnet — ein Rechteck pro Run, nie eins pro Pixel,
sonst wäre der Canvas zu langsam. Glow = dieselben Runs, verbreitert und
gedimmt, dahinter.

Ablauf (Sekunden): 0,4–3,1 Name · 3,3–7,3 Monogramm · danach on_done().
Jede Taste überspringt. Stumm.
"""

import math
import random
import tkinter.font

import anim
import resources as r
from scene import Scene

NAME = "LAURIN"
SUB = "PRESENTS"
PIXEL_W, PIXEL_H = 320, 180
GLITCH = 1.0
TURNS = 1.5
TOTAL_S = 7.3
GLOW_COLOR = "#3a4250"

# Buchstabe N als drei Vierecke in Einheitskoordinaten (Höhe 1, zentriert)
N_POLY = [
    [(-0.40, -0.5), (-0.18, -0.5), (-0.18, 0.5), (-0.40, 0.5)],
    [(0.18, -0.5), (0.40, -0.5), (0.40, 0.5), (0.18, 0.5)],
    [(-0.40, -0.5), (-0.16, -0.5), (0.40, 0.5), (0.16, 0.5)],
]

_CX, _CY = PIXEL_W / 2, PIXEL_H / 2


# ---------------------------------------------------------------------------
# Reine Pixel-Helfer
# ---------------------------------------------------------------------------

def _span_to_cells(xa, xb):
    """Zellen, deren Mittelpunkt in [xa, xb] liegt → (x0, x1) oder None."""
    x0 = math.ceil(xa - 0.5)
    x1 = math.floor(xb - 0.5)
    x0, x1 = max(0, x0), min(PIXEL_W - 1, x1)
    return (x0, x1) if x0 <= x1 else None


def _merge(spans):
    spans = sorted(spans)
    out = []
    for a, b in spans:
        if out and a <= out[-1][1] + 1:
            out[-1] = (out[-1][0], max(out[-1][1], b))
        else:
            out.append((a, b))
    return out


def monogram_runs(radius, angle):
    """Ring + N als Runs [(y, x0, x1)] auf dem Pixel-Raster."""
    th = max(1.0, 0.16 * radius)
    r_out, r_in = radius + th / 2, radius - th / 2
    s = 1.35 * radius
    ca, sa = math.cos(angle), math.sin(angle)
    polys = [[(_CX + (u * ca - v * sa) * s, _CY + (u * sa + v * ca) * s) for u, v in poly]
             for poly in N_POLY]
    runs = []
    y_min = max(0, int(_CY - r_out) - 1)
    y_max = min(PIXEL_H - 1, int(_CY + r_out) + 1)
    for y in range(y_min, y_max + 1):
        yc = y + 0.5
        dy = yc - _CY
        spans = []
        if abs(dy) <= r_out:
            xo = math.sqrt(r_out * r_out - dy * dy)
            if r_in > 0 and abs(dy) < r_in:
                xi = math.sqrt(r_in * r_in - dy * dy)
                parts = [(_CX - xo, _CX - xi), (_CX + xi, _CX + xo)]
            else:
                parts = [(_CX - xo, _CX + xo)]
            for a, b in parts:
                sp = _span_to_cells(a, b)
                if sp:
                    spans.append(sp)
        for poly in polys:
            xs = []
            for k in range(len(poly)):
                (x1, y1), (x2, y2) = poly[k], poly[(k + 1) % len(poly)]
                if (y1 <= yc < y2) or (y2 <= yc < y1):
                    xs.append(x1 + (yc - y1) * (x2 - x1) / (y2 - y1))
            xs.sort()
            for j in range(0, len(xs) - 1, 2):
                sp = _span_to_cells(xs[j], xs[j + 1])
                if sp:
                    spans.append(sp)
        for a, b in _merge(spans):
            runs.append((y, a, b))
    return runs


def monogram_cells(radius, angle):
    return {(x, y) for y, a, b in monogram_runs(radius, angle) for x in range(a, b + 1)}


def cells_to_runs(cells):
    runs = []
    for x, y in sorted(cells, key=lambda c: (c[1], c[0])):
        if runs and runs[-1][0] == y and runs[-1][2] == x - 1:
            runs[-1] = (y, runs[-1][1], x)
        else:
            runs.append((y, x, x))
    return runs


def glitch_runs(runs, amount, rng):
    """Verschiebt Zeilenbänder (1–5 Zeilen) zufällig waagerecht."""
    if amount <= 0:
        return list(runs)
    shift = {}
    y = 0
    while y < PIXEL_H:
        h = rng.randint(1, 5)
        dx = round((rng.random() - 0.5) * amount * 60) if rng.random() < min(1.0, amount) else 0
        for yy in range(y, y + h):
            shift[yy] = dx
        y += h
    return [(yy, a + shift.get(yy, 0), b + shift.get(yy, 0)) for yy, a, b in runs]


# ---------------------------------------------------------------------------
# Szene
# ---------------------------------------------------------------------------

def _thin_font_family(root):
    families = set(tkinter.font.families(root))
    for fam in ("Helvetica Neue Light", "HelveticaNeue-Light", "Helvetica Light",
                "Segoe UI Light"):
        if fam in families:
            return fam
    return r.FONT


def _prog(t, a, b):
    return max(0.0, min(1.0, (t - a) / (b - a)))


class StudioIntroScene(Scene):
    def __init__(self, app, on_done):
        super().__init__(app)
        self.on_done = on_done
        self._finished = False
        self.rng = random.Random()

    def enter(self):
        c, W, H = self.app.canvas, self.app.w, self.app.h
        c.create_rectangle(0, 0, W, H, fill="#000000", outline="", tags=(self.tag,))
        fam = _thin_font_family(self.app.root)
        self.name_items = self._make_word(NAME, fam, int(0.052 * W), 0.016 * W)
        self.sub_items = self._make_word(SUB, fam, int(0.015 * W), 0.010 * W)
        self.cell = W / PIXEL_W
        self.tween(TOTAL_S * 1000, lambda p: self._render(p * TOTAL_S), anim.linear,
                   on_done=self._finish)

    def _make_word(self, text, family, size, spacing):
        font = tkinter.font.Font(root=self.app.root, family=family, size=size)
        widths = [font.measure(ch) for ch in text]
        items = [self.app.canvas.create_text(0, 0, text=ch, font=(family, size),
                                             fill="#000000", anchor="w", tags=(self.tag,))
                 for ch in text]
        return {"items": items, "widths": widths, "spacing": spacing}

    def _place_word(self, word, y, spacing, color):
        c, W = self.app.canvas, self.app.w
        total = sum(word["widths"]) + spacing * (len(word["widths"]) - 1)
        x = (W - total) / 2
        for item, w in zip(word["items"], word["widths"]):
            c.coords(item, x, y)
            c.itemconfig(item, fill=color)
            x += w + spacing

    def _render(self, t):
        c, W, H = self.app.canvas, self.app.w, self.app.h
        # --- Name (clean) ---
        in_p = anim.ease_out_cubic(_prog(t, 0.4, 1.4))
        sub_p = anim.ease_out_cubic(_prog(t, 1.0, 1.9))
        out_p = _prog(t, 2.5, 3.1)
        name_sp = self.name_items["spacing"] * (1 + 0.25 * (1 - in_p))
        self._place_word(self.name_items, H / 2 - 0.012 * W + (1 - in_p) * 0.006 * W, name_sp,
                         anim.blend("#000000", "#ffffff", in_p * (1 - out_p)))
        self._place_word(self.sub_items, H / 2 + 0.03 * W, self.sub_items["spacing"],
                         anim.blend("#000000", "#bfc4cc", sub_p * (1 - out_p)))
        # --- Monogramm ---
        mtag = f"{self.tag}-mono"
        c.delete(mtag)
        runs = None
        if 3.3 <= t < 3.7:
            if self.rng.random() < 0.6:
                runs = glitch_runs(monogram_runs(22, 0), 0.9 * GLITCH, self.rng)
        elif 3.7 <= t < 5.6:
            runs = monogram_runs(22 + 8 * anim.ease_out_cubic(_prog(t, 3.7, 5.6)), 0)
            if self.rng.random() < 0.04:
                runs = glitch_runs(runs, 0.5 * GLITCH, self.rng)
        elif 5.6 <= t < 6.6:
            p = anim.ease_in_cubic(_prog(t, 5.6, 6.6))
            runs = glitch_runs(monogram_runs(30 + 56 * p, 0), p * 0.6 * GLITCH, self.rng)
        elif t >= 6.6:
            p = _prog(t, 6.6, 7.3)
            if p > 0.93:
                runs = [(89, 159, 160), (90, 159, 160)]
            else:
                radius = max(0.6, 86 * (1 - anim.ease_out_cubic(p)))
                runs = monogram_runs(radius, anim.ease_in_cubic(p) * TURNS * 2 * math.pi)
        if runs:
            self._draw_runs(runs, mtag)

    def _draw_runs(self, runs, mtag):
        c, k = self.app.canvas, self.cell
        tags = (self.tag, mtag)
        for y, a, b in runs:   # Glow dahinter
            c.create_rectangle((a - 1) * k, (y - 1) * k, (b + 2) * k, (y + 2) * k,
                               fill=GLOW_COLOR, outline="", tags=tags)
        for y, a, b in runs:
            c.create_rectangle(a * k, y * k, (b + 1) * k, (y + 1) * k,
                               fill="#ffffff", outline="", tags=tags)

    def _finish(self):
        if self._finished:
            return
        self._finished = True
        self.on_done()

    def on_key(self, event):
        self._finish()
