"""Tests für den Overhaul: Animations-Engine, Themes, Szenen und neue Screens."""

import tkinter as tk

import anim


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
