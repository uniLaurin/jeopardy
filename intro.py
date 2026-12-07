"""
Jeopardy-Intro „Show-Ansage“ als Szene.

Timeline (ms ab Szenenstart, u = Bildschirmbreite / 100):
       0  Gold-Lichtstreif reißt aus der Mitte auf (Intro-Audio startet)
     900  Streif wird dick und verblasst, Studiolicht blendet aus Schwarz ein
    1200  „JEOPARDY“ zoomt ein (Skalierung 1,35 → 1, Laufweite 3u → 0)
    2900  Tagline ein · 4400 Tagline aus, Titel wandert nach oben und schrumpft
    5300  jedes Team groß in Teamfarbe, dann in die Teamreihe (team_slot_ms pro Team)
    tEnd  Stats zählen hoch · tEnd+1600 „DRÜCKE ENTER ZUM START“ pulsiert

Alles wird pro Frame aus der Zeit t berechnet (ein durchlaufender Tween).
Enter/KP_Enter/Escape beenden jederzeit; Escape setzt `skipped`.
"""

import math
import tkinter.font

import anim
import audio_player as audio
import resources as r
import studio_draw as sd
from game import _truncate
from scene import Scene

INTRO_AUDIO_FILE = "Jeopardy intro with host introduction.mp3"
skipped = False

TEAMS_START_MS = 5300
LONG_RUN_S = 3600   # Hold-Phase: der Prompt pulsiert, bis eine Taste kommt


def team_slot_ms(n_teams):
    return int(max(600, min(1300, 5200 / max(1, n_teams))))


def _prog(t, a, b):
    return max(0.0, min(1.0, (t - a) / (b - a)))


class JeopardyIntroScene(Scene):
    def __init__(self, app, on_done):
        super().__init__(app)
        self.on_done = on_done
        self._finished = False
        self._fonts = {}

    # ------------------------------------------------------------------

    def enter(self):
        global skipped
        skipped = False
        c, W, H = self.app.canvas, self.app.w, self.app.h
        self.u = W / 100
        self.bg = sd.radial_background(c, W, H, self.tag)
        sd.recolor_background(c, self.bg, 0.0)
        self._bg_done = False
        n = max(1, len(r.teams))
        self.per = team_slot_ms(n)
        self.t_end = TEAMS_START_MS + n * self.per
        self._layout_team_row()
        audio.play_music(INTRO_AUDIO_FILE, loop=False)
        self.tween(LONG_RUN_S * 1000, lambda p: self._render(p * LONG_RUN_S * 1000),
                   anim.linear)

    def _font(self, px, bold=True):
        px = max(1, int(round(px)))
        key = (px, bold)
        if key not in self._fonts:
            self._fonts[key] = tkinter.font.Font(root=self.app.root, family=r.FONT, size=-px,
                                                 weight="bold" if bold else "normal")
        return self._fonts[key]

    def _layout_team_row(self):
        W, H, u = self.app.w, self.app.h, self.u
        n = len(r.teams)
        two_rows = n > 6
        per_row = math.ceil(n / 2) if two_rows else n
        size = 1.6 * u if two_rows else 2 * u
        col_w = 0.9 * W / max(1, per_row)
        font = self._font(size, bold=False)
        self.slots = []
        for i, team in enumerate(r.teams):
            row = i // per_row if two_rows else 0
            in_row = min(per_row, n - row * per_row)
            col = i - row * per_row
            x0 = (W - in_row * col_w) / 2 + col * col_w
            y = (0.66 * H if row == 0 else 0.74 * H) if two_rows else 0.70 * H
            dot = 1.2 * u
            name = _truncate(team["name"], font, col_w - dot - 0.8 * u - 10)
            text_w = font.measure(name)
            start = x0 + (col_w - (dot + 0.8 * u + text_w)) / 2
            big = _truncate(team["name"].upper(), self._font(8 * u), 0.9 * W)
            self.slots.append({"x": start, "y": y, "dot": dot, "name": name, "big": big,
                               "size": size, "color": team["color"]})

    # ------------------------------------------------------------------

    def _render(self, t):
        c, W, H, u = self.app.canvas, self.app.w, self.app.h, self.u
        dyn = f"{self.tag}-dyn"
        c.delete(dyn)
        tags = (self.tag, dyn)
        bg_mid = r.BG_MID

        # --- Studiolicht ---
        if not self._bg_done:
            p = _prog(t, 900, 1800)
            sd.recolor_background(c, self.bg, p)
            self._bg_done = p >= 1.0

        # --- Gold-Streif ---
        if t < 1600:
            grow = anim.ease_in_out_cubic(_prog(t, 0, 900))
            fade = _prog(t, 900, 1600)
            half = grow * W / 2
            thick = 0.004 * W * (1 + 29 * fade)
            cy = 0.496 * H
            segs = 24
            for k in range(segs):
                a = -1 + 2 * k / segs
                b = a + 2 / segs
                m = abs((a + b) / 2)
                if m < 0.1:
                    col = "#ffffff"
                elif m < 0.35:
                    col = anim.blend("#ffffff", r.ACCENT, (m - 0.1) / 0.25)
                else:
                    col = anim.blend(r.ACCENT, "#000000", (m - 0.35) / 0.65)
                col = anim.blend(col, anim.blend("#000000", bg_mid, fade), fade)
                c.create_rectangle(W / 2 + a * half, cy - thick / 2, W / 2 + b * half,
                                   cy + thick / 2, fill=col, outline="", tags=tags)

        # --- Titel ---
        if t >= 1200:
            p = anim.ease_out_cubic(_prog(t, 1200, 3000))
            up = anim.ease_in_out_cubic(_prog(t, 4400, 5300))
            scale = anim.lerp(1.35, 1.0, p) * anim.lerp(1.0, 0.45, up)
            spacing = 3 * u * (1 - p) * anim.lerp(1.0, 0.45, up)
            cy = 0.30 * H + 6 * u - 15 * u * up
            self._draw_spaced("JEOPARDY", 12 * u * scale, spacing, cy,
                              anim.blend(bg_mid, r.ACCENT, p), tags, shadow=0.5 * u * scale,
                              shadow_color=anim.blend(bg_mid, "#000000", p))

        # --- Tagline ---
        tp = _prog(t, 2900, 3600) * (1 - _prog(t, 4400, 4800))
        if tp > 0:
            self._draw_spaced("DAS QUIZ-SPIEL FÜR TEAMS", 2 * u, 0.5 * u, 0.58 * H + u,
                              anim.blend(bg_mid, r.ACCENT, tp), tags, bold=False)

        # --- Teams ---
        for i, slot in enumerate(self.slots):
            t0 = TEAMS_START_MS + i * self.per
            if t0 <= t < t0 + 1.15 * self.per:
                p_in = anim.ease_out_cubic(_prog(t, t0, t0 + 0.4 * self.per))
                p_out = anim.ease_in_cubic(_prog(t, t0 + 0.7 * self.per, t0 + 1.15 * self.per))
                x = W / 2 + 40 * u * (1 - p_in)
                y = 0.38 * H + 4 * u + 18 * u * p_out
                size = 8 * u * anim.lerp(1.0, 0.25, p_out)
                col = anim.blend(bg_mid, slot["color"], p_in * (1 - p_out))
                font = (r.FONT, -max(1, int(size)), "bold")
                c.create_text(x + 0.4 * u, y + 0.4 * u, text=slot["big"], font=font,
                              fill=anim.blend(bg_mid, "#000000", p_in * (1 - p_out)), tags=tags)
                c.create_text(x, y, text=slot["big"], font=font, fill=col, tags=tags)
            sp = _prog(t, t0 + 1.05 * self.per, t0 + 1.05 * self.per + 300)
            if sp > 0:
                rowtags = tags + (f"{self.tag}-teamrow",)
                d = slot["dot"]
                c.create_oval(slot["x"], slot["y"] - d / 2, slot["x"] + d, slot["y"] + d / 2,
                              fill=anim.blend(bg_mid, slot["color"], sp), outline="", tags=rowtags)
                c.create_text(slot["x"] + d + 0.8 * u, slot["y"], text=slot["name"], anchor="w",
                              font=(r.FONT, -int(slot["size"])),
                              fill=anim.blend(bg_mid, "#ffffff", sp), tags=rowtags)

        # --- Stats ---
        stats = [(len(r.categories), "KATEGORIEN"),
                 (len(r.categories) * len(r.values), "FRAGEN"),
                 (sum(r.values) * len(r.categories), "MAX. PUNKTE")]
        for i, (value, label) in enumerate(stats):
            s0 = self.t_end + 200 + i * 300
            fp = _prog(t, s0, s0 + 500)
            if fp <= 0:
                continue
            cp = anim.ease_out_cubic(_prog(t, s0, s0 + 1100))
            x = W / 2 + (i - 1) * 18 * u
            y = 0.36 * H + 2 * u + u * (1 - fp)
            num = f"{round(value * cp):,}".replace(",", ".")
            c.create_text(x + 0.25 * u, y + 0.25 * u, text=num, font=(r.FONT, -int(4 * u), "bold"),
                          fill=anim.blend(bg_mid, "#000000", fp), tags=tags)
            c.create_text(x, y, text=num, font=(r.FONT, -int(4 * u), "bold"),
                          fill=anim.blend(bg_mid, r.ACCENT, fp), tags=tags)
            c.create_text(x, y + 3.2 * u, text=label, font=(r.FONT, -int(1.1 * u)),
                          fill=anim.blend(bg_mid, r.LABEL_GRAY, fp), tags=tags)

        # --- Prompt ---
        p0 = self.t_end + 1600
        if t >= p0:
            fade = _prog(t, p0, p0 + 600)
            pulse = 0.5 - 0.5 * math.cos(2 * math.pi * max(0.0, t - p0 - 600) / 1800)
            col = anim.blend(bg_mid, anim.blend(r.ACCENT, anim.blend(r.ACCENT, bg_mid, 0.65), pulse), fade)
            font = (r.FONT, -int(1.8 * u))
            text = "DRÜCKE ENTER ZUM START"
            tw = self._font(1.8 * u, bold=False).measure(text)
            cx, cy = W / 2, 0.84 * H
            c.create_rectangle(cx - tw / 2 - 3 * u, cy - 2 * u, cx + tw / 2 + 3 * u, cy + 2 * u,
                               outline=col, width=max(2, int(0.25 * u)), tags=tags)
            c.create_text(cx, cy, text=text, font=font, fill=col, tags=tags)

    def _draw_spaced(self, text, px, spacing, cy, color, tags, bold=True, shadow=0.0,
                     shadow_color="#000000"):
        c, W = self.app.canvas, self.app.w
        font = self._font(px, bold)
        widths = [font.measure(ch) for ch in text]
        total = sum(widths) + spacing * (len(text) - 1)
        x = (W - total) / 2
        spec = (r.FONT, -max(1, int(round(px))), "bold" if bold else "normal")
        for ch, w in zip(text, widths):
            if shadow:
                c.create_text(x + shadow, cy + shadow, text=ch, font=spec, anchor="w",
                              fill=shadow_color, tags=tags)
            c.create_text(x, cy, text=ch, font=spec, anchor="w", fill=color, tags=tags)
            x += w + spacing

    # ------------------------------------------------------------------

    def _finish(self):
        if self._finished:
            return
        self._finished = True
        audio.stop_music()
        self.on_done()

    def on_key(self, event):
        global skipped
        if event.keysym == "Escape":
            skipped = True
            self._finish()
        elif event.keysym in ("Return", "KP_Enter"):
            self._finish()
