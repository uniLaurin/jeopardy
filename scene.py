"""
Ein Fenster für die ganze App: `App` + `Scene`.

`App` besitzt das einzige `tk.Tk`, einen Vollbild-Canvas und den `Animator`.
Jeder Screen ist eine `Scene` mit `enter()` / `exit()` / `on_key()`.

Szenenwechsel mit `transition=True`: Zwei dunkle Balken schließen sich von
oben/unten zur Mitte, die Szene wird getauscht, die Balken öffnen sich wieder
(je 150 ms). Echte Überblendung geht auf dem Canvas nicht (kein Alpha).
"""

import time
import tkinter as tk

import anim
import audio_player as audio
import resources as r

SHUTTER_MS = 150


class Scene:
    """Basisklasse für alle Screens."""

    def __init__(self, app):
        self.app = app
        self.tag = f"scene{id(self)}"
        self.widgets = []
        self._tweens = []

    def enter(self):
        pass

    def exit(self):
        for t in self._tweens:
            t.cancel()
        self._tweens = []
        try:
            self.app.canvas.delete(self.tag)
        except tk.TclError:
            pass
        for w in self.widgets:
            try:
                w.destroy()
            except tk.TclError:
                pass
        self.widgets = []

    def on_key(self, event):
        pass

    def track(self, tween):
        """Merkt sich einen Tween, damit exit() ihn abbrechen kann."""
        self._tweens.append(tween)
        return tween

    # Bequeme Kurzformen
    def tween(self, duration_ms, on_update, easing=anim.ease_out_cubic,
              on_done=None, delay_ms=0):
        return self.track(self.app.anim.tween(duration_ms, on_update, easing,
                                              on_done, delay_ms))

    def later(self, delay_ms, fn):
        return self.track(self.app.anim.call_later(delay_ms, fn))


def settle_size(root, screen, timeout=5.0, stable_s=0.2, clock=time.perf_counter,
                sleep=time.sleep):
    """Wartet, bis das Vollbild-Fenster seine echte Größe hat, und gibt sie zurück.

    macOS meldet bei MacBooks mit Notch per winfo_screenheight() die volle
    Bildschirmhöhe, das Vollbild-Fenster ist aber um den Notch-Streifen
    niedriger — würden wir für die Bildschirmhöhe zeichnen, wäre der untere
    Rand abgeschnitten. Außerdem schaltet macOS den Vollbildmodus teils
    verzögert. Fertig, sobald das Fenster mind. halb so groß wie der
    Bildschirm ist und stable_s lang gleich bleibt; sonst nach timeout die
    Bildschirmgröße.
    """
    sw, sh = screen
    start = clock()
    last, since = None, None
    while clock() - start < timeout:
        root.update()
        size = (root.winfo_width(), root.winfo_height())
        if size[0] >= sw / 2 and size[1] >= sh / 2:
            if size != last:
                last, since = size, clock()
            elif clock() - since >= stable_s:
                return size
        else:
            last = None
        sleep(0.02)
    return last or screen


class App:
    """Das eine Fenster der Anwendung."""

    def __init__(self, root=None, fullscreen=True, size=None):
        self.root = root or tk.Tk()
        self.root.title("Jeopardy!")
        r.detect_font()
        if size:
            self.w, self.h = size
            self.root.geometry(f"{self.w}x{self.h}")
        if fullscreen:
            self.root.configure(bg="#000000")
            self.root.attributes("-fullscreen", True)
        if not size:
            screen = (self.root.winfo_screenwidth(), self.root.winfo_screenheight())
            self.w, self.h = settle_size(self.root, screen) if fullscreen else screen
        self.root.configure(bg="#000000")
        self.canvas = tk.Canvas(self.root, width=self.w, height=self.h,
                                bg="#000000", highlightthickness=0)
        self.canvas.place(x=0, y=0, width=self.w, height=self.h)
        self.anim = anim.Animator(self.root)
        self.anim.start()
        self.scene = None
        self._transitioning = False
        self._pending = None
        self._closed = False
        self.root.bind("<KeyPress>", self._on_key)
        self.root.protocol("WM_DELETE_WINDOW", self.quit)

    # --- Tasten ------------------------------------------------------------

    def _on_key(self, event):
        if self._transitioning or self.scene is None:
            return
        self.scene.on_key(event)

    # --- Szenenwechsel -------------------------------------------------------

    def show(self, scene, transition=True):
        if self._closed:
            return
        if self._transitioning:
            self._pending = (scene, transition)
            return
        old = self.scene
        if not transition or old is None:
            self._swap(old, scene)
            return
        self._transitioning = True
        for w in old.widgets:
            try:
                w.place_forget()
            except tk.TclError:
                pass
        half = self.h / 2
        color = r.BG_EDGE
        top = self.canvas.create_rectangle(0, 0, self.w, 0, fill=color,
                                           outline="", tags=("shutter",))
        bottom = self.canvas.create_rectangle(0, self.h, self.w, self.h, fill=color,
                                              outline="", tags=("shutter",))

        def set_shutter(p):
            self.canvas.coords(top, 0, 0, self.w, half * p)
            self.canvas.coords(bottom, 0, self.h - half * p, self.w, self.h)
            self.canvas.tag_raise("shutter")

        def closed():
            self._swap(old, scene)
            self.anim.tween(SHUTTER_MS, lambda p: set_shutter(1 - p),
                            anim.ease_out_cubic, on_done=opened)

        def opened():
            self.canvas.delete("shutter")
            self._transitioning = False
            if self._pending:
                nxt, tr = self._pending
                self._pending = None
                self.show(nxt, tr)

        self.anim.tween(SHUTTER_MS, set_shutter, anim.ease_in_cubic, on_done=closed)

    def _swap(self, old, new):
        if old is not None:
            old.exit()
        self.scene = new
        new.enter()
        self.canvas.tag_raise("shutter")

    # --- Lebenszyklus --------------------------------------------------------

    def run(self, scene):
        self.show(scene, transition=False)
        self.root.mainloop()
        audio.stop_music()

    def quit(self):
        if self._closed:
            return
        self._closed = True
        self.anim.stop()
        self.anim.cancel_all()
        audio.stop_music()
        try:
            self.root.destroy()
        except tk.TclError:
            pass
