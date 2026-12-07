"""
Settings als Szene im TV-Studio-Look (gleiche Bedienung wie vorher).

Vier Tabs:
    TEAMS      — Teamanzahl, Namen und Farben konfigurieren
    FRAGENSET  — Fragensets auswählen, erstellen, bearbeiten, löschen
    DESIGN     — 10 Themes als Mini-Vorschau (draw_theme_preview)
    START      — Zusammenfassung + großer "SPIEL STARTEN" Button

Die Widgets liegen direkt auf app.root über dem App-Canvas (Hintergrund +
Header sind Canvas-Items) und werden beim Verlassen der Szene zerstört.

Nur ein Tab ist gleichzeitig sichtbar. Umschalten per Klick auf die Tab-Buttons.
Eingaben werden beim Tab-Wechsel automatisch übernommen (Teams aus UI gelesen,
Fragen gespeichert) damit der Start-Tab immer aktuelle Infos anzeigt.
"""

import math
import tkinter as tk

import anim
import resources as r
import studio_draw as sd
from scene import Scene

TAB_SLIDE_MS = 350
CONTENT_SLIDE_MS = 300
CONTENT_SLIDE_PX = 12


def _rebind_colors():
    """Setzt die lokalen Farb-Aliase aus den Studio-Slots des aktiven Themes.

    Die alten Namen bleiben, bedeuten jetzt aber:
        BLUE        → BG_MID   (Grundton)
        GOLD        → ACCENT
        CARD_BG     → DIM      (Panel-Hintergrund)
        DARK_BLUE   → Eingabefeld-Hintergrund (DIM, 30 % dunkler)
        BORDER_BLUE → CAT_BG   (1-px-Rahmen)
    """
    global BLUE, GOLD, DARK_BLUE, CARD_BG, BORDER_BLUE
    global HOVER_GOLD, ACTIVE_GOLD, LABEL_GRAY
    BLUE = r.BG_MID
    GOLD = r.ACCENT
    CARD_BG = r.DIM
    DARK_BLUE = anim.blend(r.DIM, "#000000", 0.3)
    BORDER_BLUE = r.CAT_BG
    HOVER_GOLD = r.HOVER_GOLD
    ACTIVE_GOLD = r.ACTIVE_GOLD
    LABEL_GRAY = r.LABEL_GRAY


_rebind_colors()

# Editor-Zustand, der einen Theme-Wechsel überlebt: _select_theme() legt ihn ab,
# enter() der neu aufgebauten Szene stellt ihn wieder her.
_carry = None


# ---------------------------------------------------------------------------
# Hover / Focus helpers
# ---------------------------------------------------------------------------

def _bind_focus_border(entry, focus_highlight=None):
    """Zeigt einen Akzent-Rahmen an, wenn ein Eingabefeld den Fokus hat."""
    entry.config(highlightbackground=BORDER_BLUE, highlightcolor=focus_highlight or GOLD,
                 highlightthickness=2)


def _make_secondary_btn(parent, text, command, width=80, height=35, font_size=12):
    """Sekundärer Studio-Button (Kachel-Look, Akzent-Schrift)."""
    return sd.StudioButton(parent, text, command, kind="secondary", width=width,
                           height=height, font_size=font_size, bg=CARD_BG)


def _make_primary_btn(parent, text, command, width=200, height=42, font_size=14):
    """Primärer Studio-Button (Akzent-Farbe)."""
    return sd.StudioButton(parent, text, command, kind="primary", width=width,
                           height=height, font_size=font_size, bg=CARD_BG)


# ---------------------------------------------------------------------------
# Color Picker
# ---------------------------------------------------------------------------

class ColorPicker(tk.Toplevel):
    """Kleines Popup-Fenster zur Auswahl einer Teamfarbe aus einer Farbpalette."""

    def __init__(self, parent, current_color, callback):
        super().__init__(parent)
        self.overrideredirect(True)
        self.configure(bg=CARD_BG, highlightbackground=GOLD, highlightthickness=2)
        self.callback = callback

        x = parent.winfo_rootx() + parent.winfo_width() + 5
        y = parent.winfo_rooty()
        self.geometry(f"+{x}+{y}")

        for i, color in enumerate(r.TEAM_PALETTE):
            swatch = tk.Frame(self, bg=color, width=50, height=50,
                              highlightbackground=GOLD, highlightthickness=1,
                              cursor="hand2")
            swatch.grid(row=i // 5, column=i % 5, padx=4, pady=4)
            swatch.bind("<Button-1>", lambda e, c=color: self._pick(c))
            swatch.bind("<Enter>", lambda e, s=swatch: s.config(highlightthickness=3))
            swatch.bind("<Leave>", lambda e, s=swatch: s.config(highlightthickness=1))

        self.bind("<Escape>", lambda e: self.destroy())
        self.focus_set()
        self.grab_set()

    def _pick(self, color):
        self.callback(color)
        self.destroy()


# ---------------------------------------------------------------------------
# Settings Screen (Tabbed)
# ---------------------------------------------------------------------------

class SettingsScene(Scene):
    """Settings-Szene mit vier Tabs: TEAMS, FRAGENSET, DESIGN, START."""

    def __init__(self, app, on_start, on_quit, on_theme_change):
        super().__init__(app)
        self.on_start = on_start
        self.on_quit = on_quit
        self.on_theme_change = on_theme_change

    def enter(self):
        _rebind_colors()
        self.root = self.app.root
        self.sw = self.app.w
        self.sh = self.app.h
        before = set(self.root.winfo_children())
        self._underline_tween = None
        self._content_tween = None

        # Editor-Zustand
        self.editor_data = None
        self.editor_filename = None
        self.current_cat_index = -1
        self.team_rows = []
        self.question_entries = []
        self.game_started = False
        self.theme_changed = False

        # Tk-Variable für den "Antworten anzeigen"-Toggle pro Set
        self.show_answers_var = tk.BooleanVar(value=False)

        # Tab-State
        self.current_tab = "teams"
        self.tab_buttons = {}   # name → Button
        self.tab_frames = {}    # name → Frame

        # Header + Tab Navigation
        self._build_header()
        self._build_tab_navigation()

        # Content-Bereich für die Tabs
        self.content_x = 40
        self.content_y = 210
        self.content_w = self.sw - 80
        self.content_h = self.sh - self.content_y - 40

        # Tabs aufbauen
        self._build_teams_tab()
        self._build_fragenset_tab()
        self._build_design_tab()
        self._build_start_tab()

        # Initiale Daten laden — nach einem Theme-Wechsel stattdessen den alten
        # Editor-Zustand übernehmen (Fragefelder nur einmal bauen)
        global _carry
        carry, _carry = _carry, None
        self._refresh_set_listbox(load_first=not self._carry_usable(carry))
        self._update_key_info()

        # Alle neuen Top-Level-Widgets gehören der Szene (exit() zerstört sie)
        self.widgets.extend(w for w in self.root.winfo_children() if w not in before)

        start_tab = "teams"
        if carry is not None:
            if self._carry_usable(carry):
                self._restore_editor(carry)
            start_tab = carry["tab"]

        self._switch_tab(start_tab, animate=False)

    @staticmethod
    def _carry_usable(carry):
        if carry is None or carry["editor_data"] is None:
            return False
        return carry["filename"] in {fn for fn, _ in r.list_question_sets()}

    def _restore_editor(self, carry):
        """Stellt den Editor-Zustand aus einer früheren Szene wieder her."""
        files = [fn for fn, _ in self._sets]
        if carry["filename"] in files:
            idx = files.index(carry["filename"])
            self.set_listbox.selection_clear(0, tk.END)
            self.set_listbox.selection_set(idx)
            self.editor_data = carry["editor_data"]
            self.editor_filename = carry["filename"]
            self.current_cat_index = -1
            self.set_name_entry.delete(0, tk.END)
            self.set_name_entry.insert(0, carry["set_name"])
            self.values_entry.delete(0, tk.END)
            self.values_entry.insert(0, carry["values"])
            self._refresh_cat_listbox()
            cat = carry["cat_index"]
            if 0 <= cat < len(self.editor_data.get("categories", [])):
                self.cat_listbox.selection_clear(0, tk.END)
                self.cat_listbox.selection_set(cat)
                self._show_category(cat)
            self.show_answers_var.set(carry["show_answers"])

    def on_key(self, event):
        if event.keysym == "Escape":
            self._quit_app()

    # ------------------------------------------------------------------
    # Header + Tab Navigation
    # ------------------------------------------------------------------

    def _build_header(self):
        """Studio-Hintergrund + Überschrift 'SETUP' mit Akzent-Linie (Canvas-Items)."""
        c = self.app.canvas
        sd.radial_background(c, self.sw, self.sh, self.tag)
        sd.shadow_text(c, self.sw / 2, 20, "SETUP", (r.FONT, r.FONT_TITLE, "bold"),
                       GOLD, self.tag, offset=3, anchor="n")
        c.create_line(self.sw / 2 - 300, 97, self.sw / 2 + 300, 97, fill=GOLD, width=3,
                      tags=(self.tag,))

    def _build_tab_navigation(self):
        """Baut die drei Tab-Buttons unter dem Header auf."""
        nav_y = 130
        nav_h = 60
        total_w = self.sw - 80
        tab_w = total_w // 4

        # Tab-Geometrie merken, damit wir die Unterstreichung ohne winfo_x()
        # positionieren können (winfo_x liefert 0 bevor das Fenster gemapped ist).
        self._tab_geom = {}  # key → (x, y, w, h)
        self._tab_nav_y = nav_y
        self._tab_nav_h = nav_h

        # Tab-Leiste als Panel hinter den Tabs
        tk.Frame(self.root, bg=CARD_BG, highlightbackground=BORDER_BLUE,
                 highlightthickness=1).place(x=36, y=nav_y - 4, width=total_w + 8,
                                             height=nav_h + 8)
        tabs = [("teams", "TEAMS"), ("fragenset", "FRAGENSET"),
                ("design", "DESIGN"), ("start", "START")]
        for i, (key, label) in enumerate(tabs):
            bx = 40 + i * tab_w
            bw = tab_w - 4
            btn = sd.StudioButton(self.root, label, lambda k=key: self._switch_tab(k),
                                  kind="tab", width=bw, height=nav_h - 4, font_size=18,
                                  bg=CARD_BG)
            btn.place(x=bx, y=nav_y, width=bw, height=nav_h)
            self._tab_geom[key] = (bx, nav_y, bw, nav_h)
            self.tab_buttons[key] = btn

        # Akzent-Unterstreichung für den aktiven Tab (gleitet per Tween)
        self.tab_underline = tk.Frame(self.root, bg=GOLD)
        self._underline_pos = None   # (x, w), gesetzt in _switch_tab

    def _switch_tab(self, tab_name, animate=True):
        """Wechselt zum angegebenen Tab. Blendet alle anderen aus."""
        # Beim Verlassen von TEAMS/FRAGENSET: Zustand übernehmen
        if self.current_tab == "teams":
            self._read_teams_from_ui()
        elif self.current_tab == "fragenset":
            self._save_current_questions()

        self.current_tab = tab_name

        for key, btn in self.tab_buttons.items():
            btn.set_active(key == tab_name)

        # Unterstreichung gleitet zum aktiven Tab. Gespeicherte Geometrie statt
        # winfo_x() (das vor dem ersten Mapping 0 liefert).
        bx, by, bw, bh = self._tab_geom[tab_name]
        uy = by + bh - 4
        if self._underline_tween is not None:
            self._underline_tween.cancel()
        if self._underline_pos is None or not animate:
            self.tab_underline.place(x=bx, y=uy, width=bw, height=4)
        else:
            x0, w0 = self._underline_pos

            def slide(p):
                self.tab_underline.place(x=anim.lerp(x0, bx, p), y=uy,
                                         width=anim.lerp(w0, bw, p), height=4)

            self._underline_tween = self.tween(TAB_SLIDE_MS, slide, anim.ease_out_cubic)
        self._underline_pos = (bx, bw)
        self.tab_underline.lift()

        # Frames umschalten; neuer Inhalt gleitet 12 px von unten ein
        if self._content_tween is not None:
            self._content_tween.cancel()
        for key, frame in self.tab_frames.items():
            if key != tab_name:
                frame.place_forget()
        frame = self.tab_frames[tab_name]
        geo = dict(x=self.content_x, width=self.content_w, height=self.content_h)
        if animate:
            frame.place(y=self.content_y + CONTENT_SLIDE_PX, **geo)
            self._content_tween = self.tween(
                CONTENT_SLIDE_MS,
                lambda p: frame.place(y=self.content_y + CONTENT_SLIDE_PX * (1 - p), **geo),
                anim.ease_out_cubic)
        else:
            frame.place(y=self.content_y, **geo)

        # START-Tab: Zusammenfassung aktualisieren
        if tab_name == "start":
            self._refresh_start_summary()

    # ------------------------------------------------------------------
    # TEAMS Tab
    # ------------------------------------------------------------------

    def _build_teams_tab(self):
        """Baut den TEAMS-Tab auf: Steuerzeile + Grid mit Team-Karten."""
        tab = tk.Frame(self.root, bg=CARD_BG,
                       highlightbackground=BORDER_BLUE, highlightthickness=1)

        self.tab_frames["teams"] = tab

        # Titel
        tk.Label(
            tab, text="TEAMS KONFIGURIEREN",
            font=(r.FONT, r.FONT_SECTION, "bold"), fg=GOLD, bg=CARD_BG
        ).place(x=30, y=20)

        # --- Steuerzeile: Anzahl + Key-Info ---
        ctrl_y = 75

        tk.Label(
            tab, text="Anzahl:", font=(r.FONT, r.FONT_BODY),
            fg=LABEL_GRAY, bg=CARD_BG
        ).place(x=30, y=ctrl_y + 8)

        minus_btn = _make_secondary_btn(tab, "−", self._remove_team, width=40, height=40,
                                        font_size=20)
        minus_btn.place(x=125, y=ctrl_y, width=40, height=40)

        self.team_count_label = tk.Label(
            tab, text=str(len(r.teams)), font=(r.FONT, 20, "bold"),
            fg=GOLD, bg=DARK_BLUE, width=3
        )
        self.team_count_label.place(x=170, y=ctrl_y, width=50, height=40)

        plus_btn = _make_secondary_btn(tab, "+", self._add_team, width=40, height=40,
                                       font_size=20)
        plus_btn.place(x=225, y=ctrl_y, width=40, height=40)

        # Key-Info-Box rechts neben der Anzahl-Steuerung
        self.key_info_label = tk.Label(
            tab, text="", font=(r.FONT, r.FONT_SMALL),
            fg=LABEL_GRAY, bg=DARK_BLUE, justify="left", anchor="w",
            padx=15, pady=8
        )
        self.key_info_label.place(x=300, y=ctrl_y, width=self.content_w - 340, height=40)

        # --- Team-Karten-Grid ---
        self.team_grid = tk.Frame(tab, bg=CARD_BG)
        self.team_grid.place(x=30, y=150, width=self.content_w - 60,
                             height=self.content_h - 180)

        self._rebuild_team_rows()

    def _rebuild_team_rows(self):
        """Erstellt die Team-Karten neu (3 Karten pro Zeile)."""
        for widget in self.team_grid.winfo_children():
            widget.destroy()
        self.team_rows.clear()
        self.team_stripes = []

        # Bewusst NICHT winfo_width() — das liefert vor dem ersten Mapping 1
        # (truthy), wodurch ein `or`-Fallback nicht greift und card_w negativ
        # wird. Die geplante Grid-Breite steht fest aus der place-Geometrie.
        grid_w = self.content_w - 60
        # Bis 6 Teams: 3 Karten pro Zeile; darüber 5 pro Zeile (max. 2 Zeilen)
        per_row = 3 if len(r.teams) <= 6 else 5
        card_w = (grid_w - (per_row - 1) * 20) // per_row  # 20px Abstand
        card_h = 150

        for i, team in enumerate(r.teams):
            col = i % per_row
            row = i // per_row
            cx = col * (card_w + 20)
            cy = row * (card_h + 20)

            # Team-Karte: Panel mit 6-px-Farbstreifen links
            card = tk.Frame(
                self.team_grid, bg=CARD_BG,
                highlightbackground=BORDER_BLUE, highlightthickness=1
            )
            card.place(x=cx, y=cy, width=card_w, height=card_h)
            stripe = tk.Frame(card, bg=team["color"])
            stripe.place(x=0, y=0, width=6, relheight=1)
            self.team_stripes.append(stripe)

            tk.Label(
                card, text=f"TEAM {i + 1} · TASTE {r.team_key(i)}",
                font=(r.FONT, r.FONT_SMALL, "bold"), fg=LABEL_GRAY, bg=CARD_BG
            ).place(x=21, y=12)

            # Name-Eingabefeld
            entry = tk.Entry(
                card, font=(r.FONT, r.FONT_BODY, "bold"),
                bg=DARK_BLUE, fg="white", insertbackground=GOLD, relief="flat"
            )
            entry.place(x=21, y=40, width=card_w - 36, height=38)
            entry.insert(0, team["name"])
            _bind_focus_border(entry)

            # Farbwahl-Label + Swatch
            tk.Label(
                card, text="Farbe:", font=(r.FONT, r.FONT_SMALL),
                fg=LABEL_GRAY, bg=CARD_BG
            ).place(x=21, y=95)

            color_lbl = tk.Label(
                card, bg=team["color"], relief="flat", borderwidth=0,
                cursor="hand2"
            )
            color_lbl.place(x=81, y=92, width=50, height=32)
            color_lbl.bind("<Button-1>", lambda e, idx=i: self._open_color_picker(idx))
            color_lbl.bind("<Enter>", lambda e, lbl=color_lbl: self._swatch_hover(lbl, True))
            color_lbl.bind("<Leave>", lambda e, lbl=color_lbl: self._swatch_hover(lbl, False))

            self.team_rows.append((entry, color_lbl, team["color"]))

        self.team_count_label.config(text=str(len(r.teams)))
        self._update_key_info()

    def _swatch_hover(self, lbl, on):
        """Akzent-Rahmen um das Farbfeld beim Hover ("" ist keine gültige Tk-Farbe)."""
        lbl.config(highlightbackground=GOLD if on else CARD_BG,
                   highlightthickness=3 if on else 0)

    def _add_team(self):
        if len(r.teams) >= r.MAX_TEAMS:
            return
        palette_idx = len(r.teams) % len(r.TEAM_PALETTE)
        r.teams.append({
            "name": f"Team {len(r.teams) + 1}",
            "color": r.TEAM_PALETTE[palette_idx]
        })
        self._rebuild_team_rows()

    def _remove_team(self):
        if len(r.teams) <= r.MIN_TEAMS:
            return
        r.teams.pop()
        self._rebuild_team_rows()

    def _open_color_picker(self, team_idx):
        swatch = self.team_rows[team_idx][1]
        ColorPicker(swatch, r.teams[team_idx]["color"],
                    lambda c: self._set_team_color(team_idx, c))

    def _set_team_color(self, team_idx, color):
        r.teams[team_idx]["color"] = color
        entry, color_lbl, _ = self.team_rows[team_idx]
        color_lbl.config(bg=color)
        self.team_stripes[team_idx].config(bg=color)
        self.team_rows[team_idx] = (entry, color_lbl, color)

    def _update_key_info(self):
        n = len(r.teams)
        nobody = r.nobody_key_label(n)
        if n <= 6:
            parts = [f"{r.team_key(i)} = {team['name']}" for i, team in enumerate(r.teams)]
            parts.append(f"{nobody} = Niemand")
            text = "TASTEN IM SPIEL     " + "   ·   ".join(parts)
        else:
            # Kompakt — 10 Namen passen nicht in eine Zeile
            team_range = "1–9, 0" if n == 10 else f"1–{n}"
            text = (f"TASTEN IM SPIEL     {team_range} = Team 1–{n}"
                    f"   ·   {nobody} = Niemand")
        self.key_info_label.config(text=text)

    def _read_teams_from_ui(self):
        for i, (entry, _, color) in enumerate(self.team_rows):
            try:
                name = entry.get().strip()
            except tk.TclError:
                return
            if not name:
                name = f"Team {i + 1}"
            r.teams[i]["name"] = name
            r.teams[i]["color"] = color

    # ------------------------------------------------------------------
    # FRAGENSET Tab
    # ------------------------------------------------------------------

    def _build_fragenset_tab(self):
        """Baut den FRAGENSET-Tab auf: links Selector, rechts Editor."""
        tab = tk.Frame(self.root, bg=CARD_BG,
                       highlightbackground=BORDER_BLUE, highlightthickness=1)

        self.tab_frames["fragenset"] = tab

        # Titel
        tk.Label(
            tab, text="FRAGENSET BEARBEITEN",
            font=(r.FONT, r.FONT_SECTION, "bold"), fg=GOLD, bg=CARD_BG
        ).place(x=30, y=20)

        # --- Linke Spalte: Set-Selector ---
        sel_x = 30
        sel_y = 75
        sel_w = 300

        tk.Label(
            tab, text="Fragensets:", font=(r.FONT, r.FONT_BUTTON, "bold"),
            fg=LABEL_GRAY, bg=CARD_BG
        ).place(x=sel_x, y=sel_y)

        self.set_listbox = tk.Listbox(
            tab, font=(r.FONT, r.FONT_SMALL), bg=DARK_BLUE, fg=GOLD,
            selectbackground=GOLD, selectforeground=BLUE,
            exportselection=False, relief="flat",
            highlightbackground=BORDER_BLUE, highlightthickness=2
        )
        self.set_listbox.place(x=sel_x, y=sel_y + 30, width=sel_w, height=280)
        self.set_listbox.bind("<<ListboxSelect>>", self._on_set_select)

        # Neu / Löschen Buttons unter der Listbox
        new_btn = _make_secondary_btn(tab, "Neu", self._new_set)
        new_btn.place(x=sel_x, y=sel_y + 320, width=140, height=36)

        del_btn = _make_secondary_btn(tab, "Löschen", self._delete_set)
        del_btn.place(x=sel_x + 160, y=sel_y + 320, width=140, height=36)

        # Speichern-Button (prominent, gold)
        save_btn = _make_primary_btn(tab, "Speichern", self._save_set, width=sel_w,
                                     height=42, font_size=r.FONT_BUTTON)
        save_btn.place(x=sel_x, y=sel_y + 370, width=sel_w, height=42)

        # Status-Label unter dem Save-Button
        self.status_label = tk.Label(
            tab, text="", font=(r.FONT, r.FONT_SMALL), fg=r.ERROR_RED, bg=CARD_BG
        )
        self.status_label.place(x=sel_x, y=sel_y + 420, width=sel_w)

        # --- Rechte Spalte: Editor ---
        ed_x = sel_x + sel_w + 40
        ed_y = 75
        ed_w = self.content_w - ed_x - 30

        tk.Label(
            tab, text="Name:", font=(r.FONT, r.FONT_BUTTON),
            fg=LABEL_GRAY, bg=CARD_BG
        ).place(x=ed_x, y=ed_y)

        self.set_name_entry = tk.Entry(
            tab, font=(r.FONT, r.FONT_BUTTON),
            bg=DARK_BLUE, fg="white", insertbackground=GOLD, relief="flat"
        )
        self.set_name_entry.place(x=ed_x + 80, y=ed_y - 4, width=ed_w - 100, height=36)
        _bind_focus_border(self.set_name_entry)

        # Antworten-Toggle (Checkbutton) — eigene Zeile unter "Name"
        ed_y += 40
        chk = tk.Checkbutton(
            tab, text="Antworten nach Beantwortung anzeigen",
            variable=self.show_answers_var,
            font=(r.FONT, r.FONT_SMALL),
            fg=LABEL_GRAY, bg=CARD_BG,
            activeforeground=GOLD, activebackground=CARD_BG,
            selectcolor=DARK_BLUE,
        )
        chk.place(x=ed_x, y=ed_y - 4)

        ed_y += 50
        tk.Label(
            tab, text="Werte:", font=(r.FONT, r.FONT_BUTTON),
            fg=LABEL_GRAY, bg=CARD_BG
        ).place(x=ed_x, y=ed_y)

        self.values_entry = tk.Entry(
            tab, font=(r.FONT, r.FONT_BUTTON),
            bg=DARK_BLUE, fg="white", insertbackground=GOLD, relief="flat"
        )
        self.values_entry.place(x=ed_x + 80, y=ed_y - 4, width=ed_w - 100, height=36)
        _bind_focus_border(self.values_entry)

        # Kategorien-Bereich
        ed_y += 55
        cat_col_w = 260
        cat_x = ed_x
        q_x = ed_x + cat_col_w + 30

        tk.Label(
            tab, text="Kategorien:", font=(r.FONT, r.FONT_BUTTON, "bold"),
            fg=LABEL_GRAY, bg=CARD_BG
        ).place(x=cat_x, y=ed_y)

        tk.Label(
            tab, text="Fragen:", font=(r.FONT, r.FONT_BUTTON, "bold"),
            fg=LABEL_GRAY, bg=CARD_BG
        ).place(x=q_x, y=ed_y)

        ed_y += 28

        self.cat_listbox = tk.Listbox(
            tab, font=(r.FONT, 12), bg=DARK_BLUE, fg=GOLD,
            selectbackground=GOLD, selectforeground=BLUE,
            exportselection=False, relief="flat",
            highlightbackground=BORDER_BLUE, highlightthickness=2
        )
        self.cat_listbox.place(x=cat_x, y=ed_y, width=cat_col_w, height=200)
        self.cat_listbox.bind("<<ListboxSelect>>", self._on_cat_select)

        cat_btn_y = ed_y + 210
        add_cat_btn = _make_secondary_btn(tab, "+ Kat.", self._add_category, font_size=11)
        add_cat_btn.place(x=cat_x, y=cat_btn_y, width=120, height=32)

        rm_cat_btn = _make_secondary_btn(tab, "- Kat.", self._remove_category, font_size=11)
        rm_cat_btn.place(x=cat_x + 140, y=cat_btn_y, width=120, height=32)

        # Kategorie-Name
        cat_name_y = cat_btn_y + 45
        tk.Label(
            tab, text="Kat-Name:", font=(r.FONT, r.FONT_SMALL),
            fg=LABEL_GRAY, bg=CARD_BG
        ).place(x=cat_x, y=cat_name_y)

        self.cat_name_entry = tk.Entry(
            tab, font=(r.FONT, r.FONT_SMALL),
            bg=DARK_BLUE, fg="white", insertbackground=GOLD, relief="flat"
        )
        self.cat_name_entry.place(x=cat_x + 90, y=cat_name_y - 4, width=cat_col_w - 90, height=30)
        _bind_focus_border(self.cat_name_entry)
        self.cat_name_entry.bind("<FocusOut>", self._on_cat_name_change)
        self.cat_name_entry.bind("<Return>", self._on_cat_name_change)

        # Fragen-Frame rechts
        # Breite auch als Attribut speichern, damit _show_category nicht auf
        # winfo_width() angewiesen ist (liefert vor dem ersten Mapping 1).
        self._q_frame_w = ed_w - cat_col_w - 30
        # Höhe dynamisch: vom Tab-Boden minus 30px Margin. Pro Frage werden
        # 80px gebraucht (Q + A übereinander), bei 5 Werten = 400px.
        q_frame_h = self.content_h - ed_y - 30
        self.q_frame = tk.Frame(tab, bg=CARD_BG)
        self.q_frame.place(x=q_x, y=ed_y,
                           width=self._q_frame_w, height=q_frame_h)

    def _refresh_set_listbox(self, load_first=True):
        self.set_listbox.delete(0, tk.END)
        self._sets = r.list_question_sets()
        for filename, display_name in self._sets:
            self.set_listbox.insert(tk.END, display_name)
        if self._sets and load_first:
            self.set_listbox.selection_set(0)
            self._load_set_into_editor(self._sets[0][0])

    def _on_set_select(self, event):
        sel = self.set_listbox.curselection()
        if not sel:
            return
        filename = self._sets[sel[0]][0]
        self._load_set_into_editor(filename)

    def _load_set_into_editor(self, filename):
        self._save_current_questions()
        try:
            import json, os
            path = os.path.join(r.get_questionsets_dir(), filename)
            with open(path, "r", encoding="utf-8") as f:
                self.editor_data = json.load(f)
        except (OSError, ValueError):
            self._set_status("Fehler beim Laden!")
            return

        # Migriere String-Fragen → Dict {"q":..., "a":""} im Editor-State
        for cat in self.editor_data.get("categories", []):
            migrated = []
            for raw in cat.get("questions", []):
                q_text, a_text = r._normalize_question(raw)
                migrated.append({"q": q_text, "a": a_text})
            cat["questions"] = migrated
        # show_answers default = False
        self.editor_data.setdefault("show_answers", False)

        self.editor_filename = filename
        self.current_cat_index = -1

        self.set_name_entry.delete(0, tk.END)
        self.set_name_entry.insert(0, self.editor_data.get("name", ""))

        self.values_entry.delete(0, tk.END)
        vals_str = ", ".join(str(v) for v in self.editor_data.get("values", []))
        self.values_entry.insert(0, vals_str)

        self._refresh_cat_listbox()
        if self.editor_data.get("categories"):
            self.cat_listbox.selection_set(0)
            self._show_category(0)

        self.show_answers_var.set(bool(self.editor_data.get("show_answers", False)))
        self._set_status("")

    def _refresh_cat_listbox(self):
        self.cat_listbox.delete(0, tk.END)
        if not self.editor_data:
            return
        for cat in self.editor_data.get("categories", []):
            display = cat["name"].replace("\n", " ").strip()
            self.cat_listbox.insert(tk.END, display)

    def _on_cat_select(self, event):
        sel = self.cat_listbox.curselection()
        if not sel:
            return
        self._save_current_questions()
        self._show_category(sel[0])

    def _show_category(self, idx):
        if not self.editor_data or idx < 0:
            return
        cats = self.editor_data.get("categories", [])
        if idx >= len(cats):
            return

        self.current_cat_index = idx
        cat = cats[idx]

        self.cat_name_entry.delete(0, tk.END)
        self.cat_name_entry.insert(0, cat["name"])

        for w in self.q_frame.winfo_children():
            w.destroy()
        self.question_entries.clear()

        vals = self._parse_values()
        questions = cat.get("questions", [])

        # Feste Breite aus _build_fragenset_tab — winfo_width() wäre vor dem
        # ersten Mapping 1, was die Eingabefelder kaputtrendern würde.
        frame_w = self._q_frame_w

        for i in range(len(vals)):
            val_text = str(vals[i]) if i < len(vals) else "?"
            row_y = i * 80  # mehr vertikaler Platz für Q + A pro Reihe
            tk.Label(
                self.q_frame, text=f"{val_text}:", font=(r.FONT, r.FONT_BODY, "bold"),
                fg=GOLD, bg=CARD_BG, width=6, anchor="e"
            ).place(x=0, y=row_y, height=36)

            # Frage-Feld
            q_entry = tk.Entry(
                self.q_frame, font=(r.FONT, 12),
                bg=DARK_BLUE, fg="white", insertbackground=GOLD, relief="flat"
            )
            q_entry.place(x=75, y=row_y, width=frame_w - 85, height=32)
            _bind_focus_border(q_entry)

            # Antwort-Feld direkt darunter
            a_entry = tk.Entry(
                self.q_frame, font=(r.FONT, 10),
                bg=DARK_BLUE, fg=LABEL_GRAY, insertbackground=GOLD, relief="flat"
            )
            a_entry.place(x=75, y=row_y + 36, width=frame_w - 85, height=32)
            _bind_focus_border(a_entry)

            # Aktuellen Wert einsetzen — questions[i] ist jetzt Dict (nach Migration in _load_set_into_editor)
            q_dict = questions[i] if i < len(questions) else {"q": "", "a": ""}
            if isinstance(q_dict, dict):
                q_entry.insert(0, q_dict.get("q", ""))
                a_entry.insert(0, q_dict.get("a", ""))
            else:
                q_entry.insert(0, str(q_dict))

            self.question_entries.append((q_entry, a_entry))

    def _save_current_questions(self):
        if not self.editor_data or self.current_cat_index < 0:
            return
        cats = self.editor_data.get("categories", [])
        if self.current_cat_index >= len(cats):
            return

        questions = []
        for q_entry, a_entry in self.question_entries:
            try:
                q_text = q_entry.get()
                a_text = a_entry.get()
            except tk.TclError:
                return
            questions.append({"q": q_text, "a": a_text})
        cats[self.current_cat_index]["questions"] = questions

        try:
            new_name = self.cat_name_entry.get()
        except tk.TclError:
            return
        if new_name:
            cats[self.current_cat_index]["name"] = new_name

    def _on_cat_name_change(self, event):
        if not self.editor_data or self.current_cat_index < 0:
            return
        cats = self.editor_data.get("categories", [])
        if self.current_cat_index >= len(cats):
            return
        new_name = self.cat_name_entry.get()
        cats[self.current_cat_index]["name"] = new_name
        display = new_name.replace("\n", " ").strip()
        self.cat_listbox.delete(self.current_cat_index)
        self.cat_listbox.insert(self.current_cat_index, display)
        self.cat_listbox.selection_set(self.current_cat_index)

    def _add_category(self):
        if not self.editor_data:
            return
        self._save_current_questions()
        vals = self._parse_values()
        new_cat = {"name": "Neue Kategorie",
                   "questions": [{"q": "", "a": ""} for _ in range(len(vals))]}
        self.editor_data["categories"].append(new_cat)
        self._refresh_cat_listbox()
        idx = len(self.editor_data["categories"]) - 1
        self.cat_listbox.selection_set(idx)
        self._show_category(idx)

    def _remove_category(self):
        if not self.editor_data:
            return
        sel = self.cat_listbox.curselection()
        if not sel:
            return
        idx = sel[0]
        self.editor_data["categories"].pop(idx)
        self.current_cat_index = -1
        self.question_entries.clear()
        for w in self.q_frame.winfo_children():
            w.destroy()
        self.cat_name_entry.delete(0, tk.END)
        self._refresh_cat_listbox()
        if self.editor_data["categories"]:
            new_idx = min(idx, len(self.editor_data["categories"]) - 1)
            self.cat_listbox.selection_set(new_idx)
            self._show_category(new_idx)

    def _parse_values(self):
        raw = self.values_entry.get()
        result = []
        for part in raw.split(","):
            part = part.strip()
            if part.isdigit():
                result.append(int(part))
        return result if result else [100, 200, 400, 600, 1000]

    def _save_set(self):
        if not self.editor_data or not self.editor_filename:
            self._set_status("Kein Set ausgewählt!")
            return
        self._save_current_questions()

        name = self.set_name_entry.get().strip() or "Unnamed"
        vals = self._parse_values()

        self.editor_data["name"] = name
        self.editor_data["values"] = vals

        for cat in self.editor_data["categories"]:
            qs = cat.get("questions", [])
            while len(qs) < len(vals):
                qs.append({"q": "", "a": ""})
            cat["questions"] = qs[:len(vals)]

        r.save_question_set(
            self.editor_filename, name, vals,
            self.editor_data["categories"],
            show_answers=self.show_answers_var.get(),
        )
        # State im Editor-Dict aktualisieren, damit beim nächsten Tab-Wechsel kein Drift
        self.editor_data["show_answers"] = self.show_answers_var.get()
        self.status_label.config(text="Gespeichert!", fg=r.SUCCESS_GREEN)
        self.later(3000, lambda: self.status_label.config(text=""))
        self._refresh_set_listbox()
        for i, (fn, _) in enumerate(self._sets):
            if fn == self.editor_filename:
                self.set_listbox.selection_set(i)
                break

    def _new_set(self):
        vals = [100, 200, 400, 600, 1000]
        cats = [{"name": "Neue Kategorie", "questions": [""] * len(vals)}]
        existing = {fn for fn, _ in r.list_question_sets()}
        idx = 1
        while f"custom_{idx}.json" in existing:
            idx += 1
        filename = f"custom_{idx}.json"
        r.save_question_set(filename, f"Neues Set {idx}", vals, cats)
        self._refresh_set_listbox()
        for i, (fn, _) in enumerate(self._sets):
            if fn == filename:
                self.set_listbox.selection_set(i)
                self._load_set_into_editor(fn)
                break

    def _delete_set(self):
        sel = self.set_listbox.curselection()
        if not sel:
            return
        filename = self._sets[sel[0]][0]
        r.delete_question_set(filename)
        self.editor_data = None
        self.editor_filename = None
        self.current_cat_index = -1
        for w in self.q_frame.winfo_children():
            w.destroy()
        self.question_entries.clear()
        self.set_name_entry.delete(0, tk.END)
        self.values_entry.delete(0, tk.END)
        self.cat_listbox.delete(0, tk.END)
        self.cat_name_entry.delete(0, tk.END)
        self._refresh_set_listbox()

    def _set_status(self, text):
        self.status_label.config(text=text, fg=r.ERROR_RED)
        if text:
            self.later(3000, lambda: self.status_label.config(text=""))

    # ------------------------------------------------------------------
    # DESIGN Tab (Theme-Auswahl)
    # ------------------------------------------------------------------

    def _build_design_tab(self):
        """DESIGN-Tab: 10 Theme-Karten (5×2) mit Mini-Vorschau des Boards."""
        tab = tk.Frame(self.root, bg=CARD_BG,
                       highlightbackground=BORDER_BLUE, highlightthickness=1)
        self.tab_frames["design"] = tab

        tk.Label(
            tab, text="FARB-DESIGN", font=(r.FONT, r.FONT_SECTION, "bold"),
            fg=GOLD, bg=CARD_BG
        ).place(x=30, y=20)
        tk.Label(
            tab,
            text="Wähle ein Farbschema. Die Änderung wird sofort übernommen.",
            font=(r.FONT, r.FONT_SMALL), fg=LABEL_GRAY, bg=CARD_BG
        ).place(x=30, y=60)

        grid_x, grid_y = 30, 100
        grid_w = self.content_w - 60
        grid_h = self.content_h - grid_y - 20
        cols, rows, gap = 5, 2, 20
        label_h = 30
        card_w = (grid_w - (cols - 1) * gap) // cols
        card_h = (grid_h - (rows - 1) * gap) // rows
        prev_h = min(card_h - label_h, int(card_w * 0.82))
        self._theme_cards = {}
        for i, key in enumerate(r.THEME_ORDER):
            cx = grid_x + (i % cols) * (card_w + gap)
            cy = grid_y + (i // cols) * (card_h + gap)
            self._build_theme_card(tab, key, cx, cy, card_w, prev_h, label_h)

    def _build_theme_card(self, parent, key, x, y, w, h, label_h):
        """Eine Theme-Karte: Canvas mit Board-Vorschau + Name darunter."""
        theme = r.THEMES[key]
        is_active = (key == r.current_theme_name)
        canvas = tk.Canvas(parent, width=w, height=h, highlightthickness=2,
                           highlightbackground=GOLD if is_active else CARD_BG,
                           bg=theme["BG_EDGE"], cursor="hand2")
        canvas.place(x=x, y=y, width=w, height=h)
        sd.draw_theme_preview(canvas, 0, 0, w, h, theme, "pv")
        if is_active:
            canvas.create_rectangle(w - 62, 6, w - 6, 26, fill=GOLD, outline="",
                                    tags=("pv",))
            canvas.create_text(w - 34, 16, text="AKTIV", fill=r.DIM,
                               font=(r.FONT, 10, "bold"), tags=("pv",))
        label = tk.Label(parent, text=theme["label"], font=(r.FONT, r.FONT_SMALL, "bold"),
                         fg=GOLD if is_active else "white", bg=CARD_BG, cursor="hand2")
        label.place(x=x, y=y + h + 4, width=w, height=label_h - 6)

        def on_click(_e, k=key):
            self._select_theme(k)
        canvas.bind("<Button-1>", on_click)
        label.bind("<Button-1>", on_click)
        self._theme_cards[key] = canvas

    def _select_theme(self, name):
        """Übernimmt ungespeicherte Eingaben, wendet das Theme an und meldet den
        Wechsel. main.py baut daraufhin eine neue SettingsScene auf."""
        if name == r.current_theme_name:
            return
        global _carry
        self._read_teams_from_ui()
        self._save_current_questions()
        _carry = {
            "editor_data": self.editor_data, "filename": self.editor_filename,
            "cat_index": self.current_cat_index, "set_name": self.set_name_entry.get(),
            "values": self.values_entry.get(), "show_answers": self.show_answers_var.get(),
            "tab": self.current_tab,
        }
        r.apply_theme(name)
        r.save_current_theme(name)
        # erst nach dem Klick-Handler umbauen (das Widget wird dabei zerstört)
        self.root.after_idle(self.on_theme_change)

    # ------------------------------------------------------------------
    # START Tab
    # ------------------------------------------------------------------

    def _build_start_tab(self):
        """Baut den START-Tab auf: Zusammenfassung + großer Start-Button."""
        tab = tk.Frame(self.root, bg=CARD_BG,
                       highlightbackground=BORDER_BLUE, highlightthickness=1)

        self.tab_frames["start"] = tab

        # Titel
        tk.Label(
            tab, text="BEREIT ZUM START?",
            font=(r.FONT, r.FONT_SECTION, "bold"), fg=GOLD, bg=CARD_BG
        ).place(x=30, y=20)

        # Zusammenfassungs-Box
        box_x = 60
        box_y = 90
        box_w = self.content_w - 120
        box_h = self.content_h - 280

        summary_box = tk.Frame(
            tab, bg=DARK_BLUE,
            highlightbackground=BORDER_BLUE, highlightthickness=2
        )
        summary_box.place(x=box_x, y=box_y, width=box_w, height=box_h)

        # Inhalt der Box — wird bei Tab-Wechsel aktualisiert
        self.summary_content = tk.Frame(summary_box, bg=DARK_BLUE)
        self.summary_content.place(x=30, y=25,
                                   width=box_w - 60, height=box_h - 50)

        # Fehler-Label über dem Start-Button
        self.error_label = tk.Label(
            tab, text="", font=(r.FONT, r.FONT_BUTTON),
            fg=r.ERROR_RED, bg=CARD_BG
        )
        self.error_label.place(x=self.content_w // 2,
                               y=box_y + box_h + 30, anchor="n")

        # Großer "SPIEL STARTEN" Button
        start_btn = _make_primary_btn(tab, "SPIEL STARTEN", self._start_game,
                                      width=500, height=70, font_size=24)
        start_btn.place(x=self.content_w // 2,
                        y=box_y + box_h + 70, anchor="n",
                        width=500, height=70)

    def _refresh_start_summary(self):
        """Aktualisiert die Zusammenfassung im START-Tab."""
        for w in self.summary_content.winfo_children():
            w.destroy()

        # Teams-Sektion
        y = 0
        tk.Label(
            self.summary_content, text="Teams:", font=(r.FONT, r.FONT_BUTTON, "bold"),
            fg=GOLD, bg=DARK_BLUE, anchor="w"
        ).place(x=0, y=y, width=200, height=28)

        teams_text = f"{len(r.teams)} Teams"
        tk.Label(
            self.summary_content, text=teams_text, font=(r.FONT, r.FONT_BUTTON),
            fg="white", bg=DARK_BLUE, anchor="w"
        ).place(x=220, y=y, width=400, height=28)

        # Team-Namen zeigen
        y += 34
        # Ab 7 Teams zweispaltig, damit die Liste nicht aus der Box läuft
        n_cols = 1 if len(r.teams) <= 6 else 2
        n_rows = math.ceil(len(r.teams) / n_cols)
        col_w = 420
        for i, team in enumerate(r.teams):
            col = i // n_rows
            row_y = y + (i % n_rows) * 30
            col_x = col * col_w
            swatch = tk.Frame(self.summary_content, bg=team["color"],
                              highlightbackground=GOLD, highlightthickness=1)
            swatch.place(x=col_x + 20, y=row_y, width=24, height=24)
            tk.Label(
                self.summary_content, text=team["name"],
                font=(r.FONT, r.FONT_SMALL), fg="white", bg=DARK_BLUE, anchor="w"
            ).place(x=col_x + 55, y=row_y, width=col_w - 70, height=24)
        y += n_rows * 30

        y += 15

        # Fragenset-Sektion
        tk.Label(
            self.summary_content, text="Fragenset:", font=(r.FONT, r.FONT_BUTTON, "bold"),
            fg=GOLD, bg=DARK_BLUE, anchor="w"
        ).place(x=0, y=y, width=200, height=28)

        if self.editor_data:
            try:
                set_name = self.set_name_entry.get().strip() or "Unnamed"
            except tk.TclError:
                set_name = self.editor_data.get("name", "Unnamed")
            num_cats = len(self.editor_data.get("categories", []))
            try:
                vals = self._parse_values()
            except tk.TclError:
                vals = self.editor_data.get("values", [])
            info = f'"{set_name}" — {num_cats} Kategorien, Werte: {", ".join(str(v) for v in vals)}'
        else:
            info = "Kein Set ausgewählt!"

        tk.Label(
            self.summary_content, text=info, font=(r.FONT, r.FONT_SMALL),
            fg="white", bg=DARK_BLUE, anchor="w", wraplength=self.content_w - 300,
            justify="left"
        ).place(x=220, y=y, width=self.content_w - 360, height=60)

    # ------------------------------------------------------------------
    # App-Steuerung
    # ------------------------------------------------------------------

    def _quit_app(self):
        """Beendet die gesamte Anwendung ohne das Spiel zu starten."""
        self.on_quit()

    def _start_game(self):
        self._save_current_questions()
        self._read_teams_from_ui()

        if not self.editor_data or not self.editor_filename:
            self.error_label.config(text="Bitte ein Fragenset auswählen!")
            return

        try:
            if self.editor_data:
                name = self.set_name_entry.get().strip() or "Unnamed"
                vals = self._parse_values()
                self.editor_data["name"] = name
                self.editor_data["values"] = vals
                for cat in self.editor_data["categories"]:
                    qs = cat.get("questions", [])
                    while len(qs) < len(vals):
                        qs.append({"q": "", "a": ""})
                    cat["questions"] = qs[:len(vals)]
                r.save_question_set(
                    self.editor_filename, name, vals,
                    self.editor_data["categories"],
                    show_answers=self.show_answers_var.get(),
                )

            r.load_question_set(self.editor_filename)
        except Exception as e:
            self.error_label.config(text=f"Fehler: {e}")
            return

        if not r.categories:
            self.error_label.config(text="Mindestens 1 Kategorie nötig!")
            return

        for i, cat_qs in enumerate(r.questions):
            if len(cat_qs) < len(r.values):
                self.error_label.config(
                    text=f"Kategorie '{r.categories[i]}' hat zu wenige Fragen!"
                )
                return

        self.game_started = True
        self.on_start()

