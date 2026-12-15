German Touch {VERSION} - fan-made German dub for GTA VI
=======================================================

Replaces the English voices of some scenes with a German dub in synthetic voices.
No game file is modified: the mod changes the audio and subtitles while the game reads them.
Scenes that are not dubbed yet stay in English.

Dubbed in this version:
  - the parole interview, first part, with matching German subtitles

Game version: Xbox Series build v1.0.2.1, run on PC with a runner that loads native
mods (VODKA, LarpCity and its forks, MiniXS). On any other game version the mod turns
itself off and the game stays in English.

Install
-------
1. Extract the whole zip anywhere.
2. Double-click install.cmd and pick your runner from the list.
   (Or copy the "mods" folder of this zip into your runner's folder by hand:
    VODKA: next to vodka.exe; LarpCity: the Larp folder;
    MiniXS: %LOCALAPPDATA%\larp, where MiniXS keeps its mods.)
3. Start the game as usual. If your launcher has a Mods page, check that
   german-touch is enabled.

The dub follows the story from the start. To hear it, start a new game:
move the data\7952987A\saves folder of your runner (for example
vodka\data\7952987A\saves) somewhere safe, start the game, and enjoy.
Put the folder back afterwards to get your progress back.

Uninstall: double-click uninstall.cmd, or delete mods\german-touch.dll and the
mods\german-touch folder.

Troubleshooting
---------------
The mod writes mods\german-touch.log. Attach it to any bug report (GitHub Issues).
  "ready (original and result verified ...)"  the mod recognised your game files
  "original CRC mismatch"   different game version, the mod stays inactive
  "overlaps ... skipped"    two versions of the mod files are mixed: reinstall
  "already modified ... skipped"   another mod hooks file reads (e.g. iospy)

Unofficial fan project, not affiliated with or endorsed by Rockstar Games or
Take-Two Interactive. It contains no game files.

