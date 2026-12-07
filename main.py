"""
Einstiegspunkt für das Jeopardy-Spiel.

Alles läuft in EINEM Fenster (`scene.App`); jede Ansicht ist eine Szene:

    Startscreen → (optional) Settings → Studio-Intro → Jeopardy-Intro
               → Board → Ergebnisse → Ende

Im Startscreen:
    ENTER  → Show starten (Default-Fragenset, aktuelle Teams)
    S      → Settings öffnen (Teams, Fragensets, Design)
    ESCAPE → Anwendung beenden

Ein Theme-Wechsel in den Settings baut die Settings-Szene ohne Übergang neu auf.
"""

import resources as r
# Theme laden BEVOR die GUI-Module importieren (settings bindet beim Import
# seine Farb-Aliase; _rebind_colors() frischt sie in enter() ohnehin auf).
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

    app = scene.App()

    def show_start():
        return startscreen.StartScene(app, on_start=start_show, on_settings=show_settings,
                                      on_quit=app.quit)

    def show_settings(transition=True):
        app.show(settings.SettingsScene(app, on_start=start_show, on_quit=app.quit,
                                        on_theme_change=lambda: show_settings(False)),
                 transition=transition)

    def start_show():
        # Frisches Spiel: Punkte + verbleibende Fragen zurücksetzen
        r.reset_game_state()
        app.show(studio_intro.StudioIntroScene(app, on_done=show_intro))

    def show_intro():
        # ohne Shutter: der letzte Punkt des Studio-Intros wird zum Gold-Streif
        app.show(intro.JeopardyIntroScene(app, on_done=show_board), transition=False)

    def show_board():
        app.show(game.BoardScene(app, on_done=show_scores))

    def show_scores():
        app.show(scores.ScoresScene(app, on_done=app.quit))

    app.run(show_start())


if __name__ == "__main__":
    main()
