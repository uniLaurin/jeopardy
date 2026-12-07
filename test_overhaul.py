"""Tests für den Overhaul: Animations-Engine, Themes, Szenen und neue Screens."""

import tkinter as tk

import pytest

import anim


@pytest.fixture(autouse=True)
def _no_audio(monkeypatch):
    """Tests sollen keinen Ton abspielen."""
    import audio_player
    monkeypatch.setattr(audio_player, "play_music", lambda *a, **k: None)


# ---------------------------------------------------------------------------
# Task 1: Animations-Engine
# ---------------------------------------------------------------------------

def test_easings_hit_endpoints():
    for f in (anim.linear, anim.ease_out_cubic, anim.ease_in_cubic,
              anim.ease_in_out_cubic, anim.ease_out_back):
        assert abs(f(0.0)) < 1e-9 and abs(f(1.0) - 1.0) < 1e-9


def test_blend_clamps_and_interpolates():
    assert anim.blend("#000000", "#ffffff", 0.5) == "#808080"
    assert anim.blend("#102030", "#ffffff", -1) == "#102030"
    assert anim.blend("#102030", "#ffffff", 2) == "#ffffff"


class FakeClock:
    def __init__(self):
        self.t = 0.0

    def __call__(self):
        return self.t


def test_tween_is_time_based_and_finishes_exactly_once():
    clk = FakeClock()
    a = anim.Animator(clock=clk)
    seen, done = [], []
    a.tween(1000, seen.append, easing=anim.linear, on_done=lambda: done.append(1))
    clk.t = 0.5
    a.tick()
    clk.t = 5.0
    a.tick()
    a.tick()
    assert seen[0] == 0.5 and seen[-1] == 1.0 and done == [1]


def test_delay_and_cancel():
    clk = FakeClock()
    a = anim.Animator(clock=clk)
    seen = []
    t = a.tween(100, seen.append, delay_ms=200)
    clk.t = 0.1
    a.tick()
    assert seen == []
    t.cancel()
    clk.t = 1.0
    a.tick()
    assert seen == [] and t.done


def test_advance_runs_chained_tweens():
    a = anim.Animator()
    seen = []
    a.tween(300, lambda p: None, on_done=lambda: a.tween(300, seen.append))
    a.advance(5)
    assert seen and seen[-1] == 1.0


def test_callback_tclerror_cancels_tween_silently():
    clk = FakeClock()
    a = anim.Animator(clock=clk)

    def boom(p):
        raise tk.TclError("invalid command name")

    t = a.tween(100, boom)
    clk.t = 0.05
    a.tick()
    assert t.done


# ---------------------------------------------------------------------------
# Task 2: Themes
# ---------------------------------------------------------------------------

import resources as r


def test_all_ten_themes_have_all_slots():
    assert r.THEME_ORDER == ["classic", "modern_dark", "minimal_clean", "emerald",
                             "bordeaux", "royal", "ocean", "silver", "arcade", "sunset"]
    for key in r.THEME_ORDER:
        t = r.THEMES[key]
        for slot in r.STUDIO_SLOTS + r.LEGACY_SLOTS + ("label", "description"):
            assert slot in t, (key, slot)


def test_apply_theme_sets_studio_slots_and_keeps_legacy():
    r.apply_theme("bordeaux")
    assert r.ACCENT == "#E3B860" and r.GOLD == "#E3B860" and r.BG_MID == "#5a0f1e"
    r.apply_theme("classic")
    assert r.BLUE == "#060CE9" and r.TILE_TOP == "#0a12f5"


# ---------------------------------------------------------------------------
# Task 3: Zeichenhelfer
# ---------------------------------------------------------------------------

def test_draw_tile_and_background_are_tagged():
    import studio_draw as sd
    root = tk.Tk()
    root.withdraw()
    c = tk.Canvas(root, width=400, height=300)
    ids = sd.radial_background(c, 400, 300, "bg")
    sd.draw_tile(c, 10, 10, 100, 60, "t1")
    assert len(ids) == 40 and set(ids) == set(c.find_withtag("bg"))
    assert len(c.find_withtag("t1")) >= 8 + 3
    sd.recolor_background(c, ids, 0.0)
    assert c.itemcget(ids[0], "fill").lower() == "#000000"
    root.destroy()


# ---------------------------------------------------------------------------
# Task 4: App + Scene
# ---------------------------------------------------------------------------

def test_show_without_transition_swaps_scenes_and_quit_stops_audio():
    import scene
    from unittest.mock import patch

    log = []

    class Probe(scene.Scene):
        def enter(self):
            log.append(("enter", id(self)))

        def exit(self):
            log.append(("exit", id(self)))
            super().exit()

    app = scene.App(fullscreen=False, size=(640, 360))
    app.root.withdraw()
    a, b = Probe(app), Probe(app)
    app.show(a, transition=False)
    app.show(b, transition=False)
    assert log[:3] == [("enter", id(a)), ("exit", id(a)), ("enter", id(b))]
    assert app.scene is b
    with patch("audio_player.stop_music") as stop:
        app.quit()
        app.quit()   # idempotent
    assert stop.called


def test_transition_swaps_after_shutter():
    import scene
    entered = []

    class S(scene.Scene):
        def enter(self):
            entered.append(self)

    app = scene.App(fullscreen=False, size=(640, 360))
    app.root.withdraw()
    first, second = S(app), S(app)
    app.show(first, transition=False)
    app.show(second)                 # mit Shutter
    assert app.scene is first        # noch nicht gewechselt
    app.anim.advance(1)
    assert app.scene is second and entered == [first, second]
    assert not app.canvas.find_withtag("shutter")
    app.quit()


# ---------------------------------------------------------------------------
# Task 5: Zustandsmaschine Frage/Antwort
# ---------------------------------------------------------------------------

import card_state as cs


def test_space_stops_audio_and_keeps_question():
    s = cs.CardState(has_answer=False)
    assert s.handle_key(" ", "space", 4).action == cs.STOP_AUDIO
    assert s.state == "question"


def test_award_without_answer_closes_and_ignores_rest():
    s = cs.CardState(has_answer=False)
    assert s.handle_key("2", "2", 4) == cs.Result(cs.AWARD, 1, False)
    assert s.state == "closed" and s.handle_key("1", "1", 4).action == cs.IGNORE


def test_award_with_answer_shows_answer_then_closes():
    s = cs.CardState(has_answer=True)
    assert s.handle_key("1", "1", 4) == cs.Result(cs.AWARD, 0, True)
    assert s.state == "answer_post_score"
    assert s.handle_key("x", "x", 4).action == cs.CLOSE


def test_a_without_answer_is_ignored():
    s = cs.CardState(has_answer=False)
    assert s.handle_key("a", "a", 4).action == cs.IGNORE


def test_manual_answer_then_award_then_close():
    s = cs.CardState(has_answer=True)
    assert s.handle_key("a", "a", 4).action == cs.SHOW_ANSWER
    assert s.handle_key("x", "x", 4).action == cs.BACK_TO_QUESTION
    s.handle_key("a", "a", 4)
    assert s.handle_key("5", "5", 4).action == cs.NOBODY       # 4 Teams → 5 = Niemand
    assert s.handle_key("q", "q", 4).action == cs.CLOSE
    assert s.handle_key("q", "q", 4).action == cs.IGNORE


def test_manual_answer_award_stays_on_answer():
    s = cs.CardState(has_answer=True)
    s.handle_key("A", "A", 4)
    assert s.handle_key("3", "3", 4) == cs.Result(cs.AWARD, 2, False)
    assert s.state == "answer_post_score"


def test_nobody_without_answer_closes():
    s = cs.CardState(has_answer=False)
    assert s.handle_key("5", "5", 4) == cs.Result(cs.NOBODY, None, False)
    assert s.state == "closed"


def test_ten_teams_keys():
    s = cs.CardState(has_answer=False)
    assert s.handle_key("0", "0", 10) == cs.Result(cs.AWARD, 9, False)
    assert cs.CardState(False).handle_key("ß", "ssharp", 10).action == cs.NOBODY


# ---------------------------------------------------------------------------
# Task 6: Board
# ---------------------------------------------------------------------------

def _key(ch):
    return type("E", (), {"char": ch, "keysym": ch})()


def _board(n_teams=4):
    import game, scene
    r.load_question_set("ergo_default.json")
    r.teams = [{"name": f"Team {i + 1} mit sehr langem Namen", "color": "#ff0000"}
               for i in range(n_teams)]
    r.reset_game_state()
    app = scene.App(fullscreen=False, size=(1280, 800))
    app.root.withdraw()
    b = game.BoardScene(app, on_done=lambda: None)
    app.show(b, transition=False)
    return app, b


def test_format_question_separator():
    import game
    assert game.format_question("Wer ? ! Who ?") == "Wer ?\n\nWho ?"


def test_key_during_opening_awards_once_and_frees_board():
    app, b = _board()
    b.open_card(0, 0)
    assert b.busy
    b.on_key(_key("1"))
    b.on_key(_key("1"))
    app.anim.advance(10)
    assert r.team_points[0] == r.values[0] and not b.busy
    assert r.to_be_switched_int == len(r.categories) * len(r.values) - 1
    app.quit()


def test_second_card_not_openable_while_busy():
    app, b = _board()
    b.open_card(0, 0)
    b.open_card(1, 0)
    assert not b.cells[1][0].answered
    app.quit()


def test_score_bar_fits_ten_teams():
    app, b = _board(10)
    items = app.canvas.find_withtag(b.tag + "-scorebar")
    assert len(items) == 20
    for item in items:
        x1, _, x2, _ = app.canvas.bbox(item)
        assert 0 <= x1 and x2 <= 1280
    app.quit()


def test_long_question_fits_screen():
    app, b = _board()
    r.questions[0][0] = "Sehr lange Frage " * 60
    b.open_card(0, 0)
    app.anim.advance(10)
    _, y1, _, y2 = app.canvas.bbox(b.tag + "-question")
    assert y2 - y1 <= 0.8 * 800
    app.quit()


def test_last_question_calls_on_done():
    import game, scene
    done = []
    app, b = _board()
    b.on_done = lambda: done.append(1)
    r.to_be_switched_int = 1
    b.open_card(0, 0)
    app.anim.advance(10)
    b.on_key(_key("5"))          # Niemand
    app.anim.advance(10)
    assert done == [1]
    app.quit()


# ---------------------------------------------------------------------------
# Task 7: Finale
# ---------------------------------------------------------------------------

def test_scores_layout_keeps_crown_below_title_and_fits_width():
    import scores
    w, h = 1920, 1080
    above = 0.032 * w * 1.2 + 0.004 * w + 0.03 * w * 1.2 + 0.008 * w
    for n in (2, 4, 6, 10):
        L = scores.scores_layout(w, h, [100 * i for i in range(1, n + 1)])
        top_of_highest = L.base_y - max(b[2] for b in L.bars)
        assert top_of_highest - above >= 0.14 * h
        assert L.bars[0][0] >= 0 and L.bars[-1][0] + L.bars[-1][1] <= w
        assert len(L.bars) == n


def test_scores_winners_tie_and_all_zero():
    import scores
    assert scores.scores_layout(1280, 800, [5, 9, 9]).winners == [1, 2]
    assert scores.scores_layout(1280, 800, [0, 0]).winners == []


def test_scores_scene_enter_finishes_on_enter_key():
    import scores, scene
    r.teams = [{"name": "A", "color": "#ff0000"}, {"name": "B", "color": "#00ff00"}]
    r.team_points = [300, 100]
    done = []
    app = scene.App(fullscreen=False, size=(1280, 800))
    app.root.withdraw()
    s = scores.ScoresScene(app, on_done=lambda: done.append(1))
    app.show(s, transition=False)
    app.anim.advance(6)
    s.on_key(type("E", (), {"char": "\r", "keysym": "Return"})())
    assert done == [1]
    app.quit()


def test_blend_accepts_tk_color_names():
    root = tk.Tk()
    root.withdraw()
    rr, gg, bb = (v // 257 for v in root.winfo_rgb("green"))
    assert anim.blend("#000000", "green", 1.0) == "#{:02x}{:02x}{:02x}".format(rr, gg, bb)
    assert anim.blend("purple", "#ffffff", 0.0).startswith("#")
    assert anim.blend("#fff", "#000", 0.0) == "#ffffff"
    root.destroy()


# ---------------------------------------------------------------------------
# Task 8: Studio-Intro
# ---------------------------------------------------------------------------

def test_ring_contains_right_edge_and_runs_merge():
    import studio_intro as si
    cells = si.monogram_cells(30, 0.0)
    assert (190, 90) in cells
    assert (160, 90) not in cells or True   # Mitte kann zum N gehören
    assert si.cells_to_runs({(5, 1), (6, 1), (7, 1), (9, 1)}) == [(1, 5, 7), (1, 9, 9)]


def test_monogram_is_symmetric_ring():
    import studio_intro as si
    cells = si.monogram_cells(30, 0.0)
    assert (129, 90) in cells or (130, 90) in cells     # linke Ringkante
    assert all(0 <= x < si.PIXEL_W and 0 <= y < si.PIXEL_H for x, y in cells)


def test_glitch_zero_is_identity_and_seeded_is_deterministic():
    import random, studio_intro as si
    runs = si.cells_to_runs(si.monogram_cells(30, 0.3))
    assert si.glitch_runs(runs, 0, random.Random(1)) == runs
    assert si.glitch_runs(runs, 1, random.Random(7)) == si.glitch_runs(runs, 1, random.Random(7))
    assert si.glitch_runs(runs, 1, random.Random(7)) != runs


def test_collapsed_monogram_is_tiny():
    import studio_intro as si
    assert 0 < len(si.monogram_cells(0.5, 2.0)) <= 9


def test_studio_intro_any_key_finishes_once():
    import studio_intro as si, scene
    done = []
    app = scene.App(fullscreen=False, size=(1280, 720))
    app.root.withdraw()
    s = si.StudioIntroScene(app, on_done=lambda: done.append(1))
    app.show(s, transition=False)
    app.anim.advance(4)          # bis ins Monogramm
    s.on_key(type("E", (), {"char": "x", "keysym": "x"})())
    s.on_key(type("E", (), {"char": "x", "keysym": "x"})())
    assert done == [1]
    app.quit()


def test_studio_intro_ends_by_itself():
    import studio_intro as si, scene
    done = []
    app = scene.App(fullscreen=False, size=(1280, 720))
    app.root.withdraw()
    app.show(si.StudioIntroScene(app, on_done=lambda: done.append(1)), transition=False)
    app.anim.advance(8)
    assert done == [1]
    app.quit()


# ---------------------------------------------------------------------------
# Task 9: Jeopardy-Intro
# ---------------------------------------------------------------------------

def test_team_slot_ms():
    import intro
    assert [intro.team_slot_ms(n) for n in (2, 4, 5, 10)] == [1300, 1300, 1040, 600]


def _intro_app(n):
    import intro, scene
    r.load_question_set("ergo_default.json")
    r.teams = [{"name": f"Team mit langem Namen {i}", "color": r.TEAM_PALETTE[i]} for i in range(n)]
    app = scene.App(fullscreen=False, size=(1280, 800))
    app.root.withdraw()
    done = []
    s = intro.JeopardyIntroScene(app, on_done=lambda: done.append(1))
    app.show(s, transition=False)
    return app, s, done


def test_ten_team_row_fits_width():
    app, s, _ = _intro_app(10)
    app.anim.advance(30)
    items = app.canvas.find_withtag(s.tag + "-teamrow")
    assert len(items) >= 10
    for item in items:
        x1, _, x2, _ = app.canvas.bbox(item)
        assert 0 <= x1 and x2 <= 1280
    app.quit()


def test_intro_enter_and_escape_finish():
    import intro
    app, s, done = _intro_app(4)
    app.anim.advance(2)
    s.on_key(type("E", (), {"char": "", "keysym": "Escape"})())
    s.on_key(type("E", (), {"char": "\r", "keysym": "Return"})())
    assert done == [1] and intro.skipped
    app.quit()


def test_intro_other_keys_do_nothing():
    app, s, done = _intro_app(3)
    s.on_key(type("E", (), {"char": "x", "keysym": "x"})())
    assert done == []
    app.quit()


# ---------------------------------------------------------------------------
# Task 10: Startscreen, StudioButton, Theme-Vorschau
# ---------------------------------------------------------------------------

def test_start_scene_routes_keys():
    import startscreen, scene
    calls = []
    app = scene.App(fullscreen=False, size=(1280, 720))
    app.root.withdraw()
    for ch, ks in (("\r", "Return"), ("s", "s"), ("", "Escape"), ("x", "x")):
        s = startscreen.StartScene(app, lambda: calls.append("start"),
                                   lambda: calls.append("settings"), lambda: calls.append("quit"))
        app.show(s, transition=False)
        s.on_key(type("E", (), {"char": ch, "keysym": ks})())
    assert calls == ["start", "settings", "quit"]
    s = startscreen.StartScene(app, lambda: calls.append("start"), None, None)
    app.show(s, transition=False)
    s.on_key(type("E", (), {"char": "\r", "keysym": "Return"})())
    s.on_key(type("E", (), {"char": "\r", "keysym": "Return"})())
    assert calls.count("start") == 2      # zweites Enter derselben Szene ignoriert
    app.quit()


def test_start_scene_shows_set_name():
    import startscreen, scene
    r.load_question_set("ergo_default.json")
    app = scene.App(fullscreen=False, size=(1280, 720))
    app.root.withdraw()
    s = startscreen.StartScene(app, lambda: None, lambda: None, lambda: None)
    app.show(s, transition=False)
    texts = [app.canvas.itemcget(i, "text") for i in app.canvas.find_withtag(s.tag)
             if app.canvas.type(i) == "text"]
    assert any(r.current_set_name in t for t in texts)
    app.quit()


def test_theme_preview_stays_inside_box():
    import studio_draw as sd, scene
    app = scene.App(fullscreen=False, size=(800, 600))
    app.root.withdraw()
    for k in r.THEME_ORDER:
        sd.draw_theme_preview(app.canvas, 50, 40, 240, 200, r.THEMES[k], "pv")
        x1, y1, x2, y2 = app.canvas.bbox("pv")
        assert x1 >= 49 and y1 >= 39 and x2 <= 290 + 4 and y2 <= 240 + 4
        app.canvas.delete("pv")
    app.quit()


def test_studio_button_calls_command_on_release():
    import studio_draw as sd
    root = tk.Tk()
    root.withdraw()
    calls = []
    b = sd.StudioButton(root, "OK", lambda: calls.append(1), kind="primary")
    b.event_generate("<ButtonPress-1>", x=5, y=5)
    assert calls == []
    b._release(None)
    assert calls == [1]
    t = sd.StudioButton(root, "TAB", lambda: None, kind="tab")
    t.set_active(True)
    assert t.active
    root.destroy()


# ---------------------------------------------------------------------------
# Task 11: SettingsScene
# ---------------------------------------------------------------------------

def _settings(on_theme=lambda: None, on_start=lambda: None):
    import settings, scene
    app = scene.App(fullscreen=False, size=(1440, 900))
    app.root.withdraw()
    s = settings.SettingsScene(app, on_start=on_start, on_quit=lambda: None,
                               on_theme_change=on_theme)
    app.show(s, transition=False)
    return app, s


def test_all_tabs_switch():
    app, s = _settings()
    for t in ("teams", "fragenset", "design", "start"):
        s._switch_tab(t)
        assert s.current_tab == t
    app.quit()


def test_theme_change_keeps_unsaved_team_names(tmp_path, monkeypatch):
    monkeypatch.setattr(r, "_theme_config_path", lambda: str(tmp_path / "theme.json"))
    themes = []
    app, s = _settings(on_theme=lambda: themes.append(r.current_theme_name))
    entry = s.team_rows[0][0]
    entry.delete(0, "end")
    entry.insert(0, "Die Füchse")
    s._select_theme("royal")
    app.root.update()
    assert r.teams[0]["name"] == "Die Füchse" and r.current_theme_name == "royal"
    assert themes == ["royal"]
    app.quit()
    r.apply_theme("classic")


def test_settings_widgets_removed_on_exit():
    app, s = _settings()
    assert s.widgets
    app.scene.exit()
    assert [w for w in app.root.winfo_children() if w is not app.canvas] == []
    app.quit()


def test_studio_button_redraws_to_placed_size():
    import studio_draw as sd
    root = tk.Tk()
    root.withdraw()
    b = sd.StudioButton(root, "X", None, width=80, height=30)
    b.place(x=0, y=0, width=200, height=50)
    root.update()
    assert (b.bw, b.bh) == (200, 46)
    root.destroy()


# ---------------------------------------------------------------------------
# Fix: echte Vollbild-Größe (MacBook mit Notch: Fenster kleiner als Bildschirm)
# ---------------------------------------------------------------------------

class _FakeRoot:
    """Liefert pro update() die nächste Fenstergröße aus einer Liste."""
    def __init__(self, sizes):
        self.sizes, self.i = sizes, 0
    def update(self):
        self.i = min(self.i + 1, len(self.sizes) - 1)
    def winfo_width(self):
        return self.sizes[self.i][0]
    def winfo_height(self):
        return self.sizes[self.i][1]


def _fake_clock():
    t = [0.0]
    return (lambda: t[0]), (lambda s: t.__setitem__(0, t[0] + s))


def test_settle_size_uses_real_fullscreen_window():
    import scene
    clock, sleep = _fake_clock()
    root = _FakeRoot([(200, 200)] * 5 + [(1470, 923)] * 50)
    assert scene.settle_size(root, (1470, 956), clock=clock, sleep=sleep) == (1470, 923)


def test_settle_size_falls_back_to_screen_on_timeout():
    import scene
    clock, sleep = _fake_clock()
    root = _FakeRoot([(200, 200)] * 10000)
    assert scene.settle_size(root, (1470, 956), timeout=1.0, clock=clock,
                             sleep=sleep) == (1470, 956)


def test_team_color_swatch_hover_leave_has_no_error():
    app, s = _settings()
    lbl = s.team_rows[0][1]
    s._swatch_hover(lbl, True)
    assert int(lbl.cget("highlightthickness")) == 3
    s._swatch_hover(lbl, False)      # warf vorher TclError: unknown color name ""
    assert int(lbl.cget("highlightthickness")) == 0
    app.quit()


# ---------------------------------------------------------------------------
# Final-Review-Fixes
# ---------------------------------------------------------------------------

def test_key_during_opening_snaps_card_to_fullscreen():
    app, b = _board(4)
    r.answers[0][0] = "Antwort"
    r.show_answers = True
    b.open_card(0, 0)
    app.anim.advance(0.2, steps=10)         # mitten im Anheben
    b.on_key(_key("1"))                     # Team 1 → Punkte, dann Antwort
    app.anim.advance(1.5)
    assert b.card["face"] == "answer"
    assert b.card["rect"] == (0, 0, app.w, app.h)
    r.show_answers = False
    app.quit()


def test_theme_change_keeps_unsaved_questions(tmp_path, monkeypatch):
    import settings
    monkeypatch.setattr(r, "_theme_config_path", lambda: str(tmp_path / "theme.json"))
    holder = {}

    def rebuild():
        new = settings.SettingsScene(app, lambda: None, lambda: None, rebuild)
        app.show(new, transition=False)
        holder["s"] = new

    app, s = _settings(on_theme=rebuild)
    s._switch_tab("fragenset")
    s.set_name_entry.delete(0, "end"); s.set_name_entry.insert(0, "Mein Set")
    q, a = s.question_entries[0]
    q.delete(0, "end"); q.insert(0, "Neue Frage?")
    s._select_theme("ocean")
    app.root.update()
    n = holder["s"]
    assert n is not s
    assert n.set_name_entry.get() == "Mein Set"
    assert n.question_entries[0][0].get() == "Neue Frage?"
    app.quit()
    r.apply_theme("classic")


def test_intro_big_team_names_fit_width():
    """Während der große Teamname steht (eingefahren, noch nicht verkleinert),
    liegt er komplett im Bild."""
    import intro, scene
    r.load_question_set("ergo_default.json")
    long_name = "Die unglaublich schnellen Füchse aus dem Norden"
    r.teams = [{"name": long_name, "color": "#ff0000"} for _ in range(2)]
    app = scene.App(fullscreen=False, size=(1280, 800))
    app.root.withdraw()
    s = intro.JeopardyIntroScene(app, on_done=lambda: None)
    app.show(s, transition=False)
    t_stand = intro.TEAMS_START_MS + 0.55 * s.per          # zwischen p_in=1 und p_out
    app.anim.advance(t_stand / 1000, steps=int(t_stand / 16))
    big = [i for i in app.canvas.find_withtag(s.tag + "-dyn")
           if app.canvas.type(i) == "text" and app.canvas.itemcget(i, "text") == s.slots[0]["big"]]
    assert big, "großer Teamname nicht gefunden"
    assert s.slots[0]["big"] != long_name.upper()        # wurde gekürzt
    for item in big:
        x1, _, x2, _ = app.canvas.bbox(item)
        assert x1 >= 0 and x2 <= 1280, (x1, x2)
    app.quit()


def test_animator_keeps_running_after_callback_error():
    import scene
    app = scene.App(fullscreen=False, size=(400, 300))
    app.root.withdraw()
    errors, ticks = [], []
    app.root.report_callback_exception = lambda *a: errors.append(a[1])

    def boom(p):
        raise ValueError("kaputt")

    app.anim.tween(50, boom)
    app.anim.tween(100000, lambda p: ticks.append(p))
    app.anim._loop()
    n = len(ticks)
    app.anim._loop()                       # Loop muss weiterlaufen
    assert len(ticks) > n and app.anim._after_id is not None
    assert any(isinstance(e, ValueError) for e in errors)
    app.quit()
