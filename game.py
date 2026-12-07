"""
Jeopardy-Board als Szene (TV-Studio-Look, zeitbasierte Animationen).

Aufbau (alles auf dem App-Canvas):
    - radialer Studio-Hintergrund
    - Kategorie-Köpfe oben, darunter plastische Wert-Kacheln
    - Score-Leiste unten

Ablauf einer Frage:
    Klick → Karte hebt sich und fliegt in die Mitte (42 %) → dreht sich
    (Rückseite: Kategorie + Wert) → wächst auf Vollbild → Fragetext blendet ein
    → Timer-Audio startet. Tasten werden über `card_state.CardState` in
    Aktionen übersetzt (Punkte, Antwort zeigen, schließen). Schließen: Text aus,
    Karte fliegt zurück auf ihren Platz, das Feld wird „beantwortet“-dunkel.

Alle Animationszeiten = Mockup-Werte × FLIP_SLOW.
"""

import tkinter as tk
import tkinter.font

import anim
import audio_player as audio
import card_state as cs
import resources as r
import studio_draw as sd
from scene import Scene

# Timer-Audio: startet, wenn der Fragetext eingeblendet ist
TIMER_AUDIO = "30 Seconds To Answer Jeopardy Timer #challenge #timer #jeopardy.mp3"

FLIP_SLOW = 1.7
RISE_MS = 380
SQUEEZE_MS = 170
UNSQUEEZE_MS = 170
GROW_MS = 420
TEXT_IN_MS = 280
TEXT_OUT_MS = 140
CLOSE_MS = 400
MID_SCALE = 0.42

GAP = 8
BAR_H = 100
SCORE_COUNT_MS = 600
SCORE_FLASH_MS = 700


def format_question(text):
    """Wort '!' trennt DE/EN-Version → Leerzeile. Sonst normale Leerzeichen."""
    parts, cur = [], []
    for word in text.split():
        if word == "!":
            parts.append(" ".join(cur))
            cur = []
        else:
            cur.append(word)
    parts.append(" ".join(cur))
    return "\n\n".join(parts)


def _truncate(text, font, max_w):
    """Kürzt Text mit „…“, bis er in max_w Pixel passt."""
    if font.measure(text) <= max_w:
        return text
    while text and font.measure(text + "…") > max_w:
        text = text[:-1]
    return text + "…"


class _Cell:
    def __init__(self, cat, row, value, x, y, w, h):
        self.cat, self.row, self.value = cat, row, value
        self.x, self.y, self.w, self.h = x, y, w, h
        self.answered = False
        self.hover = False


class BoardScene(Scene):
    def __init__(self, app, on_done):
        super().__init__(app)
        self.on_done = on_done
        self.busy = False
        self.cells = []
        self.card = None
        self._card_tweens = []
        self._score_items = []
        self._shown_points = []
        self._header_texts = []

    # ------------------------------------------------------------------
    # Aufbau
    # ------------------------------------------------------------------

    def enter(self):
        c, W, H = self.app.canvas, self.app.w, self.app.h
        sd.radial_background(c, W, H, self.tag)
        n_cats, n_rows = len(r.categories), len(r.values)
        col_w = W / n_cats
        header_h = min(140, 0.13 * H)
        board_h = H - BAR_H - 40
        row_h = (board_h - header_h - GAP * (n_rows + 2)) / n_rows
        self.header_h = header_h
        for i, name in enumerate(r.categories):
            x = col_w * i + GAP
            w = col_w - 2 * GAP
            c.create_rectangle(x, GAP, x + w, GAP + header_h, fill=r.CAT_BG,
                               outline="", tags=(self.tag,))
            c.create_rectangle(x, GAP + header_h - 3, x + w, GAP + header_h,
                               fill=r.ACCENT, outline="", tags=(self.tag,))
            self._header_texts.append(
                c.create_text(x + w / 2, GAP + header_h / 2, text=name,
                              font=(r.FONT, 28, "bold"), fill="#ffffff",
                              width=w - 16, justify="center", tags=(self.tag,)))
            col = []
            for j, value in enumerate(r.values):
                y = GAP + header_h + GAP * 2 + (row_h + GAP) * j
                cell = _Cell(i, j, value, x, y, w, row_h)
                col.append(cell)
                self._draw_cell(cell)
                ctag = self._cell_tag(cell)
                c.tag_bind(ctag, "<Enter>", lambda e, ce=cell: self._hover(ce, True))
                c.tag_bind(ctag, "<Leave>", lambda e, ce=cell: self._hover(ce, False))
                c.tag_bind(ctag, "<Button-1>", lambda e, ce=cell: self.open_card(ce.cat, ce.row))
            self.cells.append(col)
        self._fit_headers()
        self._build_score_bar()

    def _fit_headers(self):
        """Eine gemeinsame Schriftgröße für alle Köpfe: die größte, bei der jeder passt."""
        c = self.app.canvas
        size = 28
        while size > 12:
            fits = True
            for tid in self._header_texts:
                c.itemconfig(tid, font=(r.FONT, size, "bold"))
                x1, y1, x2, y2 = c.bbox(tid)
                if y2 - y1 > self.header_h - 14:
                    fits = False
                    break
            if fits:
                break
            size -= 2
        for tid in self._header_texts:
            c.itemconfig(tid, font=(r.FONT, size, "bold"))

    def _cell_tag(self, cell):
        return f"{self.tag}-c{cell.cat}-{cell.row}"

    def _draw_cell(self, cell):
        c = self.app.canvas
        ctag = self._cell_tag(cell)
        c.delete(ctag)
        tags = (self.tag, ctag)
        if cell.answered:
            c.create_rectangle(cell.x, cell.y, cell.x + cell.w, cell.y + cell.h,
                               fill=r.DIM, outline=r.CAT_BG, width=1, tags=tags)
            return
        dy = -3 if cell.hover else 0
        sd.draw_tile(c, cell.x, cell.y + dy, cell.w, cell.h, ctag,
                     outline=r.ACCENT if cell.hover else None)
        for item in c.find_withtag(ctag):
            c.addtag_withtag(self.tag, item)
        size = max(20, min(48, int(cell.h * 0.42)))
        sd.shadow_text(c, cell.x + cell.w / 2, cell.y + dy + cell.h / 2, str(cell.value),
                       (r.FONT, size, "bold"), r.ACCENT, ctag)
        for item in c.find_withtag(ctag):
            c.addtag_withtag(self.tag, item)
        if self.card is not None:
            c.tag_raise(f"{self.tag}-card")

    def _hover(self, cell, on):
        if cell.answered or self.busy:
            on = False
        if cell.hover == on:
            return
        cell.hover = on
        self.app.canvas.config(cursor="hand2" if on else "")
        self._draw_cell(cell)

    # ------------------------------------------------------------------
    # Score-Leiste
    # ------------------------------------------------------------------

    def _build_score_bar(self):
        c, W, H = self.app.canvas, self.app.w, self.app.h
        n = len(r.teams)
        bar_y = H - BAR_H
        c.create_line(40, bar_y - 10, W - 40, bar_y - 10, fill=r.ACCENT, width=2,
                      tags=(self.tag,))
        section_w = W / n
        name_size, pts_size = (16, 20) if n <= 6 else (13, 17)
        name_font = tkinter.font.Font(family=r.FONT, size=name_size, weight="bold")
        stag = f"{self.tag}-scorebar"
        self._score_items = []
        self._shown_points = list(r.team_points)
        for i, team in enumerate(r.teams):
            x0 = section_w * i
            cx = x0 + section_w / 2
            bg = c.create_rectangle(x0 + 4, bar_y - 4, x0 + section_w - 4, H - 6,
                                    fill=r.BG_EDGE, outline="", tags=(self.tag,))
            name = _truncate(team["name"], name_font, section_w - 10)
            c.create_text(cx, bar_y + 2, text=name, anchor="n",
                          font=(r.FONT, name_size, "bold"), fill=team["color"],
                          tags=(self.tag, stag))
            pts = c.create_text(cx, bar_y + 30, text=str(r.team_points[i]), anchor="n",
                                font=(r.FONT, pts_size, "bold"), fill="#ffffff",
                                tags=(self.tag, stag))
            self._score_items.append((bg, pts))

    def _award(self, team):
        old = self._shown_points[team]
        r.team_points[team] += self.card["value"]
        new = r.team_points[team]
        self._shown_points[team] = new
        c = self.app.canvas
        bg, pts = self._score_items[team]
        color = r.teams[team]["color"]
        self.tween(SCORE_COUNT_MS,
                   lambda p: c.itemconfig(pts, text=str(round(anim.lerp(old, new, p)))))
        self.tween(SCORE_FLASH_MS,
                   lambda p: c.itemconfig(bg, fill=anim.blend(color, r.BG_EDGE, p)),
                   easing=anim.linear)

    # ------------------------------------------------------------------
    # Karte öffnen
    # ------------------------------------------------------------------

    def open_card(self, cat, row):
        if self.busy:
            return
        cell = self.cells[cat][row]
        if cell.answered:
            return
        self.busy = True
        cell.answered = True
        cell.hover = False
        self.app.canvas.config(cursor="")
        r.to_be_switched_int -= 1
        self._draw_cell(cell)

        question = r.questions[cat][row]
        answer = r.answers[cat][row] if cat < len(r.answers) and row < len(r.answers[cat]) else ""
        has_answer = bool(answer) and bool(getattr(r, "show_answers", False))
        self.state = cs.CardState(has_answer)
        W, H = self.app.w, self.app.h
        mw, mh = W * MID_SCALE, H * MID_SCALE
        self.card = {
            "cell": cell, "value": cell.value, "category": " ".join(r.categories[cat].split()),
            "question": format_question(question), "answer": answer,
            "rect": (cell.x, cell.y, cell.w, cell.h), "scale_x": 1.0,
            "face": "front", "text_t": 0.0, "lifted": False, "opening": True,
        }
        slot = (cell.x, cell.y, cell.w, cell.h)
        mid = ((W - mw) / 2, (H - mh) / 2, mw, mh)
        full = (0, 0, W, H)
        self._fit_question_font()
        self._draw_card()

        def rise(p):
            self.card["lifted"] = True
            self.card["rect"] = _lerp_rect(slot, mid, p)
            self._draw_card()

        def squeeze(p):
            self.card["scale_x"] = 1 - p
            self._draw_card()

        def to_back():
            self.card["face"] = "back"

        def unsqueeze(p):
            self.card["scale_x"] = p
            self._draw_card()

        def grow(p):
            self.card["rect"] = _lerp_rect(mid, full, p)
            self._draw_card()

        def to_question():
            self.card["face"] = "question"
            self.card["lifted"] = False

        def text_in(p):
            self.card["text_t"] = p
            self._draw_card()

        def opened():
            self.card["opening"] = False
            audio.play_music(TIMER_AUDIO, loop=False)

        self._chain([
            (RISE_MS, rise, anim.ease_out_cubic, None),
            (SQUEEZE_MS, squeeze, anim.ease_in_cubic, to_back),
            (UNSQUEEZE_MS, unsqueeze, anim.ease_out_cubic, None),
            (GROW_MS, grow, anim.ease_out_cubic, to_question),
            (TEXT_IN_MS, text_in, anim.linear, opened),
        ])

    def _chain(self, steps, on_done=None):
        """Spielt Tweens nacheinander ab (Zeiten × FLIP_SLOW)."""
        def run(idx):
            if idx >= len(steps):
                if on_done:
                    on_done()
                return
            ms, fn, easing, after = steps[idx]

            def done():
                if after:
                    after()
                run(idx + 1)

            self._card_tweens.append(self.tween(ms * FLIP_SLOW, fn, easing, done))
        run(0)

    def _cancel_card_tweens(self):
        for t in self._card_tweens:
            t.cancel()
        self._card_tweens = []

    # ------------------------------------------------------------------
    # Karte zeichnen
    # ------------------------------------------------------------------

    def _fit_question_font(self):
        """Startgröße 48; bei zu langem Text in 4er-Schritten bis min. 24 verkleinern."""
        c, W, H = self.app.canvas, self.app.w, self.app.h
        size = 48
        while True:
            tmp = c.create_text(W / 2, H / 2, text=self.card["question"],
                                font=(r.FONT, size, "bold"), width=0.85 * W,
                                justify="center")
            x1, y1, x2, y2 = c.bbox(tmp)
            c.delete(tmp)
            if y2 - y1 <= 0.8 * H or size <= 24:
                break
            size -= 4
        self.card["q_size"] = size

    def _draw_card(self):
        card = self.card
        if card is None:
            return
        c, W, H = self.app.canvas, self.app.w, self.app.h
        ktag = f"{self.tag}-card"
        c.delete(ktag)
        tags = (self.tag, ktag)
        x, y, w, h = card["rect"]
        dw = w * card["scale_x"]
        dx = x + (w - dw) / 2
        face = card["face"]
        if card["lifted"]:
            c.create_rectangle(dx + 10, y + 16, dx + dw + 10, y + h + 16,
                               fill=r.BG_EDGE, outline="", tags=tags)
        if face == "answer":
            top, bottom = r.ACCENT, anim.blend(r.ACCENT, "#000000", 0.15)
        else:
            top, bottom = r.TILE_TOP, r.TILE_BOTTOM
        sd.draw_tile(c, dx, y, dw, h, ktag, top=top, bottom=bottom)
        for item in c.find_withtag(ktag):
            c.addtag_withtag(self.tag, item)
        if dw < 4:
            return
        cx, cy = dx + dw / 2, y + h / 2
        if face == "front":
            size = max(20, min(48, int(h * 0.42)))
            sd.shadow_text(c, cx, cy, str(card["value"]), (r.FONT, size, "bold"),
                           r.ACCENT, ktag)
        elif face == "back":
            sd.shadow_text(c, cx, cy - h * 0.12, card["category"],
                           (r.FONT, max(10, int(h * 0.09)), "bold"), "#ffffff", ktag,
                           width=dw - 20, justify="center")
            sd.shadow_text(c, cx, cy + h * 0.1, str(card["value"]),
                           (r.FONT, max(16, int(h * 0.2)), "bold"), r.ACCENT, ktag)
        elif face == "question":
            color = anim.blend(r.TILE_BOTTOM, "#ffffff", card["text_t"])
            c.create_text(cx, cy, text=card["question"], width=0.85 * W,
                          justify="center", font=(r.FONT, card["q_size"], "bold"),
                          fill=color, tags=tags + (f"{self.tag}-question",))
            c.create_text(cx, y + h - 30, text=f"{card['category']} · {card['value']} PUNKTE",
                          font=(r.FONT, 14, "bold"),
                          fill=anim.blend(r.TILE_BOTTOM, r.ACCENT, card["text_t"]),
                          tags=tags + (f"{self.tag}-qfooter",))
        elif face == "answer":
            c.create_text(cx, cy - 0.2 * h, text="ANTWORT", font=(r.FONT, 28, "bold"),
                          fill=r.DIM, tags=tags)
            c.create_text(cx, cy, text=card["answer"], width=0.85 * W, justify="center",
                          font=(r.FONT, 44, "bold"), fill=r.DIM, tags=tags)
            if self.state.state == "answer_manual":
                c.create_text(cx, y + h - 40, text="Beliebige Taste: zurück",
                              font=(r.FONT, 16), fill=r.DIM, tags=tags)
        c.tag_raise(ktag)

    # ------------------------------------------------------------------
    # Tasten
    # ------------------------------------------------------------------

    def on_key(self, event):
        if not self.busy or self.card is None or self.card.get("closing"):
            return
        res = self.state.handle_key(event.char, event.keysym, len(r.teams))
        if res.action == cs.IGNORE:
            return
        if res.action == cs.STOP_AUDIO:
            audio.stop_music()
            return
        if self.card["opening"]:
            # Taste während der Öffnung: Animation abbrechen, von hier aus weiter
            self._cancel_card_tweens()
            self.card["opening"] = False
            self.card["lifted"] = False
            self.card["scale_x"] = 1.0
            self.card["rect"] = (0, 0, self.app.w, self.app.h)
            if self.card["face"] != "question":
                self.card["face"] = "question"
                self.card["text_t"] = 1.0
        if res.action == cs.SHOW_ANSWER:
            audio.stop_music()
            self._flip_face("answer")
        elif res.action == cs.BACK_TO_QUESTION:
            self._flip_face("question")
        elif res.action in (cs.AWARD, cs.NOBODY):
            audio.stop_music()
            if res.action == cs.AWARD:
                self._award(res.team)
            if res.then_show_answer:
                self._flip_face("answer")
            elif self.state.state == "answer_post_score":
                self._draw_card()      # Footer „zurück“ verschwindet
            else:
                self._close_card()
        elif res.action == cs.CLOSE:
            self._close_card()

    def _flip_face(self, face):
        self._cancel_card_tweens()

        def squeeze(p):
            self.card["scale_x"] = 1 - p
            self._draw_card()

        def switch():
            self.card["face"] = face
            self.card["text_t"] = 1.0

        def unsqueeze(p):
            self.card["scale_x"] = p
            self._draw_card()

        self._chain([
            (SQUEEZE_MS, squeeze, anim.ease_in_cubic, switch),
            (UNSQUEEZE_MS, unsqueeze, anim.ease_out_cubic, None),
        ])

    # ------------------------------------------------------------------
    # Karte schließen
    # ------------------------------------------------------------------

    def _close_card(self):
        self._cancel_card_tweens()
        card = self.card
        card["closing"] = True
        card["scale_x"] = 1.0
        start = card["rect"]
        cell = card["cell"]
        slot = (cell.x, cell.y, cell.w, cell.h)

        def text_out(p):
            card["text_t"] = 1 - p
            self._draw_card()

        def blank():
            card["face"] = "blank"

        def fly(p):
            card["rect"] = _lerp_rect(start, slot, p)
            self._draw_card()

        def finished():
            self.app.canvas.delete(f"{self.tag}-card")
            self.card = None
            self.busy = False
            if r.to_be_switched_int <= 0:
                self.later(1000, self.on_done)

        steps = []
        if card["face"] in ("question", "answer"):
            steps.append((TEXT_OUT_MS / FLIP_SLOW, text_out, anim.linear, blank))
        else:
            blank()
        steps.append((CLOSE_MS, fly, anim.ease_in_out_cubic, None))
        self._chain(steps, on_done=finished)


def _lerp_rect(a, b, p):
    return tuple(anim.lerp(a[i], b[i], p) for i in range(4))
