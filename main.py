"""
Einstiegspunkt für das Jeopardy-Spiel.

Flow:
    Startscreen → (optional) Settings → Game → Scores

Der User entscheidet im Startscreen mit der Tastatur:
    ENTER  → Spiel direkt starten (Default-Fragenset, aktuelle Teams)
    S      → Settings öffnen (Teams + Fragensets konfigurieren)
    ESCAPE → Anwendung beenden

Jedes Modul exportiert eine `run()`-Funktion, die ein eigenes `tk.Tk()`-Fenster
erstellt, `mainloop()` aufruft und nach `destroy()` zurückkehrt.
"""

import sys

import resources as r
# Theme laden BEVOR die GUI-Module importieren, damit deren lokale
# Farb-Aliase bereits mit der gewählten Palette gebunden werden.
r.apply_theme(r.load_current_theme())

import scene
import studio_intro
import startscreen
import settings
import intro
import game
import scores


def main():
    # Default-Fragenset VOR dem Startscreen laden, damit der Startscreen es
    # anzeigen kann. Die Settings können ein anderes Set laden.
    r.ensure_default_questionset()
    r.load_question_set("ergo_default.json")

    # 1. Startscreen (Escape beendet sofort)
    choice = {"value": "quit"}
    start_app = scene.App()

    def choose(value):
        choice["value"] = value
        start_app.quit()

    start_app.run(startscreen.StartScene(start_app, on_start=lambda: choose("start"),
                                         on_settings=lambda: choose("settings"),
                                         on_quit=lambda: choose("quit")))
    if choice["value"] == "quit":
        sys.exit(0)

    # 2. Settings nur, wenn im Startscreen 'S' gedrückt wurde (Übergang bis Task 11)
    if choice["value"] == "settings":
        settings.run()

    # 3. Frisches Spiel: Punkte + verbleibende Fragen zurücksetzen
    r.reset_game_state()

    # 4. Die Show in einem Fenster: Studio-Intro → Jeopardy-Intro → Board → Ergebnisse
    app = scene.App()

    def show_board():
        app.show(game.BoardScene(app, on_done=show_scores))

    def show_scores():
        app.show(scores.ScoresScene(app, on_done=app.quit))

    def show_intro():
        # ohne Shutter: der letzte Punkt des Studio-Intros wird zum Gold-Streif
        app.show(intro.JeopardyIntroScene(app, on_done=show_board), transition=False)

    app.run(studio_intro.StudioIntroScene(app, on_done=show_intro))


if __name__ == "__main__":
    main()
