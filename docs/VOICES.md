# Stimmen mit ElevenLabs erzeugen

Alle Zeilen mit Text, Sprechhinweis und Zeiten stehen in `scenes/<Szene>/lines.tsv`. Welche Figur welche Stimme hat und welche Einstellungen gelten, steht in [CAST.md](CAST.md).

1. Pro Figur die Stimme aus [CAST.md](CAST.md) nehmen und nicht wechseln. Feste Stimmen ändert nur der Maintainer. Keine Stimme, die eine Originalfigur oder eine echte Person nachahmt.
2. Modell **Eleven v4**, Sprache Deutsch, Stability 0.3 bis 0.35. Den Sprechhinweis als kurzes Wort in eckigen Klammern vor den Satz setzen, zum Beispiel `[tired]`, `[warmly]`, `[curious]`, `[laughs softly]`. Die Klammern werden nicht vorgelesen.
3. Alle Zeilen einer Figur **in einem Durchgang** erzeugen, mit `[long pause]` zwischen den Zeilen und nur einer Figur pro Prompt. Einzeln erzeugte kurze Sätze kommen viel zu langsam. Ist eine Zeile zu lang, den Text kürzen statt schneller sprechen lassen. `tools\split_takes.py` schneidet die Aufnahme in Zeilen.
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

## Stimmen mit anderen teilen

Stand der ElevenLabs-Hilfe: 15.12.2026. Die Voice-ID allein gibt keinen Zugriff auf eine entworfene Stimme.

| Art der Stimme | Link für alle | Stimmenbibliothek | Im selben Workspace |
|---|---|---|---|
| **Entworfen** (alle „GT …“) | nein | nein | ja |
| **Bibliothek** (Merle, Hannah) | nicht nötig | schon dort | ja |

Quelle: [How do I share a voice?](https://elevenlabs.io/docs/help-center/product/voices/my-voices/how-do-i-share-a-voice) und [Who has access to my voices?](https://elevenlabs.io/docs/help-center/product/voices/my-voices/who-has-access-to-my-voices). Teilen per Link und Veröffentlichen gehen nur mit professionell geklonten Stimmen, und solche benutzen wir nicht. Eine E-Mail-Freigabe an fremde Konten gibt es für entworfene Stimmen nicht: Die Person muss Mitglied im Workspace sein.

### Bibliotheksstimmen

In ElevenLabs **Voices → Explore** öffnen, die Voice-ID aus CAST.md suchen und auf **+** klicken. Die Stimme belegt keinen eigenen Stimmplatz. Über die API geht das nur mit einem bezahlten Plan ([Voice Library](https://elevenlabs.io/docs/eleven-creative/voices/voice-library)). Zieht die Person hinter der Stimme sie zurück, fällt sie je nach Kündigungsfrist weg.

### Entworfene Stimmen, Weg A: in das Konto der mitmachenden Person kopieren

Vorteil: Jede Person bezahlt ihre eigenen Credits und sieht den Workspace des Maintainers nicht. ElevenLabs beschreibt das Kopieren zwischen Workspaces in [Workspaces](https://elevenlabs.io/docs/overview/administration/workspaces/overview). **Wir haben diesen Weg noch nicht ausprobiert.**

Wer mitmacht:

1. Profilbild → **Workspace settings** → **Members**: den Maintainer mit einem **Basic Seat** in den eigenen Workspace einladen. Die Adresse privat absprechen, nie in ein Issue schreiben.
2. Nach dem Kopieren in **My Voices** prüfen, ob die Stimme da ist, und einen [Testdialog](samples/TESTDIALOGE.md) erzeugen.
3. Über **More actions → Copy voice ID** nachsehen, ob die ID noch dieselbe ist. Ist sie neu, gilt im eigenen Konto die neue. In CAST.md bleibt die ID des Maintainers stehen.
4. Den Maintainer wieder aus dem Workspace entfernen. Solange er Mitglied ist, könnte er dort Credits verbrauchen.

Maintainer:

1. Einladung annehmen. Die eigenen Stimmen bleiben dabei im eigenen Workspace.
2. Im eigenen Workspace die Seite [Workspace resources](https://elevenlabs.io/app/workspace/resources) öffnen.
3. Neben der Stimme auf **Copy Resource to Another Workspace** klicken und den Workspace der anderen Person wählen. Nur die Stimmen kopieren, die für die Szene nötig sind, **nicht** alles auf einmal.

Das Kopieren lässt sich nicht zurückholen wie eine Freigabe: Die Kopie liegt danach im anderen Konto.

### Entworfene Stimmen, Weg B: in den Workspace des Maintainers einladen

Maintainer:

1. Profilbild → **Workspace settings** → **Members**: die Person mit einem **Basic Seat** einladen.
2. **My Voices** → bei der Stimme **More actions** (drei Punkte) → **Share Voice** → die Person unter **Add users or groups** eintragen, Rolle **Viewer**. Damit kann sie die Stimme benutzen, aber nicht ändern ([Sharing resources](https://elevenlabs.io/docs/overview/administration/workspaces/sharing-resources)).

Wer mitmacht: Einladung annehmen, im Profilmenü auf diesen Workspace umschalten, Stimme in **My Voices** auswählen.

**Achtung, Kosten:** Alles, was die Person dort erzeugt, geht von den Credits des Maintainers ab. Ihr eigenes Abo zählt dort nicht. Im Basic Seat sind es bis zu 50 000 Credits pro Monat in ElevenCreative, über die API ohne eigene Grenze ([Members](https://elevenlabs.io/docs/overview/administration/workspaces/members)). Deshalb ist Weg A vorzuziehen.

### Pläne und Stimmplätze

| Plan | Full Seats | Basic Seats | eigene Stimmplätze |
|---|---|---|---|
| Free | 1 | 20 | 3 |
| Starter | 1 | 20 | 10 |
| Creator | 1 | 20 | 30 |
| Pro | 1 | 20 | 160 |
| Scale | 3 | 20 | 660 |
| Business | 10 | 20 | 660 |

Quellen: [Can I add users to my account?](https://elevenlabs.io/docs/help-center/account/workspaces/can-i-add-users-to-my-account), [Voice slots](https://elevenlabs.io/docs/help-center/account/general/how-many-voice-slots-do-i-get-per-tier-and-how-can-i-increase-it). Entworfene Stimmen belegen Stimmplätze.

### API und MCP

Der [ElevenCreative MCP](https://elevenlabs.io/docs/eleven-creative/mcp) spricht mit jeder Stimme aus dem Workspace, den man beim Anmelden auswählt, und mit Bibliotheksstimmen. Die Anmeldung läuft über das eigene Konto, ein API-Schlüssel ist nicht nötig. Es werden die Credits dieses Workspaces verbraucht.

### Nicht bestätigt

- ob eine kopierte Stimme ihre Voice-ID behält
- ob das Kopieren mit einem Basic Seat im Ziel-Workspace reicht und ob es mit jedem Plan geht. Einschränkungen nennt die Hilfe nur für Enterprise.
- ob Basic Seats in kleinen Plänen wirklich schon nutzbar sind: Die Tabelle oben nennt 20 für jeden Plan, eine andere Stelle der Hilfe spricht bei geteilten Workspaces nur von Scale, Business und Enterprise.
- ob es für die MCP-Anmeldung einen Mindestplan gibt
- Die Seite „Voice Library“ beschreibt beim Menüpunkt **Share voice** einen Link, ohne die Stimmart zu nennen. Dieselbe Seite und die Hilfe-Artikel sagen aber, dass entworfene Stimmen davon ausgenommen sind.
