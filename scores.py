"""
Finale als Szene: Balken wachsen gleichzeitig, Punkte zählen mit, danach
Krone + Aufpulsen + Konfetti für den Gewinner (kein Gold-Rahmen).

Die maximale Balkenhöhe wird aus dem freien Platz berechnet (Basislinie minus
Titel minus Platz für Krone und Punktzahl) — nichts ragt in die Überschrift.
"""

import random
import tkinter.font
from dataclasses import dataclass

import anim
import resources as r
import studio_draw as sd
from game import _truncate
from scene import Scene

GROW_START_MS = 300
GROW_MS = 2500
NAME_FADE_MS = 400
WIN_AT_MS = 3000
CROWN_MS = 600
PULSE_MS = 700
FOOTER_AT_MS = 4200
CONFETTI = 70


@dataclass
class ScoresLayout:
    base_y: float
    max_bar_h: float
    bars: list      # [(x, width, target_h)]
    winners: list   # Indizes der Gewinner (leer, wenn alle 0 Punkte)


def _crown_h(w):
    return 0.032 * w * 1.2 + 0.004 * w


def _pts_h(w):
    return 0.03 * w * 1.2 + 0.008 * w


def scores_layout(w, h, points):
    n = max(1, len(points))
    base_y = 0.78 * h
    title_bottom = 0.14 * h + 0.0035 * w
    max_bar_h = base_y - title_bottom - 0.02 * w - (_crown_h(w) + _pts_h(w))
    gap = 0.06 * w if n <= 6 else 0.02 * w
    bar_w = min(0.14 * w, (0.84 * w - (n - 1) * gap) / n)
    total = n * bar_w + (n - 1) * gap
    x0 = (w - total) / 2
    top = max(points) if points else 0
    bars = [(x0 + i * (bar_w + gap), bar_w, max_bar_h * p / max(1, top))
            for i, p in enumerate(points)]
    winners = [i for i, p in enumerate(points) if p == top and top > 0]
    return ScoresLayout(base_y, max_bar_h, bars, winners)


class ScoresScene(Scene):
    def __init__(self, app, on_done):
        super().__init__(app)
        self.on_done = on_done
        self._done = False

    def enter(self):
        c, W, H = self.app.canvas, self.app.w, self.app.h
        sd.radial_background(c, W, H, self.tag)
        sd.shadow_text(c, W / 2, 0.04 * H, "ERGEBNISSE", (r.FONT, int(0.046 * W), "bold"),
                       r.ACCENT, self.tag, offset=3, anchor="n")
        c.create_line(0.38 * W, 0.14 * H, 0.62 * W, 0.14 * H, fill=r.ACCENT,
                      width=max(2, int(0.0035 * W)), tags=(self.tag,))
        self.L = scores_layout(W, H, list(r.team_points))
        c.create_line(0.08 * W, self.L.base_y, 0.92 * W, self.L.base_y, fill=r.CAT_BG,
                      width=3, tags=(self.tag,))
        n = len(r.teams)
        compact = n > 6
        name_size = int((0.013 if compact else 0.017) * W)
        name_font = tkinter.font.Font(family=r.FONT, size=name_size, weight="bold")
        self.bars = []
        for i, team in enumerate(r.teams):
            x, bw, target = self.L.bars[i]
            name = _truncate(team["name"], name_font, bw + (0.02 * W if compact else 0.05 * W))
            nid = c.create_text(x + bw / 2, self.L.base_y + 0.012 * W, text=name, anchor="n",
                                font=(r.FONT, name_size, "bold"), fill=r.BG_MID,
                                tags=(self.tag,))
            self.bars.append({"i": i, "h": 0.0, "pts": 0, "scale": 1.0, "crown": None,
                              "name": nid, "color": team["color"]})
            self._draw_bar(self.bars[-1])
            self.tween(NAME_FADE_MS,
                       lambda p, nid=nid, col=team["color"]: c.itemconfig(
                           nid, fill=anim.blend(r.BG_MID, col, p)),
                       anim.linear, delay_ms=GROW_START_MS)

        def grow(p):
            for b in self.bars:
                b["h"] = self.L.bars[b["i"]][2] * p
                b["pts"] = round(r.team_points[b["i"]] * p)
                self._draw_bar(b)

        self.tween(GROW_MS, grow, anim.ease_out_cubic, delay_ms=GROW_START_MS)
        self.later(WIN_AT_MS, self._celebrate)
        self.later(FOOTER_AT_MS, self._footer)

    def _draw_bar(self, b):
        c, W = self.app.canvas, self.app.w
        btag = f"{self.tag}-bar{b['i']}"
        c.delete(btag)
        tags = (self.tag, btag)
        x, bw, _ = self.L.bars[b["i"]]
        w2 = bw * b["scale"]
        x2 = x + (bw - w2) / 2
        top = self.L.base_y - b["h"]
        if b["h"] > 1:
            sd.draw_tile(c, x2, top, w2, b["h"], btag)
            c.create_rectangle(x2, top, x2 + w2, top + min(b["h"], 0.008 * W),
                               fill=b["color"], outline="", tags=tags)
            for item in c.find_withtag(btag):
                c.addtag_withtag(self.tag, item)
        sd.shadow_text(c, x + bw / 2, top - 0.008 * W, str(b["pts"]),
                       (r.FONT, int(0.03 * W), "bold"), r.ACCENT, btag, anchor="s")
        if b["crown"] is not None:
            p = b["crown"]
            size = max(6, int(0.032 * W * (0.4 + 0.6 * min(1.0, p))))
            y = top - _pts_h(W) - (1 - p) * 0.03 * W
            c.create_text(x + bw / 2, y, text="♛", anchor="s", font=(r.FONT, size),
                          fill=r.ACCENT, tags=tags)
        for item in c.find_withtag(btag):
            c.addtag_withtag(self.tag, item)

    def _celebrate(self):
        winners = [self.bars[i] for i in self.L.winners]
        if not winners:
            return

        def crown(p):
            for b in winners:
                b["crown"] = p
                self._draw_bar(b)

        def pulse(p):
            for b in winners:
                b["scale"] = 1 + 0.06 * (1 - abs(2 * p - 1))
                self._draw_bar(b)

        self.tween(CROWN_MS, crown, anim.ease_out_back)
        self.tween(PULSE_MS, pulse, anim.ease_in_out_cubic)
        self._confetti()

    def _confetti(self):
        c, W, H = self.app.canvas, self.app.w, self.app.h
        colors = [r.ACCENT, "#ffffff"] + [t["color"] for t in r.teams]
        rng = random.Random()
        for k in range(CONFETTI):
            x0 = rng.random() * W
            cw, ch = 0.006 * W, 0.011 * W
            if rng.random() < 0.5:
                cw, ch = ch, cw
            rid = c.create_rectangle(x0, -ch, x0 + cw, 0, fill=colors[k % len(colors)],
                                     outline="", tags=(self.tag,))
            drift = (rng.random() - 0.5) * 0.12 * W

            def fall(p, rid=rid, x0=x0, cw=cw, ch=ch, drift=drift):
                x = x0 + drift * p
                y = -ch + (H + 2 * ch) * p
                c.coords(rid, x, y, x + cw, y + ch)

            self.tween(1800 + rng.random() * 1600, fall,
                       lambda t: 0.3 * t + 0.7 * t * t,
                       on_done=lambda rid=rid: c.delete(rid),
                       delay_ms=rng.random() * 600)

    def _footer(self):
        c, W, H = self.app.canvas, self.app.w, self.app.h
        fid = c.create_text(W / 2, H - 0.03 * H, text="ENTER ZUM BEENDEN",
                            font=(r.FONT, int(0.012 * W)), fill=r.BG_MID, anchor="s",
                            tags=(self.tag,))
        self.tween(600, lambda p: c.itemconfig(fid, fill=anim.blend(r.BG_MID, r.HINT_GRAY, p)),
                   anim.linear)

    def on_key(self, event):
        if event.keysym in ("Return", "KP_Enter", "Escape") and not self._done:
            self._done = True
            self.on_done()
