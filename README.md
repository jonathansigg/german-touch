# German Touch

Inoffizieller deutscher Fan-Dub für GTA VI auf PC-Runnern, gebaut auf [French Touch](https://github.com/frenchievi/french-touch). Ein kleiner Mod tauscht Sprache und Untertitel aus, während das Spiel die Dateien liest. **Auf der Festplatte wird keine Spieldatei verändert, und dieses Repo enthält keine Spieldateien, keine Tonaufnahmen und keinen Originaltext.**

> **Stand: Versuch mit einer Szene, noch nicht im Spiel getestet.** Es gibt noch keinen Download.

Unofficial German fan dub, a fork of French Touch. Work in progress: one trial scene, not tested in game yet. The technical documentation is in English in [`docs/`](docs/).

## Was es gibt

| Szene | Inhalt | Stand |
|---|---|---|
| `ch01-cs02` | Gespräch mit der Bewährungshelferin, erster Teil | Stimmen, Ton-Patch und Untertitel gebaut, Test im Spiel steht aus |

## Stimmen

Die Stimmen werden künstlich erzeugt (ElevenLabs). Regeln:

- nur Stimmen aus der Bibliothek oder frei entworfene Stimmen
- keine Nachahmung der Originalsprecher oder ihrer Figuren, auch nicht über fremde Stimmen aus der Bibliothek
- kein Ton aus dem Spiel wird irgendwohin hochgeladen

Anleitung: [docs/VOICES.md](docs/VOICES.md).

## Bauen

Nötig: die eigene Kopie des Spiels (Xbox Series **v1.0.2.1**, wird nur gelesen), Python 3.9+, ffmpeg, libopus, Demucs und für die DLL MinGW-w64. Details in [docs/PIPELINE.md](docs/PIPELINE.md).

```powershell
python -I tools\assemble_lines.py scenes\ch01-cs02\scene.json
python -I tools\build_scene.py scenes\ch01-cs02\scene.json --game "<Spielordner>\game"
powershell -ExecutionPolicy Bypass -File dll\build.ps1 -Test
```

Zwei Dub-Mods gleichzeitig gehen nicht: German Touch und French Touch müssen einzeln benutzt werden.

## Lizenz und Dank

Der Code steht wie das Original unter der [GNU GPL v3.0](LICENSE). French Touch, Copyright (C) 2026 Frenchie. Änderungen gegenüber dem Original: deutsche Szene, Platzierung einzelner Sprachdateien (`tools/assemble_lines.py`), Umbenennung, französische Inhalte entfernt. Weitere Angaben in [CREDITS.md](CREDITS.md).

Inoffizielles Fan-Projekt, weder verbunden mit noch unterstützt von Rockstar Games oder Take-Two Interactive.
