# CLAUDE.md

Notes for AI coding agents working on this repository. Human docs: [README.md](README.md) and [docs/](docs/).

German Touch is the German fork of French Touch, a dub mod: a DLL (`dll/`) loaded by a runner rewrites, on the fly, the audio banks and subtitle lookups of the scenes we dub. Python tools (`tools/`) turn a recording into a patch (`.ftp`) and subtitles (`.ftt`), one scene at a time (`scenes/<id>/scene.json`).

## Hard rules

- The game folder is read-only. Never write, move or rename anything in it; copy a file out before analysing it.
- Never commit game data or audio: banks, archives, extracted tracks, recordings, separations (see `.gitignore`). Patches ship as release assets only.
- The official subtitle text stays local, outside the repo. Only our own German lines go in `scenes/<id>/subtitles.txt`.
- Voices are synthetic (ElevenLabs): library or designed voices only, never one that imitates an original actor or character, and never upload game audio. No reverb on dialogue (user's decision): scenes set `"echo": "none"`; ask before adding any.
- Code, comments, logs and docs are in English; `README.md` and `docs/VOICES.md` are in German. Comments are sparse.
- No personal data in the repo.
- `upstream` is French Touch. Keep the code language-neutral and simple (see [docs/FORKING.md](docs/FORKING.md)).
- Do not commit or push unless asked.

## State

`ch01-cs02` is the trial scene: text and times in `lines.tsv` (subtitle lines 1-3 have no speech in the bank), takes go to `input/ch01-cs02/lines/`. Cast (ElevenLabs, chosen by ear, keep them; "GT" = designed for this dub; Jason and Cal are library voices, see the last bullets and `docs/CAST.md`): Lucia "GT Lucia" `Pd7HtIzQn8Vy1yG7WCSE`, Stefanie "GT Stefanie" `z4oxg1EtmKa5JnD1Tlns`, Wilson "GT Wilson 2" `uR249QmgU6sjQL2rBcfB` (replaced `poCHqYnA3tL9JbbAcAWD`, too deep for the user), Yolanda and Zoey "GT Yolanda" `zq8xEfwfI6Y3j7sto86I`, Lexa "GT Lexa" `FBAft5bZP21I8Pvv1Aps`, inmate with the case files "GT Insassin Akten" `G8V52hdC7bA8fID7RokZ`, waitress "Merle" `QXHnki3JKYlV5gTqZISB`, the two men in the cafe "GT Cafe Typ 1/2" `pkO6PmmRrXK6nhvNDegI` / `6mzq6j2XVn95XI7rIbqO`. Provisional, not yet chosen by the user: Shayna `iRE2g12Ci67G59NcqqPE`, Isabelle `M0WOPOGV341pNhLR5es4`, Tera and shouting inmates `gSOhPRhlvdpNY6JlMxA9`, Connie `nChHQeMXDWcdU0KcKBfs`, Ronda `NXTWWv02tOyKSsk2DRdg`, inmate talking about Denese `KKsrXG3fn5sfw1rpn3gV`, female guard `RpWBJOkfn1TW6tU4NFue`, Johnson and the officer in `ch01-cs03` `9K1Fg1ZzWnNtu8bGnZyX`, cafe owner `o8UY4PLXWHtX4MlS2zdd`, officer in the cafe `isTpq7qQsJnZFDNXIjxD`, paramedic `VzscUeSVH9xVsGu878ZY`, woman on the phone and female officer in the ambulance share `RpWBJOkfn1TW6tU4NFue` or the flow's voice of that node. Generate a character's lines in one prompt with a delivery tag per line, `[long pause]` between lines, stability 0.3 and no pace tag; shorten the text rather than speeding up a take. The patch passes the offline checks and plays in game (LarpCity, 2026-12-15: audio replaced, all 23 subtitles served).

Status 2026-12-18: the ElevenLabs plan (Creator, 473,000 characters a month) is used up until the reset on 2026-12-27. Until then no recording; work on texts, tooling and builds from existing takes only. After the reset: re-record Cal (`m01`, `m02`, full baseline tag on every line), the shop hold-up `ch01-m03`, `ch01-cs03`, the remaining prison clips (r01, h01, t09, the three girls and Lucia while she waits for Wilson), then the Swiss German variant of `ch01-cs01` (`lines.gsw.tsv`, review `lines.gsw.notes.md` first). `lines.proposed.tsv` / `subtitles.proposed.txt` / `proposed.notes.md` in `ch01-cs01`, `m01`, `m02` are shorter lip-sync texts the user has not reviewed: adopt only what they approve. Open in game: the baby crying is missing (scene not known), the VISE menu and the `enabled`/`dialect` polling were only tested offline, `~/Games/Larp/mods/german-touch/readlog.on` / `textlog.on` make the DLL log every read for tracing missing replacements (remove afterwards). CI uploads the DLL and `test_ft.exe`, so no local gcc is needed.

Story order at the start: `ch01-cs00` (cafe flashback, waitress = "Merle" `QXHnki3JKYlV5gTqZISB`, what the two men say in Spanish stays Spanish, with new voices), `ch01-m00` (prison walk, 361 single clips in `clips.tsv`: main dialogue, Wilson, the hall, searches, shouting, optional day-room chats, the phone call; laughs, a few one-word calls, the radio and the Spanish TV show still original), then `ch01-cs02` (interview, then Lucia leaves the cafe for the shop), the hold-up and the chase in play (single clips, not found yet), `ch01-cs03` (arrest, ambulance, cafe, second half of the interview). After that the story goes on with Jason and Cal. Replaced clips play in game (2026-12-15); the user heard them chopped, the renewed peak and loudness tables are the fix under test. Antonia has the provisional voice "GT Antonia" `1sAJKTs9DdugHXlxMjqa`. `work/capture/match1.json` links the recorded lines of the prison walk to their clips.

## Commands

```powershell
python -I tools\assemble_lines.py scenes\<id>\scene.json
python -I tools\build_scene.py scenes\<id>\scene.json --game "<game folder>" --work work --dist dist
python -I tools\replace_clips.py scenes\<id>\clips.tsv input\<id>\takes --game "<game folder>" --dist dist
python -I tools\scene_lines.py <voice track> <texts.json> --model <whisper>
python -I tools\pick_takes.py scenes\<id>\scene.json <voice track> --raw input\<id>\raw --cast LU=Lucia --model <whisper>
python -I tools\fit_check.py <scene>
python -I tools\record_scene.py <scene> <speaker> --floor <credits> --dry-run
python -I tools\check_audio.py scenes\<id>\scene.json --work work
powershell -ExecutionPolicy Bypass -File dll\build.ps1 -Test -Scene <id> -Work work
powershell -ExecutionPolicy Bypass -File scripts\package_release.ps1 -Version <x.y.z>
```

On Linux (the user's PC since 2026-12-17, CachyOS): venv in `~/source/german-touch/.venv`, `dll/build.sh -t -s <id> -w work` instead of `build.ps1`, `installer/install.sh -d dist/german-touch.dll -f dist/patches ~/Applications/vodka` to install into VODKA (runs the game through Proton), or `~/Games/Larp` for LarpCity, tool paths with `/`. Packaging still needs PowerShell.

Menu switch: `vise/german_touch.luau` (VISE script, page "German Touch") stores `enabled` via `vise.storage` in `<runner>/bin/scripts/.data/german_touch.json`; the DLL polls it once a second (`ft_enabled`, `start_cfg` in `dll/mod.c`) and passes reads and texts through while it is false. `install.sh` installs the script; `dll/tests/test_ft.c` step 8 tests it.

Use a Python that has Demucs installed (`requirements.txt`), usually a venv. `build_scene.py` skips a step when its output already exists in `<work>/<id>/`: delete `dub/t<k>_dub.wav` to redo the echo of track k, `dub/t0_dub.wav` to redo the placement. Bank rebuild and patch writing always run.

## Pipeline

Every step is in [docs/PIPELINE.md](docs/PIPELINE.md); formats in [docs/FORMATS.md](docs/FORMATS.md); how to find a scene's bank in [docs/CAPTURE.md](docs/CAPTURE.md); subtitles in [docs/SUBTITLES.md](docs/SUBTITLES.md).

- A scene's tracks have roles in `scene.json`: voice, echo (reverb of the voice), music, sfx, audio_description. Only the voice and echo tracks are rebuilt.
- `place_dub.py` puts the German voice on the voice track; `echo_transfer.py` rebuilds the echo tracks. By default (`"echo": "replace"`) the echo tracks are split with Demucs: the English voice's echo is swapped for the German one's and the effects they carry stay. `"match_tone": true` is set by hand, only when the echo rings in game: brightness alone does not tell (the boat take is as bright as the gun scene and is fine without it).
- Recordings are matched to the game by their music and effects (`align_dub.py`, `refine_cuts.py`). Shipped `segments_*.json` files skip that step; to test an alignment change, build a copy of a scene without its `segments` keys and compare the patch with the shipped one (it should be identical). A future voice-only recording (no music or effects) cannot be aligned this way.

## Checking a change

- `ch01-cs02` is the regression scene: a tool change must keep its build and checks right.
- Judge audio on the full mix of all tracks (audio description excluded), never on one track alone.
- `check_audio.py` (also step 9 of `build_scene.py`) flags loud bursts, level drift on the echo tracks and lost effects. It only reports. A warning is a spot to listen to, not a reason to retune: a scene validated in game is the reference, and processing changes must not make any of the five scenes worse.
- `dll\build.ps1 -Test -Scene <id>` replays the game's reads through the DLL offline; it must report no FAIL.
- The final check is in game, done by a person.

## Releases

`release/CHANGELOG.md` has a section per version (What's new, Known issues). Release notes list no cast (that is in `CREDITS.md`), give only the sums of the zip and of `SHA256SUMS.txt`, and do not name the game's publisher. `docs/CONTENT.md` gets a row per release.

Keep this file up to date when a rule, command or tool changes.

- Pronunciation: the name Lucia is spoken with a voiceless S, never "Luzia" (user's decision). Write `Lussía` in the voice prompt (or IPA between slashes), `Lucia` in subtitles.
- Acting must come as close to the original as possible (user's decision). `tools/match_takes.py` scores takes against the original line (pitch, melody, level, pace, colour, relative to the speaker; runs locally). Working order: measure the original, turn the values into delivery tags, record the scene 4 to 8 times, keep the closest take per line that the local recogniser reads correctly. Done for `ch01-cs02`, `ch01-cs03` and Wilson; the other prison clips and the cafe still have first-round takes. `pick_takes.py` does the cutting, checking and picking for a scene.
- Chosen by the user on 2026-12-15: Donnie "GT Donnie 2" `0DgG9vCxHVoHrUbxI7hW` (lisps; silly but human), Jason's first boss "GT Chef" `cFA4bVl8rXD2hcbkUhkY`. Jason (chosen 2026-12-18): library voice "Marek - Rough, Dry & Direct" `VatflTWtrbEh3nBzvwpy` (mid-thirties, tall, muscular, blond, calm, not dumb); "Jason - Deep", "GT Jason" and "GT Jason 2" were rejected as artificial or too bright. Cal (chosen 2026-12-18, replaces "GT Cal 2"): library voice "Q. Patrick" `7oES1ORyeFJLVrsZXtP7`, model `eleven_v3_conversational`, wound up, a bit shrill, slightly hoarse, not too high. The full cast list is `docs/CAST.md`.
- User feedback from the first full playtest (2026-12-15), rules for every new scene: check the absolute pitch of a take too, not only relative to the speaker (Wilson was 5 semitones above the game and sounded cheerful); never let a span or a cut end before the take does (`dub_spans` up to `latest`); no reverb louder than the game (`"echo_limit_db": 2`); play ordinary lines plainly, not dramatically; Wilson and Stefanie stay serious; the cafe owner who says "coño" is a man; write "Cal" as "Käl" and never spell a lisp with "th" in prompts. Most English still heard in the street (police, passers-by, player barks) is in `audio.rpf`, about 383,000 clips, not in the scenes.
- Dialect variants: files named `*-gsw.ftp` / `*-gsw.ftt` are the Mundart (Swiss German) variant, the rest is the default; the VISE menu key `dialect` (`hochdeutsch`/`mundart`) picks it at runtime, with fallback to the default per patch range and per text key (`dll/mod.c`, `docs/FORMATS.md`). `dll/build.sh -t` tests it with a synthetic `-gsw` patch.
- Before spending ElevenLabs credits: `tools/fit_check.py <scene>` flags lines too long for their window (shorten the text first), then `tools/record_scene.py <scene> <speaker> --floor <credits> --dry-run`; the baseline tags go on every line of a speaker, one voice and model per speaker and scene (docs/PIPELINE.md, "Recording a scene without waste").
- `"match_level": true` in scene.json (assemble_lines.py, on in `ch01-cs01`, `ch01-m01`, `ch01-m02`): one constant gain per speaker (max +-6 dB) so the takes reach the level of the same speaker's English lines on the original voice track; takes are all levelled equally otherwise and a quiet voice like Jason's stays quiet.
