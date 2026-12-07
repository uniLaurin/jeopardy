# Jeopardy Game

## Projektübersicht

Jeopardy-Quizspiel für Firmenevents (ursprünglich ERGO). Komplett in **reinem tkinter** gebaut (kein PyQt5, kein tkmacosx), damit es cross-platform auf Mac und Windows als Executable läuft. **Audio** läuft über `pygame.mixer` — optional, das Spiel funktioniert auch ohne.

## 📍 Aktueller Stand — Session 2026-12-07: Overhaul „TV-Studio“ (nach `master` gemergt)

> Branch `overhaul` per Fast-Forward nach `master` gemergt (lokal, **nicht gepusht**). Design: `docs/superpowers/specs/2026-12-07-overhaul-design.md`, Plan: `docs/superpowers/plans/2026-12-07-overhaul.md`, Mockups: `docs/superpowers/specs/2026-12-07-overhaul-mockups/`.

**Gemacht (Tasks 1–12 des Plans):**
- Alles läuft in **einem Fenster** (`scene.App`) mit Szenen statt einzelner `tk.Tk()`-Fenster pro Screen.
- Zeitbasierte Animations-Engine `anim.py` (Tweens, Easing, `blend()` auch für Tk-Farbnamen).
- Neuer Look „TV-Studio“: radialer Hintergrund, plastische Kacheln, Schattentext (`studio_draw.py`).
- 10 Themes mit Studio-Slots, Mini-Vorschau im DESIGN-Tab.
- Board neu (`game.py`): Flip ×1,7 langsamer (~2,4 s), Fragetext erst bei Vollbild, dann Timer-Audio; Punkte zählen hoch + Team-Abschnitt blinkt. Karten-Logik als reine State-Machine (`card_state.py`).
- Neues Studio-Intro „LAURIN PRESENTS“ + N-Monogramm mit Pixel-Glitch (`studio_intro.py`), nahtlos in das neue Jeopardy-Intro „Show-Ansage“ (`intro.py`).
- Finale (`scores.py`): alle Balken gleichzeitig, Krone + Pulse + Konfetti, **kein** Gold-Rahmen, Balkenhöhe so berechnet, dass Krone + Punkte nie in den Titel ragen.
- Startscreen + Settings als Szenen (Settings: gleiche Bedienung, neuer Look).
- Tests: `python3 -m pytest -q` → alles grün bis auf die 2 vorbestehenden Datenfehler (`test_categories_and_questions_match`, `test_each_category_has_enough_questions`). `test_settings_screen_constructable` ist jetzt grün. Automatischer End-to-End-Durchlauf (2 und 10 Teams, alle Themes, alle 35 Fragen) ohne Callback-Fehler.
- `bash build.sh` baut `dist/Jeopardy.app` + `dist/Jeopardy-macOS-arm64.zip`; neue Module sind im Bundle.

**Nach Laurins erstem Spieltest + Final-Review behoben:**
- Vollbild auf MacBook mit Notch: App misst die echte Fenstergröße (`scene.settle_size`) — vorher war der untere Rand (~33 px) abgeschnitten.
- Farbfeld-Hover in den Team-Karten warf `TclError` (leere Farbe).
- Taste während der Kartenöffnung: Karte springt auf Vollbild (vorher blieb sie klein stehen).
- Theme-Wechsel in den Settings behält ungespeicherte Fragenset-Eingaben + aktiven Tab (`settings._carry`).
- Große Teamnamen im Intro werden auf 0,9 × Breite gekürzt.
- Animationsloop läuft weiter, wenn ein Callback einen Fehler wirft (Fehler wird gemeldet).

**Bekannte Kleinigkeiten (bewusst offen):** Antwortseite ohne Schriftanpassung/`!`-Umbruch; Leertaste während der Öffnung stoppt den Timer nicht; Startscreen ohne Tastenboxen/Teamanzahl aus der Spec; Board-Canvas-Bindings bleiben nach Szenenwechsel; Fragensets mit weniger Fragen als Werten → IndexError (vorbestehend).

**⏭️ Offen:**
- **Manueller Spieltest am echten Bildschirm** (Laurin): `JEOPARDY_FPS=1 python3 main.py` — 2 und 10 Teams, alle Themes, `A`/Leertaste/Niemand, Taste während des Öffnens, Übergänge, FPS-Ausgabe notieren. **Settings-Layout wurde nicht visuell geprüft** (nur per Tests).
- Windows-Test (Flüssigkeit) — macht Laurin.
- `git push origin master` + Release-Tag (Laurin pusht selbst).
- `pip install pygame` im lokalen Python (miniforge), sonst kein Ton beim Start per `python3 main.py`.

## Architektur

**Flow (ein Fenster, Szenen):** `main.py` → `StartScene` → (optional) `SettingsScene` → `StudioIntroScene` → `JeopardyIntroScene` → `BoardScene` → `ScoresScene` → Ende

| Datei | Funktion |
|---|---|
| `main.py` | Einstiegspunkt: lädt Theme + Default-Set, baut **ein** `scene.App` und verdrahtet die Szenen per Callbacks. Theme-Wechsel → neue `SettingsScene` ohne Übergang |
| `scene.py` | `Scene` (Basis: `enter/exit/on_key`, `tween()`, `later()`, `track()`, eigenes Canvas-Tag, `widgets`-Liste) und `App` (Fenster + Canvas + Animator, `show(scene, transition=True)` mit Shutter-Übergang `SHUTTER_MS=150` pro Hälfte, `run()`, `quit()`) |
| `anim.py` | Zeitbasierte Tweens (`Animator`, ~60 fps über `root.after(16)`), Easing-Funktionen, `lerp`, `blend` (Hex, `#rgb` und Tk-Farbnamen). `advance()` für Tests. `JEOPARDY_FPS=1` gibt Frame-Intervalle aus |
| `studio_draw.py` | Zeichenhelfer: `radial_background`, `recolor_background`, `draw_tile`, `shadow_text`, `draw_theme_preview`, `StudioButton` (primary/secondary/tab) |
| `startscreen.py` | `StartScene`: Buchstaben fallen ein, Akzent-Linie, Name des Fragensets, pulsierender Hinweis |
| `settings.py` | `SettingsScene` mit 4 Tabs (TEAMS / FRAGENSET / DESIGN / START); Widgets direkt auf `app.root` über dem Canvas; Tab-Unterstreichung gleitet, Inhalt gleitet 12 px ein |
| `studio_intro.py` | `StudioIntroScene`: „LAURIN PRESENTS“ (clean) → N im Ring, Pixel-Raster 320×180 mit Glitch, Zoom, 1,5 Drehungen, Kollaps zu einem Punkt (~7,3 s, stumm, jede Taste überspringt) |
| `intro.py` | `JeopardyIntroScene` „Show-Ansage“: Gold-Streif → Studiolicht → Titel-Zoom → Tagline → Teams einzeln → Stats → „DRÜCKE ENTER ZUM START“. Intro-Audio startet mit dem Streif |
| `game.py` | `BoardScene`: Kategorien-Header (gemeinsame, automatisch schrumpfende Schrift), Kacheln mit Hover-Lift, Flip, Score-Leiste |
| `card_state.py` | Reine State-Machine für eine offene Karte (`question` / `answer_manual` / `answer_post_score`) → `Result(action, team, then_show_answer)` |
| `scores.py` | `ScoresScene` + reine Layout-Funktion `scores_layout(w, h, points)` |
| `resources.py` | Shared State, Font-Fallback, JSON Load/Save, Themes (Studio-Slots + abgeleitete Legacy-Slots), Tasten-Helper, `current_set_name` |
| `audio_player.py` | Wrapper um `pygame.mixer` — lazy init, graceful fallback |
| `build.sh` / `jeopardy.spec` | Build (venv + PyInstaller), s. u. |
| `assets/` | App-Icons |

**Shared State:** `resources.py` enthält module-level Variablen (`teams`, `team_points`, `categories`, `values`, `questions`, `answers`, `show_answers`, `to_be_switched_int`, `current_set_name`), die von allen Modulen gelesen/geschrieben werden.

### Szenen-System

- Eine Szene zeichnet alles mit ihrem Tag `scene.tag` auf `app.canvas`; echte Widgets (nur Settings) kommen in `self.widgets`. `exit()` bricht alle Tweens der Szene ab, löscht das Tag und zerstört die Widgets.
- Animationen immer über `self.tween(ms, on_update, easing, on_done, delay_ms)` bzw. `self.later(ms, fn)` — nie direkt `root.after`, damit beim Szenenwechsel nichts nachläuft.
- Tasten kommen zentral über `App` (`<KeyPress>` auf root) an `scene.on_key(event)`; während eines Übergangs werden Tasten ignoriert, ein weiteres `show()` wird eingereiht.
- Übergang: zwei Shutter-Rechtecke in `r.BG_EDGE` schließen/öffnen (Canvas hat kein Alpha). Studio-Intro → Jeopardy-Intro und Theme-Wechsel laufen mit `transition=False`.

### Theme-System

**10 Themes** in `r.THEMES`, Reihenfolge `r.THEME_ORDER`:

| Key | Label | Grundton / Akzent |
|---|---|---|
| `classic` | Classic Jeopardy | #060CE9 / #DBAB51 (Default) |
| `modern_dark` | Modern Dark | #0A0A1A / #00D4FF |
| `minimal_clean` | Minimal Clean | #1A1A2E / #FFAA00 |
| `emerald` | Emerald Luxury | #0D1B14 / #10B981 |
| `bordeaux` | Bordeaux Gala | #5a0f1e / #E3B860 |
| `royal` | Royal Purple | #33178a / #F2C14E |
| `ocean` | Ocean Teal | #065a70 / #FFD166 |
| `silver` | Midnight Silver | #1b2433 / #DDE3EC |
| `arcade` | Neon Arcade | #1a0440 / #FF3EA5 |
| `sunset` | Sunset Coral | #22184a / #FF7A59 |

- **Studio-Slots** (neu, von allen neuen Szenen benutzt): `BG_CENTER`, `BG_MID`, `BG_EDGE`, `TILE_TOP`, `TILE_BOTTOM`, `TILE_EDGE`, `ACCENT`, `CAT_BG`, `DIM`.
- **Legacy-Slots** (`BLUE`, `GOLD`, `DARK_BLUE`, `CARD_BG`, …) gibt es weiter; für die neuen Themes werden sie aus den Studio-Slots abgeleitet (`_derive_legacy_slots`).
- `apply_theme(name)` setzt beide Slot-Sätze als Modul-Globals; `load_current_theme()` / `save_current_theme(name)` → `theme.json` neben `questionsets/`.
- `settings.py` hat lokale Aliase (`GOLD`, `CARD_BG`, …) mit **Studio-Bedeutung** (GOLD→ACCENT, CARD_BG→DIM-Panel, DARK_BLUE→Eingabefeld, BORDER_BLUE→CAT_BG); `_rebind_colors()` läuft in `enter()`.
- DESIGN-Tab: 5×2 Karten, jede ein Canvas mit `draw_theme_preview` (Mini-Board, Score-Leiste, offene Frage), aktives Theme mit Akzent-Rahmen + Badge „AKTIV“. Klick sichert erst Teams/Fragen aus der UI, dann `apply_theme` + `save_current_theme` + `on_theme_change` (per `after_idle`).

### Board & Flip (`game.py`)

- Flip-Kette (Dauern × `FLIP_SLOW = 1.7`): Anheben (380) → Zusammenstauchen (170) → Rückseite mit Kategorie + Wert → Aufklappen (170) → Wachsen auf Vollbild (420) → Fragetext blendet ein (280) → **Timer-Audio startet**.
- Taste während des Öffnens: Animation springt von der aktuellen Geometrie aus weiter.
- Schließen: Text aus (140) → Karte fliegt zurück (400 × 1,7, ease-in-out). Nach der letzten Frage nach 1 s → Finale.
- Punkte: Score zählt hoch (`SCORE_COUNT_MS = 600`), Team-Abschnitt blinkt (`SCORE_FLASH_MS = 700`).
- Beantwortete Kacheln: `DIM` mit `CAT_BG`-Rand.

### Audio-System

**Modul `audio_player.py`** (Import-Alias: `audio`): lazy `pygame.mixer.init()`, ohne pygame werden alle Calls zu No-Ops. Dateien in `audio/`, aufgelöst über `r.resource_path("audio/<filename>")` (Dev + PyInstaller). API: `play_music(filename, loop=False)`, `stop_music()`, `is_playing()`, `play_sound(filename)`.

| Datei | Verwendung |
|---|---|
| `Jeopardy intro with host introduction.mp3` | Jeopardy-Intro, startet mit dem Gold-Streif (Studio-Intro ist stumm) |
| `30 Seconds To Answer Jeopardy Timer #challenge #timer #jeopardy.mp3` | Timer pro Frage, startet wenn der Fragetext eingeblendet ist |

`App.quit()` ruft `audio.stop_music()`; Enter/Escape im Intro stoppen das Intro-Audio.

### Karten-Tasten (`card_state.py`)

| State | Taste | Ergebnis |
|---|---|---|
| `question` | Leertaste | Timer-Audio stoppt, Frage bleibt |
| `question` | `A` (nur wenn `show_answers` und Antwort vorhanden) | Flip zur Antwortseite (`answer_manual`) |
| `question` | Team-Taste / Niemand | Punkte (bzw. keine), dann Antwort (`answer_post_score`, falls aktiv) oder zurück zum Board |
| `answer_manual` | Team-Taste / Niemand | Punkte → `answer_post_score` |
| `answer_manual` | sonstige Taste | zurück zur Frage |
| `answer_post_score` | beliebige Taste | Karte schließt |

Antwortseite: `ACCENT` als Hintergrund, `DIM` als Schrift; Footer „Beliebige Taste: zurück“ in `answer_manual`. Datenmodell: `r.questions[i][j]` / `r.answers[i][j]` Strings, `r.show_answers` bool.

### Intros

**Studio-Intro** (`studio_intro.py`, Sekunden): 0,4–3,1 „LAURIN“ + „PRESENTS“ (dünne Schrift, clean) · 3,3–3,7 N im Ring mit Glitch · 3,7–5,6 langsames Wachsen · 5,6–6,6 beschleunigter Zoom mit Glitch · 6,6–7,3 1,5 Drehungen + Kollaps zu einem Punkt · danach Jeopardy-Intro. Konstanten: `PIXEL_W, PIXEL_H = 320, 180`, `GLITCH = 1.0`, `TURNS = 1.5`. Das Monogramm wird pro Zeile als „Runs“ berechnet (ein Rechteck pro Run).

**Jeopardy-Intro** (`intro.py`, ms; `u` = Breite/100): 0 Gold-Streif + Audio · 900 Studiolicht aus Schwarz · 1200 „JEOPARDY“ zoomt ein · 2900 Tagline · 4400 Titel wandert nach oben · 5300 Teams einzeln groß, dann in die Teamreihe (`team_slot_ms(n)` = 600–1300 ms pro Team) · danach Stats (`KATEGORIEN`, `FRAGEN`, `MAX. PUNKTE`) und pulsierender Prompt. Ab 7 Teams zwei Reihen. Enter/KP_Enter/Escape beenden jederzeit, Escape setzt `intro.skipped`.

### Finale (`scores.py`)

`scores_layout(w, h, points)`: Basislinie 0,78 h, maximale Balkenhöhe = Platz zwischen Titel-Linie und Basislinie minus Platz für Krone + Punktzahl; Abstand 0,06 w (≤ 6 Teams) bzw. 0,02 w. Ab 300 ms wachsen alle Balken 2,5 s gleichzeitig, bei 3 s Krone + Pulse + 70 Konfetti für Gewinner (Gleichstand: alle; alle 0 Punkte: niemand), bei 4,2 s „ENTER ZUM BEENDEN“. Enter/Escape beendet die App.

### Viele Teams (7–10)

Settings: 5 Team-Karten pro Zeile, kompakte Tasten-Info. Board-Score-Leiste: kleinere Schrift, Namen gekürzt. Intro: zwei Teamreihen. Finale: kompakte Namen, engere Balken. `TEAM_PALETTE` hat 10 Farben (enthält Tk-Farbnamen wie `"green"` — deshalb versteht `anim.blend` auch Farbnamen).

### Mockups

`docs/superpowers/specs/2026-12-07-overhaul-mockups/` — HTML-Mockups des Overhauls (Board, Flip, Intros, Finale, Settings, Themes). `mockups/` enthält die alten Mockups.

**Fragensets:** JSON-Dateien in `questionsets/`. Format:
```json
{
  "name": "...",
  "values": [100,200,...],
  "show_answers": false,
  "categories": [
    {
      "name": "...",
      "questions": [
        {"q": "Frage?", "a": "Antwort"},
        {"q": "Frage ohne Antwort?", "a": ""},
        "Legacy-String wird beim ersten Speichern migriert"
      ]
    }
  ]
}
```

`show_answers` (optional, Default `false`) steuert, ob im Spiel die Antwort
nach Beantwortung gezeigt wird. Antworten sind pro Frage optional.

## Build

### Lokal (build.sh)

```bash
bash build.sh --install   # Erstmalig: venv + requirements.txt (pyinstaller + pygame) installieren + bauen
bash build.sh             # Danach: nur bauen (venv wird wiederverwendet)
# Mac: dist/Jeopardy.app | Windows: dist/Jeopardy/Jeopardy.exe
```

Das Script:
1. Erstellt/nutzt `.venv_build/`
2. Mit `--install`: installiert aus `requirements.txt` (oder Fallback: `pyinstaller pygame`)
3. Ohne `--install`: prüft ob pygame in venv vorhanden ist, installiert ggf. nach (Intro-Audio würde sonst fehlen)
4. Prüft alle Quelldateien (`main.py`, `startscreen.py`, `settings.py`, `game.py`, `scores.py`, `resources.py`, `intro.py`, `audio_player.py`, `anim.py`, `scene.py`, `studio_draw.py`, `card_state.py`, `studio_intro.py`) + Ordner `questionsets/` + `audio/`
5. Warnt wenn `audio/Jeopardy intro with host introduction.mp3` fehlt (Build läuft trotzdem weiter)
6. Ruft `pyinstaller jeopardy.spec --noconfirm` auf
7. macOS: ad-hoc signiert + ditto-ZIP

**`jeopardy.spec` bundelt:**
- `('questionsets', 'questionsets')` und `('audio', 'audio')` als Data-Ordner
- `collect_submodules('pygame')` → hiddenimports (damit PyInstaller alle pygame-Subpackages findet)
- `collect_dynamic_libs('pygame')` → binaries (SDL-Libs — sonst `silent fail` auf Ziel-Systemen)
- `try/except` um die Collect-Calls, damit der Spec auch ohne pygame im venv parsebar bleibt
- **App-Icon:** `assets/icon.ico` → `EXE(icon=...)` für Windows, `assets/icon.icns` → `BUNDLE(icon=...)` für macOS. Fehlt eine Datei, wird `None` verwendet (Default-Icon, Build läuft weiter).

### App-Icon (`assets/`)

- **`icon_source.png`** — Master-Bild, quadratisch, mind. 1024×1024, transparent. Single Source of Truth.
- **`icon.icns`** — macOS-Bundle mit allen Retina-Größen (16–1024). Wird via `iconutil -c icns` aus einem `iconset/`-Ordner mit 10 sips-Resizes gebaut.
- **`icon.ico`** — Windows-Multi-Res-Icon (16/24/32/48/64/128/256), gebaut via Pillow `Image.save(format="ICO", sizes=[...])`.
- **`regenerate_icons.sh`** — regeneriert beide Dateien aus `icon_source.png`. Braucht macOS-Bordmittel (`iconutil`, `sips`) für `.icns` und Pillow (`pip install Pillow`) für `.ico`. Aufruf: `bash assets/regenerate_icons.sh`.

Um das Icon zu ändern: einfach `icon_source.png` ersetzen und `bash assets/regenerate_icons.sh` laufen lassen, dann neu bauen.

**macOS Release:** Nach dem Build wird die `.app` ad-hoc signiert (`codesign -s -`) und per `ditto -c -k --sequesterRsrc --keepParent` zu `dist/Jeopardy-macOS-<arch>.zip` gepackt. Dieses ZIP ist das GitHub-Release-Asset. Da die App unsigniert ist (keine Apple Developer ID), muss der Nutzer einmalig `xattr -cr ~/Downloads/Jeopardy.app` im Terminal ausführen — Anleitung steht im README.

PyInstaller kann NICHT cross-compilen. Mac-Build auf Mac, Windows-Build auf Windows.

### GitHub Actions

`.github/workflows/build.yml` baut automatisch für Mac + Windows. **Trigger:** Tag-Push (`v*`).
Aktueller Versionsstand: zuletzt veröffentlicht **v10.1.0** (10-Teams-Feature); Overhaul ist auf `master` gemergt, noch nicht released.

**Drei-Job-Struktur** (seit 2026-05-06, mirror von `build.sh`):
- `build-macos` läuft auf `macos-15` (Apple Silicon; `macos-14` wurde von GitHub abgeschaltet, Stand 2026-12) → installiert `requirements.txt`, baut via `pyinstaller jeopardy.spec`, ad-hoc `codesign --force --deep -s -`, packt mit `ditto -c -k --sequesterRsrc --keepParent` → Artifact **`Jeopardy-macOS-arm64.zip`**.
- `build-windows` läuft auf `windows-latest` → `requirements.txt` + PyInstaller + `Compress-Archive` → Artifact **`Jeopardy-Windows.zip`**.
- `release` (ubuntu-latest, `permissions: contents: write`) lädt beide Artifacts und hängt sie via `softprops/action-gh-release@v2` mit `--generate-notes` an ein Release.

**Wichtig:** Der Workflow muss `pip install -r requirements.txt` machen (nicht nur pyinstaller) — sonst fehlt pygame und Audio failed silent. Ad-hoc-Codesign + ditto sind nicht optional, sonst ist die `.app` auf anderen Macs "beschädigt" oder Bundle-Metadaten fehlen.

**Release-Workflow für eine neue Version:**
```bash
git tag v10.1.1
git push origin v10.1.1
gh run watch                       # Build beobachten
gh release view v10.1.1 --web       # Release im Browser
```

**Lokales Asset an bestehendes Release anhängen** (z. B. wenn nur lokal gebaut wurde):
```bash
gh release upload <tag> dist/Jeopardy-macOS-arm64.zip --clobber
```

Achtung: Actions löst das Gatekeeper-Problem nicht (Runner hat keine Apple Developer ID). Nutzer müssen einmalig `xattr -cr ~/Downloads/Jeopardy.app` ausführen.

## Bekannte Probleme / TODOs

1. **Gatekeeper / kein echtes Codesigning** — Actions signiert nur ad-hoc; Nutzer müssen einmalig `xattr -cr ~/Downloads/Jeopardy.app` ausführen. Echtes Signing bräuchte Apple Developer Account (99€/Jahr) + Notarization.
2. **Settings-Layout** — `.place()` mit festen Pixelwerten; bei kleinen Bildschirmen (z. B. 1280×720) wird der FRAGENSET-Editor zu hoch (5 Werte × 80 px). Overhaul-Look der Settings nur per Tests geprüft, nicht visuell.
3. **Font "Arial Rounded MT Bold"** — Fallback auf "Arial" → "Helvetica" eingebaut, aber nicht auf einem System ohne den Font getestet
4. **Escape in den Settings** beendet die App (kein Zurück zum Startscreen)
5. **Kein Zurück im Spiel** — einmal gestartet gibt es keinen Abbruch außer Fenster schließen
6. **Keine UI-Lautstärke-Steuerung** — bewusste Design-Entscheidung
7. **Audio-Drift** — Intro-Audio (pygame) und Canvas-Animation laufen auf getrennten Uhren, kein garantierter Sync
8. **Performance auf schwachen Rechnern ungetestet** — Intros zeichnen ihre dynamischen Items pro Frame neu; mit `JEOPARDY_FPS=1` prüfen (v. a. Windows)
9. **FRAGENSET-Editor wird durch Antwort-Felder doppelt so hoch** — aktuell YAGNI

## Konventionen

- **Jede Ansicht ist eine `Scene`** (`scene.py`); kein eigenes `tk.Tk()` außer in `scene.App`. Neue Ansichten in `main.py` per Callback verdrahten.
- **Animationen nur über `self.tween()` / `self.later()`** der Szene (zeitbasiert, werden beim Szenenwechsel abgebrochen). Kein `root.after` in Szenen.
- **Kein Alpha auf dem Canvas:** Fades = Farbübergang mit `anim.blend(c1, c2, t)` (Item startet in Hintergrundfarbe). Verläufe = gestapelte Formen, Glow = gedimmte Kopien.
- **Farben über die Studio-Slots** (`r.BG_MID`, `r.ACCENT`, `r.TILE_TOP`, …) — nie hardcoded Hex außer theme-neutralem Schwarz/Weiß/Grau.
- Font immer über `r.FONT`.
- Layout der Settings: `.place()`; Szenen zeichnen relativ zur Fenstergröße (`app.w`, `app.h`).
- Tastenbelegung: `1`-`N` Teams, `N+1` Niemand; Team 10 = `0`, Niemand bei 9 Teams = `0`, bei 10 Teams = `ß` (Fallback `-`). Logik nur in `resources.py` (`team_key`, `nobody_key_label`, `key_to_team_index`, `is_nobody_key`).
- **Buttons in den Settings:** `sd.StudioButton` (`primary` = Akzent, `secondary` = Kachel, `tab`); `place(width, height)` passt die Zeichnung an.
- **Eingabefelder:** Akzent-Fokusrand via `_bind_focus_border`.
- **Neues Theme:** Eintrag mit allen Studio-Slots in `_STUDIO_COLORS` + Text in `_NEW_THEME_TEXT` + Key in `THEME_ORDER`; Legacy-Slots werden abgeleitet. Der DESIGN-Tab zeigt es automatisch (Grid ist auf 10 ausgelegt).
- **Neue Audio-Assets:** Datei in `audio/`, abspielen mit `audio.play_music("datei.mp3")`.
- **Tests:** `test_overhaul.py` für alle neuen Module; Szenen-Tests laufen mit `scene.App(fullscreen=False, size=...)`, `app.root.withdraw()` und `app.anim.advance(sekunden)`. Tests dürfen nicht in `theme.json` schreiben (`r._theme_config_path` per monkeypatch umbiegen).

## Git

- Remote: `git@github.com:uniLaurin/jeopardy.git`
- Branch: `master`
- `.gitignore`: `build/`, `dist/`, `__pycache__/`, `.idea/`, `.venv/`, `.venv_build/`, `.DS_Store`
