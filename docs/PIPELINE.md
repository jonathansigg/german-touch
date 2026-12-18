# Pipeline

From a scene recording to a `.ftp` patch.

## Requirements

- Windows, Python 3.9+, `pip install -r requirements.txt` (numpy, PyTorch CPU, Demucs, Zopfli).
- `ffmpeg` and `ffprobe` on `PATH`.
- MSYS2 with `pacman -S mingw-w64-x86_64-gcc mingw-w64-x86_64-opus`. libopus is loaded from `C:\msys64\mingw64\bin`, or from `OPUS_DLL_DIR`.
- Linux works too: the system's `libopus.so.0`, a venv with `requirements.txt` (the default PyPI PyTorch uses the GPU), `mingw-w64-gcc` and Wine for the DLL. `dll/build.sh` replaces `dll\build.ps1` (`-t` for the test, `-s` for the scene) and `installer/install.sh <runner folder>` copies the mod into a runner (and `vise/german_touch.luau` into its `bin/scripts/`, the in-game on/off menu; the DLL polls `bin/scripts/.data/german_touch.json` once a second); the tools take the same arguments with `/`.
- A copy of the game at the supported build. It is only read.
- The scene recording in `input/<id>/` (ignored by git), where `<id>` is the scene id, for example `ch01-cs01`.

## Command

```powershell
python -I tools\build_scene.py scenes\ch01-cs01\scene.json --game "<game folder>"
```

Working files go to `work/<id>/` and the patches to `dist/patches/`, as `<id>-audio-<archive>-<offset>.ftp` and `<id>-text.ftt`; both folders are ignored by git. A step whose output already exists is skipped: delete it from `work/` to run it again.

## Steps

| # | Step | Tool | Output in `work/<id>/` |
|---|---|---|---|
| 1 | Read the bank from the archive, check CRC32 | `build_scene.py` | `bank_original.awc` |
| 2 | Sample-exact decode of every track | `streamed_exact.py` | `stems/t<k>_<id>.wav` |
| 3 | Voice separation of the game voice track and of the recording (and of the reverb tracks, unless `"echo": "add"`) | Demucs `htdemucs` | `separation/` |
| 4 | Align the recording to the game timeline, cuts included | `align_dub.py`, `refine_cuts.py` | `segments_<recording>.json` |
| 5 | Place the dub on the voice track instead of the English voice | `place_dub.py` | `dub/t0_dub.wav`, previews |
| 6 | Replace the English reverb with the dub's | `echo_transfer.py` | `dub/t1_dub.wav`, `dub/t5_dub.wav` |
| 7 | Re-encode with the original page layout, rebuild the bank at the same size, write the patch ([why](FORMATS.md#multi-track-streamed-bank-chunk-0x48)) | `rebuild_streamed.py` | `bank_dub.awc`, `dist/patches/<id>-audio-*.ftp` |
| 8 | Decode like the game and compare with the target | `verify_bank.py` | report |
| 9 | Compare the rebuilt tracks with the game's: bursts, echo level, lost effects (reports only) | `check_audio.py` | warnings |
| 10 | Subtitles, if the scene has a `subtitles` entry ([SUBTITLES.md](SUBTITLES.md)) | `build_scene.py` | `dist/patches/<id>-text.ftt` |

### Scenes without a usable echo

`"echo": "none"` takes out what the echo tracks hold of the English voice, as predicted from the voice track, and adds no new echo; all other sounds stay. Use it where the echo tracks hold mostly other sounds (a TV, guests): the transfer function is then learnt from noise, and in `ch01-cs00` it gave the German voice a slap echo at 52 ms that the original does not have.

### Voices recorded or generated line by line

Such files carry no game music, so step 4 cannot align them. The scene names a table of lines with their times instead (`"lines": "lines.tsv"`), and `assemble_lines.py` builds the recording and its segments before `build_scene.py` runs:

```powershell
python -I tools\assemble_lines.py scenes\ch01-cs02\scene.json
```

It reads one file per line from `input/<id>/lines/<line id>.*`, trims and levels it, and places it at its time; a take too long for its slot is sped up by at most 15 %, beyond that it is refused. `"clean": true` on the `dubs` entry skips the voice separation of the recording. `line_repeats` copies a span that the game has twice on its track: in `ch01-cs02`, the first 9.93 s of the bank are a copy of what follows.

`"match_level": true` (default off) gives each speaker of the scene one constant gain, at most 6 dB either way, so that the voiced level of the speaker's takes equals that of the same speaker's English lines on the original voice track (`work/<id>/stems/t0_*.wav` at the `lines.tsv` windows, same measurement for both). The dynamics of the takes stay; a take that would then clip is scaled down alone, as before. The tool prints, per speaker, the German level, the original level and the gain; use it when a voice sits clearly too quiet or too loud next to the others. On in `ch01-cs01`, `ch01-m01`, `ch01-m02`.

`split_takes.py` cuts one long take of a speaker into line files at its pauses. `"english_edge_max_s": 0` keeps the English line that follows the dubbed part whole (by default, speech touching the edge is removed, up to 1.5 s).

Set `DEMUCS_REPO` to a folder with the `htdemucs` model to use a local copy of it.

### Recording a scene without waste

`tools/fit_check.py <scene>` estimates before any credit is spent whether each German line fits its window (`latest - start`; for `clips.tsv` the room of the original clip, with `--game`): syllables over the speaker's measured rate, plus pauses, times a safety factor of 1.2; a line that would need more than x1.15 is flagged TOO LONG, with the syllables it may have at most. `--calibrate` compares the estimate with the takes chosen so far. `tools/record_scene.py <scene> <speaker> --floor <credits>` then builds one prompt per speaker (all lines in `lines.tsv` order, the speaker's baseline tags on every line, `[long pause]` between lines, voice and model per speaker), refuses lines that are too long and a run that would leave fewer than `--floor` credits, and records one pass at a time into `input/<id>/raw/`. Use `--dry-run` first, `--retake 12,13` for single lines.

### Notes

- **Alignment (4).** The recording's accompaniment (no voice) is matched against the game's music and SFX in 3 s windows; a cut in the recording shows as a jump in offset. A quiet take (voices in a silent room) only matches in a few windows, so the offset is not picked window by window: a Viterbi path over the whole take keeps one offset unless many windows confirm a jump, and only moves forward (a take skips parts of the game, it does not replay them). Each segment is then aligned to the sample (median over 6 s pieces with a clear match, so a repeating engine sound does not mislead it) and each cut is located exactly. On the five chapter-1 scenes, ignoring their shipped segments, this lands within 0.5 ms of them. Each recording is aligned on its own, so a long cutscene can come in several recordings: `"dubs"` in `scene.json` lists them, each with its `file` and, once aligned, the `segments` file shipped with the scene (which skips this step). Recordings must not overlap in game time; each one gets its own level match to the English voice.
- **Placement (5).** New voice track = game voice track - English voice (Demucs) + aligned dub, so the close SFX of that track stay. The dub level is matched to the English one, and a local limiter handles peaks inside the dubbed span only. Each dubbed line is then matched to the level of the English voice around it (`line_level`), and the scene's `line_gains` raise lines spoken too softly to be heard over the game's music. With `"match_tone": true` the dub first gets the long-term spectrum of the English voice (third-octave bands, at most 9 dB), so a recording much brighter than the original does not make the echo tracks ring. Where an English line runs past the end of the recording (a line cut off by a video edit), its English voice is removed as well, up to 1.5 s (`english_edge_max_s`).
- **Echo (6).** A convolutive transfer function from the voice track to each reverb track is estimated over 4 s windows and applied to the difference (new voice - old voice). No echo is added where the game mutes the track. Each window's gain is capped, per frequency, at the reverb/voice power ratio of the whole span plus 6 dB, so noise in a dub recording cannot blow up in the echo. By default (`"echo": "replace"`), Demucs also splits each reverb track: its voice part is removed wherever the voice track was dubbed, and the echo of the French voice alone (high-passed at 80-120 Hz) is added in its place. The sound effects the reverb tracks carry stay, and so does the echo of any line left in English. `"echo": "add"` keeps the reverb tracks as they are and only adds the echo of the difference: the English echo stays under the French one (the boat scene uses it, validated that way). `"echo_limit_db": 2` (German scenes) then compares each line with the game: where the new voice would ring more than 2 dB louder than the original did, relative to the voice, the echo tracks are turned down on that line.
- **Bank (7).** Same block count, same overlaps, same file size. Blocks where a track did not change keep their original packets. A re-encoded track-block keeps the original number of packets in each page, so its header and seek table do not change; where the dub is denser than the English (speech over an English silence), packets are coded for the smaller budget of their page, with Opus's speech modes when it is very small. A block without overlap is encoded as the continuation of the previous one, as the game decodes it. A block drops below 64 kb/s only if it would not fit otherwise.
- **Music leak.** A dub extracted from a mixed video still carries some game music. `cancel_leak.py` (`leak_refs` in the scene file) can attenuate it, with a small gain. Clean actor recordings are by far the best source.

## Gameplay lines

Lines spoken during play are single clips, not streamed banks: `replace_clips.py` codes a take into the pages of one clip, same size and packet count, renews its seek, peak and loudness tables ([FORMATS.md](FORMATS.md)), and writes one patch per clip. The take must fit in the length of the clip. The lips follow the English line.

Nothing in the files links a clip to its text. `transcribe_clips.py` listens to the clips with a local Whisper model (GPU, separate environment with `faster-whisper`) and writes what each one says, to match against the text tables. The transcripts are the game's text and stay in `work/`.

## Offline DLL test

```powershell
powershell -ExecutionPolicy Bypass -File dll\build.ps1 -Test
dll/build.sh -t                       # Linux, runs test_ft.exe under Wine
```

The test takes the audio patch of a scene (`-Scene`, default `ch01-cs01`), creates a sparse fake `story000.rpf` with the original bank at its offset, then checks every way the game reads: synchronous, positional, asynchronous, straddling the edges, and outside the range. `test_ft.exe` can be run by hand on any patch: `test_ft <dll> <fake archive> <original range> <expected range> <offset>`.

## Adding a scene

1. Find the bank the scene reads, with an iospy capture ([CAPTURE.md](CAPTURE.md)).
2. Create `scenes/<id>/scene.json` from the `ch01-cs01` one, with `id` set to the folder name (`ch<chapter>-cs<cutscene>` or `ch<chapter>-m<mission>`): archive, offset, size, CRC32 and the role of each track. Listen to the tracks and use `stem_relations.py` to tell them apart.
3. Run `build_scene.py`, listen to the previews in `work/<id>/dub/`, then test in game.
