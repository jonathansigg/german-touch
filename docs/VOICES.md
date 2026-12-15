# Stimmen mit ElevenLabs erzeugen

Alle Zeilen mit Text, Sprechhinweis und Zeiten stehen in `scenes/<Szene>/lines.tsv`.

1. Pro Figur **eine feste Stimme** wählen und nie wechseln. Keine Stimme, die eine Originalfigur oder eine echte Person nachahmt.
2. Modell **Eleven v4** (oder v3). Den Sprechhinweis als kurzes Wort in eckigen Klammern vor den Satz setzen, zum Beispiel `[tired]`, `[warmly]`, `[curious]`, `[laughs softly]`. Die Klammern werden nicht vorgelesen.
3. Am besten alle Zeilen einer Figur **in einem Durchgang** erzeugen, mit `[speaking quickly]` vor und `[long pause]` nach jeder Zeile. Einzeln erzeugte kurze Sätze kommen viel zu langsam. `tools\split_takes.py` schneidet die Aufnahme in Zeilen.
4. **Eine Datei pro Zeile.** Dateiname = Nummer aus der ersten Spalte, zum Beispiel `04.mp3`, `08a.mp3`, `25b.wav`. Erlaubt sind WAV, FLAC, MP3, OGG und M4A.
5. Ablegen in `input/<Szene>/lines/`.
6. `python -I tools\assemble_lines.py scenes\<Szene>\scene.json` starten. Die Tabelle zeigt, welche Zeile fehlt oder zu lang ist. Bis 15 % Überlänge gleicht das Skript aus, darüber hinaus die Zeile neu erzeugen oder kürzen.

Keine Musik, keinen Hall und keine Geräusche dazugeben: Der Hall des Raums wird aus den eigenen Spieldateien berechnet.

## Nah am Original spielen

1. Das Original auf dem eigenen PC messen (`tools\match_takes.py`: Tonhöhe, Melodie, Lautstärke, Tempo, Klang).
2. Daraus den Sprechhinweis ableiten, zum Beispiel `[low voice, quietly]` oder `[high voice, rising tone, quick]`.
3. Alle Zeilen einer Figur vier- bis achtmal aufnehmen und als `LU1.mp3`, `LU2.mp3` ... in `input/<Szene>/raw/` legen.
4. `tools\pick_takes.py` schneidet, prüft den Text mit der lokalen Spracherkennung und behält pro Zeile die ähnlichste Aufnahme.

Kein Ton aus dem Spiel verlässt dabei den PC.
