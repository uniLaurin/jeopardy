"""
Zeitbasierte Animations-Engine für alle Szenen.

Jede Animation ist ein `Tween` mit fester Dauer und Easing. Der Fortschritt
wird aus der Uhr berechnet (nicht aus der Anzahl der Frames) — fallen Frames
aus, bleibt das Tempo trotzdem gleich. Ein `Animator` taktet alle Tweens über
einen gemeinsamen `root.after()`-Loop.

Außerdem: Easing-Funktionen, `lerp()` und `blend()` (Farb-Interpolation —
der tkinter-Canvas kennt kein Alpha, Fades sind deshalb Farbübergänge).
"""

import os
import time
import tkinter as tk


# ---------------------------------------------------------------------------
# Easing (alle: f(0) = 0, f(1) = 1)
# ---------------------------------------------------------------------------

def linear(t):
    return t


def ease_out_cubic(t):
    return 1 - (1 - t) ** 3


def ease_in_cubic(t):
    return t ** 3


def ease_in_out_cubic(t):
    if t < 0.5:
        return 4 * t ** 3
    return 1 - (-2 * t + 2) ** 3 / 2


def ease_out_back(t, s=1.70158):
    t -= 1
    return 1 + (s + 1) * t ** 3 + s * t ** 2


# ---------------------------------------------------------------------------
# Interpolation
# ---------------------------------------------------------------------------

def lerp(a, b, t):
    return a + (b - a) * t


_NAME_CACHE = {}


def _hex_to_rgb(color):
    """'#rrggbb', '#rgb' oder ein Tk-Farbname (z. B. 'green') → (r, g, b)."""
    if color.startswith("#"):
        h = color[1:]
        if len(h) == 3:
            h = "".join(ch * 2 for ch in h)
        return int(h[0:2], 16), int(h[2:4], 16), int(h[4:6], 16)
    if color not in _NAME_CACHE:
        root = tk._default_root
        if root is None:
            raise ValueError(f"Farbname {color!r} braucht ein Tk-Fenster")
        _NAME_CACHE[color] = tuple(v // 257 for v in root.winfo_rgb(color))
    return _NAME_CACHE[color]


def blend(c1, c2, t):
    """Mischt zwei Hex-Farben. t=0 → c1, t=1 → c2 (t wird geklemmt)."""
    t = max(0.0, min(1.0, t))
    r1, g1, b1 = _hex_to_rgb(c1)
    r2, g2, b2 = _hex_to_rgb(c2)
    return "#{:02x}{:02x}{:02x}".format(
        round(r1 + (r2 - r1) * t),
        round(g1 + (g2 - g1) * t),
        round(b1 + (b2 - b1) * t),
    )


# ---------------------------------------------------------------------------
# Tween + Animator
# ---------------------------------------------------------------------------

class Tween:
    """Eine laufende Animation. Wird vom Animator getickt."""

    def __init__(self, start, duration_s, on_update, easing, on_done):
        self.start = start
        self.duration = duration_s
        self.on_update = on_update
        self.easing = easing
        self.on_done = on_done
        self.done = False

    def cancel(self):
        self.done = True

    def _step(self, now):
        """Rechnet den Fortschritt aus. Gibt True zurück, wenn fertig."""
        if self.done:
            return True
        elapsed = now - self.start
        if elapsed < 0:
            return False
        raw = 1.0 if self.duration <= 0 else min(1.0, elapsed / self.duration)
        if self.on_update is not None:
            self.on_update(self.easing(raw))
        if raw >= 1.0:
            self.done = True
            if self.on_done is not None:
                self.on_done()
            return True
        return False


class Animator:
    """Taktet alle Tweens zeitbasiert.

    root:     tk-Widget für den after()-Loop (None = nur manuelles tick(), z. B. in Tests)
    clock:    Zeitquelle in Sekunden (injizierbar für Tests)
    frame_ms: Ziel-Frameabstand (16 ms ≈ 60 fps)
    """

    def __init__(self, root=None, clock=time.perf_counter, frame_ms=16):
        self.root = root
        self._clock = clock
        self.frame_ms = frame_ms
        self._offset = 0.0
        self._tweens = []
        self._after_id = None
        self._running = False
        # Optionaler FPS-Debug-Output (für Performance-Tests auf anderen Rechnern)
        self._fps_debug = os.environ.get("JEOPARDY_FPS") == "1"
        self._fps_last = None
        self._fps_frames = 0
        self._fps_window_start = None

    def now(self):
        return self._clock() + self._offset

    def tween(self, duration_ms, on_update, easing=ease_out_cubic,
              on_done=None, delay_ms=0):
        t = Tween(self.now() + delay_ms / 1000.0, duration_ms / 1000.0,
                  on_update, easing, on_done)
        self._tweens.append(t)
        return t

    def call_later(self, delay_ms, fn):
        return self.tween(0, None, linear, on_done=fn, delay_ms=delay_ms)

    def tick(self):
        now = self.now()
        for t in list(self._tweens):
            try:
                t._step(now)
            except tk.TclError:
                # Widget/Canvas wurde zerstört während die Animation lief
                t.done = True
            except Exception:
                # fehlerhafte Animation beenden, Fehler melden, Rest weiterlaufen lassen
                t.done = True
                self._report_error()
        self._tweens = [t for t in self._tweens if not t.done]

    def _report_error(self):
        import sys
        if self.root is not None:
            self.root.report_callback_exception(*sys.exc_info())
        else:
            raise

    def advance(self, seconds, steps=50):
        """Nur für Tests: verschiebt die Zeit schrittweise und tickt jedes Mal."""
        for _ in range(steps):
            self._offset += seconds / steps
            self.tick()

    def cancel_all(self):
        for t in self._tweens:
            t.done = True
        self._tweens = []

    # --- Loop -------------------------------------------------------------

    def start(self):
        if self._running or self.root is None:
            return
        self._running = True
        self._schedule()

    def stop(self):
        self._running = False
        if self._after_id is not None and self.root is not None:
            try:
                self.root.after_cancel(self._after_id)
            except tk.TclError:
                pass
        self._after_id = None

    def _schedule(self):
        try:
            self._after_id = self.root.after(self.frame_ms, self._loop)
        except tk.TclError:
            self._running = False

    def _loop(self):
        if not self._running:
            return
        try:
            self.tick()
        finally:
            # auch bei einem Fehler in einem Callback weitertakten — sonst
            # friert die ganze Show ein
            if self._fps_debug:
                self._report_fps()
            self._schedule()

    def _report_fps(self):
        now = time.perf_counter()
        if self._fps_window_start is None:
            self._fps_window_start = now
        self._fps_frames += 1
        if now - self._fps_window_start >= 1.0:
            ms = 1000.0 * (now - self._fps_window_start) / self._fps_frames
            print(f"[fps] {self._fps_frames} frames, Ø {ms:.1f} ms/frame")
            self._fps_window_start = now
            self._fps_frames = 0
