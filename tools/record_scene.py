"""Records one speaker of a scene with ElevenLabs, one prompt per pass, and checks first that nothing is wasted.

    python -I tools/record_scene.py <scene> <speaker> --floor <credits> [--passes 3] [--dry-run]
                                    [--retake 12,13] [--whisper 02,03] [--game "<game folder>"] [--force]

All lines of the speaker in lines.tsv order go into one prompt, each with its own delivery tags, `[long pause]` between
them (docs/PIPELINE.md). Voice, model, stability and baseline tags come from the table below (Cal, Jason, Lucia, Donnie,
Wilson) or from input/<scene>/raw/sources.json; the direction column becomes short English tags, quiet cues are dropped
unless the line is listed in --whisper. Run first: tools/fit_check.py refuses lines that are too long for their window
(shorten the text, or --force). The remaining credits come from `elevenlabs user subscription get`; the run is refused if
fewer than --floor would be left. Takes go to input/<scene>/raw/<TAG><n>.mp3, with --retake to <TAG>@<id>-<id>.<n>.mp3,
and are listed in raw/sources.json. One request at a time. --dry-run prints prompts and counts and calls no API that costs.
"""
import argparse, json, os, re, subprocess, sys, time
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import fit_check as F

# voice settings that override sources.json; stability None = leave it out (eleven_v3_conversational has none)
VOICES = {
    'Cal': dict(tag='CA', voice='7oES1ORyeFJLVrsZXtP7', model='eleven_v3_conversational', stability=None,
                base='wound up, excited, quick, slightly hoarse, a touch deeper than a young man'),
    'Jason': dict(tag='JA', voice='VatflTWtrbEh3nBzvwpy', model='eleven_v4', stability=0.5,
                  base='calm, steady, normal speaking volume, engaged'),
    'Lucia': dict(tag='LU', voice='Pd7HtIzQn8Vy1yG7WCSE', model='eleven_v4', stability=0.3, base='dry, cool, laid-back'),
    'Donnie': dict(tag='DO', voice='0DgG9vCxHVoHrUbxI7hW', model='eleven_v4', stability=0.3, base='lisping, wet slushy s sounds'),
    'Wilson': dict(tag='WI', voice='uR249QmgU6sjQL2rBcfB', model='eleven_v4', stability=0.7, base='deep voice, stern'),
}
DEFAULT = dict(model='eleven_v4', stability=0.3, base='')
SAY = {r'\bCal\b': 'Käl', r'\bLucia\b': 'Lussía'}
TAGS = {'high voice': 'higher pitch', 'low voice': 'lower pitch', 'falling tone': 'falling intonation',
        'rising tone': 'rising intonation', 'evenly': 'even pace'}
QUIET = ('quiet', 'breath', 'murmur', 'whisper', 'under his breath', 'low voice')


def tags(direction, whisper):
    out = []
    for t in (x.strip() for x in direction.split(',')):
        if t and (whisper or not any(q in t for q in QUIET)):
            out.append(TAGS.get(t, t))
    return out


def line_prompt(row, cfg, whisper):
    text = row['text']
    for pat, said in SAY.items():
        text = re.sub(pat, said, text)
    t = ([cfg['base']] if cfg['base'] else []) + tags(row['direction'], whisper)
    return (f'[{", ".join(t)}] ' if t else '') + text


def credits():
    out = subprocess.run(['elevenlabs', 'user', 'subscription', 'get', '--format', 'json', '--query',
                          '[character_count,character_limit]'], capture_output=True, text=True, check=True).stdout
    used, limit = json.loads(out)
    return limit - used


def next_number(raw, stem):
    n = [int(m.group(1)) for f in os.listdir(raw) if (m := re.fullmatch(re.escape(stem) + r'(\d+)\.(mp3|wav)', f))]
    return max(n, default=0) + 1


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument('scene')
    ap.add_argument('speaker')
    ap.add_argument('--floor', type=int, required=True, help='credits that must be left after the run')
    ap.add_argument('--passes', type=int, default=1)
    ap.add_argument('--retake', default='', help='only these line ids, e.g. 12,13')
    ap.add_argument('--whisper', default='', help='line ids that keep their quiet cues')
    ap.add_argument('--dry-run', action='store_true')
    ap.add_argument('--force', action='store_true', help='record lines that are too long anyway')
    ap.add_argument('--game')
    ap.add_argument('--max-speed', type=float, default=1.15)
    ap.add_argument('--safety', type=float, default=1.2)
    ap.add_argument('--input', default='input')
    ap.add_argument('--scenes', default='scenes')
    a = ap.parse_args()

    path = F.scene_file(a.scene, a.scenes)
    scene = os.path.basename(os.path.dirname(os.path.abspath(path)))
    raw = os.path.join(a.input, scene, 'raw')
    rows = [r for r in F.read_rows(path) if r['speaker'] == a.speaker]
    if not rows:
        raise SystemExit(f'{a.speaker} has no lines in {path}')
    ids = [i for i in a.retake.split(',') if i]
    if ids:
        missing = [i for i in ids if i not in {r['id'] for r in rows}]
        if missing:
            raise SystemExit(f'not lines of {a.speaker}: {", ".join(missing)}')
        rows = [r for r in rows if r['id'] in ids]

    sources_path = os.path.join(raw, 'sources.json')
    sources = json.load(open(sources_path, encoding='utf-8')) if os.path.exists(sources_path) else {}
    sources.setdefault('cast', {})
    sources.setdefault('files', {})
    known = sources['cast'].get(a.speaker, {})
    cfg = {**DEFAULT, **VOICES.get(a.speaker, {})}
    cfg.setdefault('voice', known.get('voice_id'))
    cfg.setdefault('tag', known.get('tag'))
    if not cfg['voice'] or not cfg['tag']:
        raise SystemExit(f'{a.speaker}: no voice or tag, add it to raw/sources.json (cast: {{"tag": .., "voice_id": ..}})')

    if os.path.basename(path).startswith('clips') and a.game:
        F.clip_windows(rows, a.game)
    F.check(rows, F.rates(F.measured(a.scenes, a.input)), a.max_speed, a.safety)
    bad = [r for r in rows if r['flag'] == 'TOO LONG']
    if bad:
        print(f'{len(bad)} line(s) too long for their window, shorten the text (max syllables in brackets):')
        for r in bad:
            print(f'  {r["id"]}: {r["window"]:.2f} s, est. {r["est"]:.2f} s, {r["syl"]} syl [max {r["max_syl"]}]  {r["text"]}')
        if not a.force:
            raise SystemExit('refused (--force records them anyway)')
    unknown = [r['id'] for r in rows if r['flag'] == 'NO WINDOW']
    if unknown:
        print(f'warning: no window known for {", ".join(unknown)} (clips need --game), not checked')

    whisper = set(a.whisper.split(','))
    prompt = ' [long pause] '.join(line_prompt(r, cfg, r['id'] in whisper) for r in rows)
    chars = len(prompt)
    need = chars * a.passes
    left = credits()
    stem = f'{cfg["tag"]}@{"-".join(r["id"] for r in rows)}.' if ids else cfg['tag']
    print(f'{scene} {a.speaker}: {len(rows)} lines, {chars} characters per pass, {a.passes} pass(es) = {need}; '
          f'credits left {left}, after the run {left - need}, floor {a.floor}')
    if chars > 4500:
        print('warning: more than 4500 characters in one prompt, ElevenLabs may refuse it; record in parts with --retake')
    if left - need < a.floor and not a.dry_run:
        raise SystemExit('refused: would drop below the floor')
    if a.dry_run:
        print(f'voice {cfg["voice"]} model {cfg["model"]} stability {cfg["stability"]}\n\n{prompt}\n')
        if left - need < a.floor:
            print('(a real run would be refused: below the floor)')
        return

    os.makedirs(raw, exist_ok=True)
    sources['cast'][a.speaker] = dict(tag=cfg['tag'], voice_id=cfg['voice'])
    for _ in range(a.passes):
        name = f'{stem}{next_number(raw, stem)}.mp3'
        cmd = ['elevenlabs', 'text-to-speech', 'convert', '--voice-id', cfg['voice'], '--model-id', cfg['model'],
               '--language-code', 'de', '--output-format', 'mp3_44100_128', '--text', prompt, '-o', os.path.join(raw, name)]
        if cfg['stability'] is not None:
            cmd += ['--voice-settings.stability', str(cfg['stability'])]
        subprocess.run(cmd, check=True)
        sources['files'][name] = f'{time.strftime("%Y-%m-%d_%H%M%S")}-{name} {cfg["model"]} stability={cfg["stability"]} {chars} characters'
        with open(sources_path, 'w', encoding='utf-8') as f:
            json.dump(sources, f, indent=1, ensure_ascii=False)
        print(f'recorded {name}', flush=True)


if __name__ == '__main__':
    main()
