# Overhaul: Look & flüssige Animationen — Design

Stand: 2026-12-07 · Status: Entwurf zur Freigabe durch Laurin

## Intent / Warum

Das Spiel wirkt „unpoliert, wie von einem Anfänger programmiert“ (Laurin). Es wird auf Firmenevents vor Publikum gespielt. Ziel: ein Spiel, das **wie eine TV-Show aussieht** und dessen Animationen **auf jedem Rechner flüssig und gleich schnell** laufen. Spiellogik und Bedienung bleiben, wie sie sind.

Ursachen des aktuellen Eindrucks (aus dem Code):
- Animationen laufen in festen Pixel-Schritten pro `after(10)`-Tick statt über eine Dauer → Tempo hängt von Rechner/Bildschirm ab, kein Easing.
- Karten-Flip ändert die Größe eines `tk.Label` per `place()` → Text bricht jeden Frame neu um (zittert), `winfo_*`-Abfragen pro Frame.
- Jeder Screen ist ein eigenes `tk.Tk()` → beim Wechsel blitzt der Desktop auf.
- Startscreen blinkt hart, Scores wachsen linear mit 25 fps und punktabhängiger Dauer (bis 8 s).

## Ziele

1. Einheitlicher **„TV-Studio“-Look** auf allen Screens (alle Themes).
2. Alle Animationen **zeitbasiert** (feste Dauer + Easing, ~60 fps Ziel), auf jedem Rechner gleich.
3. **Ein Fenster** für die gesamte App, Szenenwechsel ohne Aufblitzen.
4. Neues **Studio-Intro** („LAURIN PRESENTS“ + N-Monogramm) und neues **Jeopardy-Intro** („Show-Ansage“), nahtlos hintereinander.
5. Neues **Finale** (Scores), **neuer Karten-Flip**, **10 Themes** mit Live-Vorschau im DESIGN-Tab.

## Nicht-Ziele

- Keine Änderung der Bedienlogik der Settings (gleiche Tabs, gleiche Felder, gleicher Ablauf) — nur Aussehen.
- Keine Änderung der Spielregeln, Tastenbelegung, Fragenset-Formate oder `theme.json`-Persistenz.
- Keine Video-Wiedergabe, keine neuen Laufzeit-Abhängigkeiten (kein Pillow/OpenCV in der App).
- Keine frei konfigurierbaren Animationen im UI (Werte sind Konstanten im Code).

## Anti-Ziele (wäre ein Fehlschlag, auch wenn es „funktioniert“)

- Animationen, die auf einem langsameren Windows-Laptop sichtbar ruckeln oder länger dauern als auf dem Mac.
- Text, der während einer Animation zittert/umbricht.
- Balken/Krone, die in Überschriften ragen; Layout, das bei 2 oder 10 Teams bricht.
- Ein Intro, das sich nicht überspringen lässt.
- Ein Build (PyInstaller, Mac + Windows), der wegen neuer Abhängigkeiten größer/fragiler wird.

## Constraints

- Reines **tkinter** (Canvas + Standard-Widgets), `pygame.mixer` nur für Audio (optional, wie bisher).
- Cross-platform Mac (Apple Silicon) + Windows via PyInstaller/GitHub Actions — unverändert.
- Canvas-Grenzen: keine echte Transparenz, kein Blur. Fades = Farbinterpolation (`_blend`), Glow = gestaffelte, gedimmte Formen dahinter, Verläufe = gestapelte Linien/Ovale.
- Bis zu 10 Teams, Tasten-Helper in `resources.py` (`team_key`, `key_to_team_index`, `is_nobody_key`, …) bleiben die einzige Quelle für Tastenlogik.
- Projektkonventionen bleiben: Farben nur über `resources.py`, `r.FONT`, `.place()` für Widgets in Settings.

## Approaches (betrachtet)

| | Ansatz | Trade-off |
|---|---|---|
| 1 | Screen für Screen umbauen, Mehr-Fenster-Struktur bleibt | Weniger Umbau, schneller spielbar — aber Desktop blitzt bei Wechseln weiter auf; der nahtlose Übergang Studio-Intro → Jeopardy-Intro ist so nicht sauber machbar. |
| **2** | **Ein Fenster mit Szenen + gemeinsame Animations-Engine** | Größerer Umbau von `main.py`/Flow — dafür nahtlose Überblendungen, einheitliche Basis für alle Effekte. **Gewählt von Laurin.** |
| 3 | Andere Technik (pygame-Rendering oder Web-App) | Verworfen: bricht „reines tkinter + Executable“, Settings mit Texteingabe müssten komplett neu gebaut werden. |

## Entscheidungen (von Laurin getroffen)

### Look: „TV-Studio“ (Mockup `board-style.html`, Variante A)
- Hintergrund: radialer Verlauf, hell in der Mitte, dunkel am Rand.
- Kacheln plastisch: Verlauf oben hell → unten dunkel, heller Innen-Lichtrand oben, dunkle Kante unten, Schlagschatten nach unten.
- Werte in Akzentfarbe mit schwarzem Schlagschatten.
- Kategorie-Köpfe: eigene Fläche mit Akzent-Unterkante.
- Hover: Kachel hebt sich leicht (≈3 px) und bekommt Akzent-Rand.
- Beantwortete Felder: dunkel, leer (nur feiner Rand).

### Frage öffnen: Variante 2, „deutlich langsamer“ (Mockup `card-flip-v2.html`, Faktor 1,7 ≈ 2,4 s)
Ablauf (Zeiten = Mockup-Werte × 1,7):
1. Karte hebt sich mit Schatten aus dem Board und fliegt in die Mitte auf ~42 % Bildschirmgröße (380 ms × 1,7, ease-out).
2. Dreht sich dort um (horizontal stauchen 170 ms × 1,7 ease-in → Rückseite → aufziehen 170 ms × 1,7 ease-out). **Rückseite zeigt nur Kategorie + Punkte.**
3. Wächst auf Vollbild (420 ms × 1,7, ease-out).
4. **Erst jetzt** blendet der Fragetext ein (280 ms × 1,7) — danach startet der 30-s-Timer-Sound.

Frage schließen: Text blendet aus, Karte fliegt zurück auf ihren Platz (400 ms × 1,7, ease-in-out), Platz wird „beantwortet“-dunkel.

### Studio-Intro (Mockup `full-intro.html`, Studio-Teil)
1. 0,4 s schwarz.
2. **„LAURIN“** blendet clean ein (dünne Schrift, weite Laufweite, Buchstaben rücken leicht zusammen, ~1 s), **„PRESENTS“** folgt klein darunter; beides blendet nach ~2,5 s sanft aus. Kein Glitch, keine Pixel.
3. **N im Ring** glitcht rein (Pixel-Look, weiß glühend), wächst langsam (~1,9 s) mit gelegentlichem kurzem Glitch, zoomt beschleunigt heran mit stärkerem Glitch (~1 s), **dreht sich und kollabiert** zum Punkt (~0,7 s, Drehung beschleunigt).
4. Der Punkt wird direkt zum Gold-Lichtstreif des Jeopardy-Intros.
- Parameter: Pixel-Auflösung 320×180 (logisch, auf Bildschirm hochskaliert), Glitch-Stärke 1×, 1,5 Umdrehungen.
- Name „LAURIN“, Unterzeile „PRESENTS“, Buchstabe „N“ — als Konstanten.
- Jede Taste überspringt.

### Jeopardy-Intro: Variante C „Show-Ansage“ (Mockup `full-intro.html`, zweiter Teil)
1. Gold-Lichtstreif reißt aus der Mitte horizontal auf, Studiolicht geht an.
2. „JEOPARDY“ zoomt sanft ein (Skalierung + Laufweite), Tagline „DAS QUIZ-SPIEL FÜR TEAMS“ ein/aus, Titel wandert nach oben.
3. Jedes Team fährt groß in Teamfarbe von rechts ein, steht kurz, schrumpft in die Teamreihe unten. Zeit pro Team `max(0,6 s, min(1,3 s, 5,2 s / n_teams))`.
4. Stats zählen hoch (Kategorien / Fragen / Max. Punkte, dynamisch wie bisher), „DRÜCKE ENTER ZUM START“ pulsiert weich.
- Enter/Escape überspringt jederzeit (wie bisher). Intro-Audio läuft parallel (wie bisher).

### Ablauf (Flow B)
`Startscreen → (optional Settings) → [Start] → Studio-Intro → Jeopardy-Intro → Board → Scores`
Startscreen und Settings sind Vorbereitung für den Spielleiter; nach „Start“ läuft die Eröffnung am Stück.

### Startscreen (Mockup `settings.html`, Teil 1)
Studio-Hintergrund, großer Titel + Gold-Linie, weich pulsierender Hinweis `[ENTER] START · [S] SETTINGS` (Tasten als Rahmen-Kästchen), unten kleine Info-Zeile (Fragenset · Teamanzahl · ESC beendet). Typewriter entfällt.

### Settings (Mockup `settings.html`, Teil 2) — nur Look
- Tabs als Studio-Kacheln; Gold-Unterstreichung gleitet zum aktiven Tab; Inhalt blendet weich um.
- Panels halbtransparent wirkend (dunkle Fläche + feiner Rand), Eingabefelder „eingelassen“ mit Gold-Fokusrand.
- Primär-Button gold, plastisch; Sekundär-Button als blaue Kachel mit Akzent-Text; Hover hebt an.
- TEAMS: Karten mit Farbstreifen links und „TEAM n · TASTE x“; Tastenübersicht unten.
- FRAGENSET: gleiche Aufteilung; Antwortfelder kleiner und grau abgesetzt.
- START: kompakte Zusammenfassung + großer Startknopf.

### Themes: alle 10 (Mockup `themes-v2.html`)
Bestehend: Classic, Modern Dark, Minimal Clean, Emerald. Neu: Bordeaux Gala, Royal Purple, Ocean Teal, Midnight Silver, Neon Arcade, Sunset Coral. Farbwerte exakt wie im Mockup (Slots `bgC, bgM, bgE, tT, tB, edge, acc, cat, dim`, siehe Skript in `themes-v2.html`). **DESIGN-Tab** zeigt pro Theme dieselbe Mini-Vorschau (Mini-Board, Score-Leiste, offene Frage), 5 × 2 Karten, aktives Theme markiert.

### Finale: Variante A ohne Gold-Rand (Mockup `scores-v3.html`)
- Balken = Kacheln mit Teamfarben-Streifen oben; alle wachsen gleichzeitig in 2,5 s (ease-out), Punkte zählen mit.
- Danach Gewinner: Krone fällt ein (Bounce), kurzes Aufpulsen, Konfetti. **Kein** Gold-Rahmen.
- Max. Balkenhöhe = Basislinie − (Titel-Unterkante + Abstand) − (Platz für Krone + Punktzahl). Gleichstand: mehrere Gewinner; 0 Punkte überall: kein Gewinner.
- Footer „ENTER ZUM BEENDEN“.

## Vom Builder vorgeschlagen und so übernommen (Claudes Calls)

- **Zeitbasierte Animations-Engine**: ein zentraler Tween-Helper (Dauer, Easing, Callback pro Frame mit Fortschritt 0..1, Abbruch), getaktet über einen gemeinsamen ~16-ms-Loop, der Fortschritt aus `time.perf_counter()` berechnet (Frames dürfen ausfallen, Tempo bleibt).
- **Szenenwechsel**: kurze Überblendung über ein Farb-Overlay (Canvas kann kein Alpha → Überblendung über Schwarz/Theme-Dunkel, ~300 ms).
- **Antwort-Seite (Taste A)** nutzt dieselbe Dreh-Bewegung wie der Flip (in der Vollbild-Ansicht stauchen → Gold-Seite → aufziehen).
- **Punktvergabe auf dem Board**: Punktzahl in der Score-Leiste zählt hoch, Team-Abschnitt leuchtet kurz in Teamfarbe auf.
- **Startscreen-Puls und Prompt-Puls** als weiche Farbinterpolation (Sinus), kein An/Aus.
- **Glow** (Studio-Intro, Konfetti-freie Effekte) über 2–3 gestaffelte, abgedunkelte Kopien hinter der Form.
- **Theme-Slots**: Jedes Theme bekommt zusätzlich die Studio-Slots aus `themes-v2.html` (`bgC, bgM, bgE, tT, tB, edge, acc, cat, dim`). Die alten Slots (`BLUE`, `GOLD`, `DARK_BLUE`, …) bleiben für die Settings-Widgets erhalten; für die 6 neuen Themes werden sie aus den Studio-Farben abgeleitet (`BLUE≈bgM`, `GOLD=acc`, `DARK_BLUE≈dim`, `CARD_BG≈tB`, …). Theme-Keys der bestehenden 4 bleiben gleich (`theme.json` bleibt kompatibel).
- **Audio**: Studio-Intro ist stumm; das bestehende Intro-Audio startet mit dem Gold-Streif (Beginn Jeopardy-Intro). Timer-Audio unverändert (startet, wenn der Fragetext eingeblendet ist).
- **Überspringen**: Beliebige Taste im Studio-Intro springt zum Jeopardy-Intro; dort wie bisher Enter/Escape → Board.
- **Schrift „LAURIN PRESENTS“**: dünner Schnitt, falls verfügbar (z. B. „Helvetica Neue“ Light auf Mac), sonst Fallback auf `r.FONT` normal. Nicht fett.
- **Nach dem Finale**: Enter beendet die App wie bisher (kein Zurück zum Startscreen — nicht Teil dieses Overhauls).
- **Fenster**: immer Vollbild wie bisher; Escape-Verhalten pro Szene wie bisher.

## Was dem Builder überlassen ist

- Modul-/Klassenaufteilung für Szenen-Manager und Engine (Vorgabe: Szenen haben `enter()`, `exit()`, Key-Handling; Engine ist unabhängig von Szenen testbar).
- Konkrete Canvas-Technik für Verläufe/Pixel-Rendering, solange Performance-Ziel (flüssig auf Windows-Laptop mit 1080p) erreicht wird.
- Wie die Settings-Widgets in das Ein-Fenster-Modell eingebettet werden (Frame über/unter Canvas).
- Etappen-Reihenfolge im Plan; Vorschlag: (1) Fenster + Engine + Szenen-Gerüst, (2) Board + Flip + Punktvergabe, (3) Studio- + Jeopardy-Intro, (4) Scores + Startscreen, (5) Settings + Themes. Nach jeder Etappe ist das Spiel spielbar.
- Tests: logische Tests (Ressourcen, Tasten-Helper, Fragenset-Laden, `_parse_values`) bleiben; Tests, die an Interna der alten GUI-Implementierung hängen (`inspect.getsource`, Mehr-Fenster-Flags), werden durch Tests der neuen Engine (Easing, Tween-Fortschritt) und Szenen-Logik ersetzt.

## Referenzen

- Mockups (Fragmente, im Brainstorm-Server gerendert): `docs/superpowers/specs/2026-12-07-overhaul-mockups/`
  - `board-style.html` — Look (Variante A)
  - `card-flip-v2.html` — Flip (Variante 2, Button „deutlich langsamer“)
  - `full-intro.html` — Studio-Intro + Jeopardy-Intro C
  - `scores-v3.html` — Finale
  - `settings.html` — Startscreen + Settings
  - `themes-v2.html` — 10 Themes inkl. Farbwerte
