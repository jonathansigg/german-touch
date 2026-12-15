# Mitmachen

Danke, dass du helfen willst. *English is fine too: open an issue or a pull request in German or English.*

## Was hilft

- **Testen:** Szene spielen und melden, was nicht passt. Bitte angeben: Szene oder Stelle, was du gehört hast, was du erwartet hättest, Runner und Spielversion.
- **Texte:** holprige Sätze, falsche Anrede, Sinnfehler. Die Texte stehen in `scenes/<Szene>/lines.tsv`, `clips.tsv` und `subtitles.txt`.
- **Rollen:** Wenn ein Satz von der falschen Figur gesprochen wird, reicht ein kurzer Hinweis.
- **Code:** Werkzeuge in `tools/`, Mod in `dll/`. Vorher kurz ein Issue öffnen, wenn es eine grössere Änderung ist.

## Was nie ins Repo darf

- Spieldateien, Teile davon oder Ton aus dem Spiel (`.rpf`, `.awc`, Mitschnitte)
- der offizielle Text des Spiels, auch nicht als Vergleich in Issues oder Pull Requests
- erzeugte Stimmaufnahmen und fertige Patches (einzige Ausnahme: die Proben in `docs/samples/`, die der Maintainer pflegt)
- Zugangsschlüssel, Passwörter, persönliche Daten

## Stimmen

Nur Bibliotheksstimmen oder frei entworfene Stimmen. Keine geklonten Stimmen und keine, die eine echte Person oder eine Originalfigur nachahmt. Ton aus dem Spiel nicht bei fremden Diensten hochladen.

Welche Figur welche Stimme hat, steht in [docs/CAST.md](docs/CAST.md). Feste Stimmen ändert nur der Maintainer.

## Zeilen aufnehmen

### Was du brauchst

- **Ein eigenes, bezahltes ElevenLabs-Abo.** Nach der [ElevenLabs-Hilfe](https://elevenlabs.io/docs/help-center/legal/can-i-publish-the-content-i-generate-on-the-platform) enthalten alle bezahlten Pläne, also ab Starter, eine kommerzielle Lizenz, ausser für Beta-Dienste. Der Gratisplan enthält keine und verlangt beim Veröffentlichen einen Hinweis auf ElevenLabs im Titel. Entscheidend ist der Plan zum Zeitpunkt der Aufnahme. Dieses Projekt ist nicht kommerziell, wir nehmen trotzdem nur Aufnahmen aus bezahlten Plänen an, damit für alle dasselbe gilt. Die Lizenz von ElevenLabs betrifft nur die erzeugte Stimme, nicht die Rechte am Spiel.
- **Zugang zu den Stimmen.** Entworfene Stimmen lassen sich nicht per Link teilen. Der Maintainer muss sie dir freigeben oder kopieren: [docs/VOICES.md](docs/VOICES.md#stimmen-mit-anderen-teilen). Starter hat 10 Stimmplätze, Creator 30. Bitte keine ähnliche Stimme selbst nachbauen.
- **Deine eigene, legal gekaufte Kopie des Spiels** (Version siehe [README](README.md#voraussetzungen)). Wir geben keine Spieldateien weiter.
- **Python 3.9+ und ffmpeg** zum Schneiden und Prüfen, für den ganzen Bau auch die übrigen Programme aus [docs/PIPELINE.md](docs/PIPELINE.md).

Gib nie dein Passwort oder einen API-Schlüssel weiter, auch nicht an den Maintainer.

### Arbeit aufteilen

1. **Eine Szene übernehmen:** In den Issues nachsehen, ob sie frei ist. Dann ein Issue „Szene `ch01-cs01`: Aufnahme“ öffnen und schreiben, welche Figuren du übernimmst. Anfangen, sobald der Maintainer zugestimmt hat.
2. Eine Szene gehört immer nur einer Person. Grosse Szenen nach Figuren aufteilen, nie nach einzelnen Sätzen einer Figur.
3. Wenn du nicht weitermachst, kurz im Issue Bescheid geben, damit die Szene wieder frei ist.
4. Branch nach der Szene benennen, zum Beispiel `szene/ch01-cs01`. Dateien anderer Szenen nicht anfassen.

### Dateinamen

- ganze Durchgänge: Kürzel der Figur und Nummer, zum Beispiel `LU1.mp3`, `LU2.mp3`, in `input/<Szene>/raw/`
- fertige Zeilen: Nummer aus der ersten Spalte von `lines.tsv`, zum Beispiel `04.mp3`, in `input/<Szene>/lines/`

### Was du abgibst

- **Im Pull Request:** die deutschen Texte, also `lines.tsv` und `subtitles.txt` (bei einzelnen Sätzen im laufenden Spiel `clips.tsv`). Dazu in der Beschreibung: benutzte Stimmen, Modell und Einstellungen, was geprüft ist und was nicht.
- **Getrennt davon:** die Aufnahmen als ZIP mit den Dateinamen von oben. Sie kommen **nicht** ins Repo und nicht als Anhang in den Pull Request. Den Weg nennt der Maintainer im Issue, zum Beispiel einen Link zum Hochladen oder eine Release-Datei, die der Maintainer anlegt.
- **Gar nicht:** Ton aus dem Spiel, Originaltext, Ergebnisse der Spracherkennung vom Original.

Der Maintainer hört die Aufnahmen an, baut die Szene und entscheidet, was übernommen wird.

## Texte schreiben

- Der Satz muss in die Zeit passen. Lieber kürzen als schneller sprechen lassen (höchstens rund 15 % schneller).
- So schreiben, wie die Figur redet. Strassensprache darf Strassensprache bleiben.
- Spanische Sätze bleiben spanisch.
- Untertitel und gesprochener Text sind gleich.
- „Lucia“ wird mit stimmlosem S gesprochen („Lusia“).

## Pull Requests

1. Fork anlegen, eigenen Branch benutzen.
2. Nur eine Sache pro Pull Request.
3. Bei Änderungen an Werkzeugen oder Mod: `ch01-cs02` neu bauen und `dll\build.ps1 -Test` ausführen. Es darf kein `FAIL` erscheinen.
4. Kurz beschreiben, was geändert wurde und was geprüft ist. Auch sagen, was **nicht** geprüft ist.
5. Wurde KI benutzt, bitte dazuschreiben. Du bist für das Ergebnis verantwortlich.

Mit deinem Beitrag stimmst du zu, dass er unter der [GNU GPL v3.0](LICENSE) steht.
