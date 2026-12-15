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
- erzeugte Stimmaufnahmen und fertige Patches
- Zugangsschlüssel, Passwörter, persönliche Daten

## Stimmen

Nur Bibliotheksstimmen oder frei entworfene Stimmen. Keine geklonten Stimmen und keine, die eine echte Person oder eine Originalfigur nachahmt. Ton aus dem Spiel nicht bei fremden Diensten hochladen.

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
