"""
Startscreen als Szene: Studio-Hintergrund, „JEOPARDY!“ fällt Buchstabe für
Buchstabe ein, Gold-Linie wächst, darunter das geladene Fragenset und ein
pulsierender Hinweis „ENTER = START · S = EINSTELLUNGEN“.

Enter/KP_Enter → on_start, S → on_settings, Escape → on_quit.
"""

import math
import tkinter.font

import anim
import resources as r
import studio_draw as sd
from scene import Scene

TITLE = "JEOPARDY!"
LETTER_MS = 110
LETTER_DROP_MS = 520


class StartScene(Scene):
    def __init__(self, app, on_start, on_settings, on_quit):
        super().__init__(app)
        self.on_start = on_start
        self.on_settings = on_settings
        self.on_quit = on_quit
        self._chosen = False

    def enter(self):
        c, W, H = self.app.canvas, self.app.w, self.app.h
        sd.radial_background(c, W, H, self.tag)
        size = int(0.085 * W)
        font = (r.FONT, -size, "bold")
        f = tkinter.font.Font(root=self.app.root, family=r.FONT, size=-size, weight="bold")
        widths = [f.measure(ch) for ch in TITLE]
        x = (W - sum(widths)) / 2
        y_end = 0.38 * H
        for i, (ch, w) in enumerate(zip(TITLE, widths)):
            sid, tid = sd.shadow_text(c, x, y_end - 0.3 * H, ch, font, r.BG_MID, self.tag,
                                      offset=max(2, size // 22), shadow=r.BG_MID, anchor="w")

            def drop(p, sid=sid, tid=tid, x=x, off=max(2, size // 22)):
                y = y_end - 0.3 * H * (1 - p)
                c.coords(sid, x + off, y + off)
                c.coords(tid, x, y)
                fade = min(1.0, p * 2)
                c.itemconfig(tid, fill=anim.blend(r.BG_MID, r.ACCENT, fade))
                c.itemconfig(sid, fill=anim.blend(r.BG_MID, "#000000", fade))

            self.tween(LETTER_DROP_MS, drop, anim.ease_out_back, delay_ms=200 + i * LETTER_MS)
            x += w
        line_at = 200 + len(TITLE) * LETTER_MS + 300
        lid = c.create_line(W / 2, 0.47 * H, W / 2, 0.47 * H, fill=r.ACCENT,
                            width=max(2, int(0.004 * W)), tags=(self.tag,))
        self.tween(700, lambda p: c.coords(lid, W / 2 - 0.25 * W * p, 0.47 * H,
                                           W / 2 + 0.25 * W * p, 0.47 * H),
                   anim.ease_out_cubic, delay_ms=line_at)
        set_id = c.create_text(W / 2, 0.53 * H, text=f"FRAGENSET: {r.current_set_name}",
                               font=(r.FONT, -int(0.016 * W)), fill=r.BG_MID, tags=(self.tag,))
        self.tween(500, lambda p: c.itemconfig(set_id, fill=anim.blend(r.BG_MID, r.LABEL_GRAY, p)),
                   anim.linear, delay_ms=line_at + 400)
        self.hint = c.create_text(W / 2, 0.72 * H, text="ENTER = START    ·    S = EINSTELLUNGEN",
                                  font=(r.FONT, -int(0.02 * W), "bold"), fill=r.BG_MID,
                                  tags=(self.tag,))
        self.later(line_at + 800, self._pulse)

    def _pulse(self):
        c = self.app.canvas
        dim = anim.blend(r.ACCENT, r.BG_MID, 0.65)
        self.tween(3600 * 1000,
                   lambda p: c.itemconfig(self.hint, fill=anim.blend(
                       r.ACCENT, dim, 0.5 - 0.5 * math.cos(2 * math.pi * p * 3600 / 1.8))),
                   anim.linear)

    def on_key(self, event):
        if self._chosen:
            return
        if event.keysym in ("Return", "KP_Enter"):
            self._chosen = True
            self.on_start()
        elif event.keysym == "Escape":
            self._chosen = True
            self.on_quit()
        elif event.char in ("s", "S"):
            self._chosen = True
            self.on_settings()
