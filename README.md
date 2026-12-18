# German Touch

Inoffizieller deutscher Fan-Dub für GTA VI auf PC-Runnern, gebaut auf [French Touch](https://github.com/frenchievi/french-touch). Ein kleiner Mod tauscht Sprache und Untertitel aus, während das Spiel die Dateien liest. **Auf der Festplatte wird keine Spieldatei verändert, und dieses Repo enthält keine Spieldateien, keinen Ton aus dem Spiel und keinen Originaltext.**

> **Stand 15.12.2026: in Arbeit.** Der Anfang der Geschichte ist zum grössten Teil deutsch. Es gibt noch keinen Download.

> **KI-Hinweis:** Alle deutschen Stimmen sind **künstlich erzeugt** (ElevenLabs). Kein Mensch hat diese Sätze eingesprochen, und keine Stimme soll eine Originalsprecherin, einen Originalsprecher oder eine andere echte Person nachahmen. Auch die Übersetzung und ein grosser Teil des Codes sind mit KI-Hilfe (Claude) entstanden. Fehler in Text, Betonung und Rollenzuordnung sind möglich.

*English: unofficial German fan dub, a fork of French Touch, work in progress. All voices are AI generated and none is meant to imitate a real person. The technical documentation in [`docs/`](docs/) is in English.*

## Was der Mod kann

- **Zwischensequenzen** auf Deutsch, passend zu Bild, Musik und Geräuschen. Der Hall des Raums wird für die deutsche Stimme neu berechnet.
- **Dialoge im laufenden Spiel** auf Deutsch, jeder Satz einzeln ersetzt.
- **Deutsche Untertitel**, die zum gesprochenen deutschen Text passen.
- **Spanisch bleibt Spanisch**, wo Figuren im Original Spanisch sprechen.
- **Nichts wird überschrieben:** Mod-Ordner löschen, und das Spiel ist wieder im Original.

Was er nicht kann: Die Lippenbewegungen bleiben englisch. Radio, Fernseher und Passanten sind unverändert.

## Wie viel ist übersetzt?

| Bereich | Deutsch vertont |
|---|---|
| Anfang der Geschichte (Café bis Ende des Gesprächs mit Stefanie) | **rund 80 %** der Textzeilen (607 von 759) |
| Ganzes Spiel | **deutlich unter 1 %** |

Gezählt sind Untertitel-Einträge mit gesprochenen Wörtern im ersten Textabschnitt des Spiels. Es fehlen vor allem einige Polizeirufe, kurze Laute und Texte, zu denen im Spiel keine Aufnahme gefunden wurde.

| Szene | Inhalt | Stand |
|---|---|---|
| `ch01-cs00` | Rückblende im Café | vertont, frühere Fassung im Spiel gehört |
| `ch01-m00` | Gefängnis: Gang, Halle, Mithäftlinge, Wilson (361 Sätze) | vertont, grösstenteils noch nicht im Spiel geprüft |
| `ch01-cs02` | Gespräch mit Stefanie, Teil 1, und Aufbruch zum Überfall | vertont, frühere Fassung im Spiel gehört, Aufbruch neu |
| `ch01-cs03` | Festnahme, Krankenwagen, Gespräch mit Stefanie, Teil 2 | vertont, noch nicht im Spiel geprüft |
| `ch01-m03` | Überfall im Laden und Flucht (211 Sätze) | vertont, noch nicht im Spiel geprüft |
| `ch01-cs01` | Jason und Lucia lernen sich kennen, Anruf aus dem Gefängnis | vertont, noch nicht im Spiel geprüft |
| `ch01-cs04` bis `ch01-cs04j`, `ch01-cs05` | Gespräch während der Flucht (mit zehn Anfängen je nach Fluchtweg), Festnahme im Laden | vertont, noch nicht im Spiel geprüft |
| `ch01-m01`, `ch01-m02` | Bootsfahrt mit Cal und Donnie, Jason holt die Waffe | vertont, noch nicht im Spiel geprüft |

## Voraussetzungen

- die **eigene Kopie** des Spiels, Xbox Series **v1.0.2.1**, Spielsprache Deutsch (nur gelesen, nie verändert)
- ein PC-Runner, der Mods lädt (getestet mit LarpCity)
- kein anderer Dub-Mod gleichzeitig: German Touch und French Touch müssen einzeln benutzt werden

## Menü zum Ein- und Ausschalten

Läuft der Mod im Runner mit VISE (Skripterweiterung, Menü mit F4 oder Einfg), legt `installer/install.sh` das Skript `vise/german_touch.luau` nach `bin/scripts/` (nur unter Linux, wenn der Ordner existiert). Im Menü gibt es dann die Seite „German Touch“ mit dem Schalter „German dub active“. Aus: Der Mod verhält sich wie nicht installiert, ohne Neustart des Spiels. Die DLL prüft die Einstellung etwa einmal pro Sekunde (`bin/scripts/.data/german_touch.json`). Schon geladener Ton und schon angezeigte oder vom Spiel gemerkte Untertitel bleiben, bis das Spiel sie neu lädt; die nächste Szene folgt dem Schalter.

Die Aktion „Dialect“ darunter wechselt zwischen „Hochdeutsch“ (Standard) und „Mundart (Swiss German)“. Mundart-Dateien enden auf `-gsw.ftp` bzw. `-gsw.ftt` und liegen neben den übrigen Dateien in `mods/german-touch/`; wo eine Szene keine hat, bleibt es Hochdeutsch. Es gilt dieselbe Grenze wie beim Schalter: Neu geladener Ton und neu abgefragte Texte folgen der Einstellung, bereits Geladenes erst beim nächsten Laden. Die DLL schreibt „dialect: mundart“ bzw. „dialect: hochdeutsch“ ins Log.

## Selbst bauen

Nötig sind Python 3.9+, ffmpeg, libopus, Demucs und für die DLL MinGW-w64. Einzelheiten in [docs/PIPELINE.md](docs/PIPELINE.md).

```powershell
python -I tools\assemble_lines.py scenes\ch01-cs02\scene.json
python -I tools\build_scene.py scenes\ch01-cs02\scene.json --game "<Spielordner>\game"
python -I tools\replace_clips.py scenes\ch01-m00\clips.tsv input\ch01-m00\takes --game "<Spielordner>\game"
powershell -ExecutionPolicy Bypass -File dll\build.ps1 -Test
```

Die Stimmaufnahmen der Szenen liegen nicht im Repo, nur kurze Proben. Wer bauen will, erzeugt sie nach [docs/VOICES.md](docs/VOICES.md) selbst.

## Stimmen anhören

Kurze Proben mit eigens geschriebenen Testsätzen (ruhig, wütend, leise und traurig), künstlich erzeugt mit ElevenLabs. Sie enthalten keinen Text und keinen Ton aus dem Spiel. Es sind die einzigen Aufnahmen in diesem Repo.

| Figur | Probe |
|---|---|
| Lucia | [lucia.mp3](docs/samples/lucia.mp3) |
| Stefanie | [stefanie.mp3](docs/samples/stefanie.mp3) |
| Wilson | [wilson.mp3](docs/samples/wilson.mp3) |
| Jason | [jason.mp3](docs/samples/jason.mp3) |
| Yolanda | [yolanda.mp3](docs/samples/yolanda.mp3) |
| Kellnerin im Café | [merle.mp3](docs/samples/merle.mp3) |

Alle Stimmen: [docs/CAST.md](docs/CAST.md). Texte der Proben: [docs/samples/TESTDIALOGE.md](docs/samples/TESTDIALOGE.md). Ein Video folgt.

## Regeln für die Stimmen

- nur Stimmen aus der Bibliothek oder frei entworfene Stimmen
- keine Nachahmung der Originalsprecher, ihrer Figuren oder bekannter Synchronsprecher
- kein Ton aus dem Spiel wird irgendwohin hochgeladen; der Vergleich mit dem Original läuft nur auf dem eigenen PC

## Mitmachen

Fehler melden, Texte verbessern, Szenen testen: siehe [CONTRIBUTING.md](CONTRIBUTING.md). Hinweise für KI-Assistenten stehen in [AGENTS.md](AGENTS.md) und [CLAUDE.md](CLAUDE.md).

## Lizenz und Dank

Der Code steht wie das Original unter der [GNU GPL v3.0](LICENSE). French Touch, Copyright (C) 2026 Frenchie. Änderungen gegenüber dem Original: deutsche Szenen, Platzierung einzelner Sprachdateien (`tools/assemble_lines.py`), Ersetzen einzelner Sätze im laufenden Spiel (`tools/replace_clips.py`), Auswahl der Aufnahmen nach Ähnlichkeit zum Original (`tools/match_takes.py`, `tools/pick_takes.py`), Umbenennung, französische Inhalte entfernt. Weitere Angaben in [CREDITS.md](CREDITS.md).

Inoffizielles Fan-Projekt, weder verbunden mit noch unterstützt von Rockstar Games oder Take-Two Interactive. Die Rechte am Spiel, an den Figuren und am Originaldialog liegen bei ihren Inhabern.
