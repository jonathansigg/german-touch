# AGENTS.md

Instructions for AI coding agents. The full notes are in [CLAUDE.md](CLAUDE.md): read it before changing anything. The essentials:

- The game folder is read-only. Never write in it.
- Never commit game data, game audio, voice recordings, patches, transcripts or the game's official text.
- Voices: library or freely designed ones only. No cloning, no imitation of an actor, a character or any real person. Never upload game audio to a service.
- No reverb on dialogue (scenes set `"echo": "none"`) and no ElevenLabs recording without the maintainer's go: the monthly credits are the limit (`tools/fit_check.py`, `tools/record_scene.py --dry-run`).
- Analysis of the original (speech recognition, pitch, level) runs locally.
- No keys, tokens or personal data in the repo.
- Do not commit, push or publish unless the maintainer asks.
- Say what was checked and what was not. Offline tests are not a test in the game.
