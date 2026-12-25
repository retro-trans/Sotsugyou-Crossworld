# Sotsugyou Crossworld — translation project

An English fan translation of **Sotsugyou Crossworld** (Sega Saturn, Japan,
T-10503G V1.002), and the tools that build it. The other versions of the game,
such as the PlayStation one, are not supported.

## Contribute

All the text is in English, but no human has proofread it line by line yet, and
nobody has played it from New Game to an ending without shortcuts or run it on a
real Saturn. If you want to help with proofreading, playtesting or bug reports,
please join the Discord:

**[discord.gg/nZBZfTDfCP](https://discord.gg/nZBZfTDfCP)**

For a bug, tell us the build number, the in-game date and place, your emulator or
console, and add a screenshot.

## Play it

The latest release is **[v0.8.0](https://github.com/retro-trans/Sotsugyou-Crossworld/releases/tag/v0.8.0)**,
the first public one. It covers:

- all 35,294 lines of dialogue and narration, the menus, the quiz and the system
  messages, in a proportional font with word wrap
- the title logo, staff roll, shop signs and other lettering drawn into the pictures
- a fix for a bug in the original game that, in an emulator, made the Saturn erase all
  its saves the next time it was started

The voices stay in Japanese.

### Apply

You need your own disc image, split into one `.bin` per track.

| Platform | Edition | Required input | Patch |
| --- | --- | --- | --- |
| Sega Saturn | Japan (T-10503G V1.002) | Track 1 `.bin`, 531,888,336 bytes | `Sotsugyou-Crossworld-English-v0.8.0.xdelta` |

1. Open [Retro Trans](https://github.com/retro-trans/retro-trans-tools), choose
   **Automatic**, select the **Track 1 `.bin`** (not the `.cue`), and choose **Latest**.
   Or use DeltaPatcher or xdelta3 with source checksum verification enabled:

       xdelta3 -d -s "Sotsugyou Crossworld (Japan) (Track 1).bin" Sotsugyou-Crossworld-English-v0.8.0.xdelta "Sotsugyou Crossworld (English v0.8.0) (Track 1).bin"

2. Name the result `Sotsugyou Crossworld (English v0.8.0) (Track 1).bin` and leave it
   beside your original Track 2, which the patch does not change.
3. Put the `.cue` from `Sotsugyou-Crossworld-CUE-v0.8.0.zip` in the same folder and open
   that in your emulator. It expects Track 2 to be called
   `Sotsugyou Crossworld (Japan) (Track 2).bin`.

The checksums are in `BUILD-MANIFEST.json`. A CHD has to be extracted first, and a disc
image with both tracks in a single `.bin` will not work.

**Start the new image fresh and load in-game saves through Continue.** An emulator save
state from another version brings the old program back with it.

## Translate it

You need Windows, Python 3.11 and your own disc image. Put these files in the
project folder, with exactly these names:

| File | SHA-256 |
| --- | --- |
| `Sotsugyou Crossworld (Japan) (Track 1).bin` | `894194224c2cd01aa42205ead6a5ff4f34823d956b13746f3e16c4274eb8de9b` |
| `Sotsugyou Crossworld (Japan) (Track 2).bin` | `9e61257dd7f3ffdc748ec0cab16eb71e3a18e94a996e4a86c2060dd7bea165f3` |
| `Sotsugyou Crossworld (Japan).cue` | |

Set up once:

```sh
py -3.11 -m pip install pillow numpy
py -3.11 tools/unpack.py            # copy the game files out of your disc
py -3.11 tools/extract_text.py      # pull the Japanese text out of them
py -3.11 tools/strip_jp.py restore  # put the English from this repository beside it
```

Then edit the `en` fields in `work/translation/en/` (`msg/` holds the dialogue, one
file per scene) and build:

```sh
py -3.11 tools/textcheck.py         # does everything fit its box?
py -3.11 tools/build.py 0.8.0       # writes a .bin/.cue to work/output
py -3.11 tools/integrity.py "work/output/Sotsugyou Crossworld (English v0.8.0) (Track 1).bin"
py -3.11 tools/discaudit.py "work/output/Sotsugyou Crossworld (English v0.8.0) (Track 1).bin"
```

With no edits, these steps rebuild v0.8.0 byte for byte (Track 1 SHA-256
`fdc33447d82b632662ff3ac372033b0048b85bd71a6ea7bf745c333d955a579b`).

Before committing, run `py -3.11 tools/strip_jp.py`. It writes the `*.en.json` copies,
which hold no Japanese script. The working files beside them do, and stay out of git.

Style rules and the characters the engine cannot take are in
[docs/translation_agent_brief.md](docs/translation_agent_brief.md). Names and terms
are in [work/glossary](work/glossary).

## What is here

| Path | Contents |
| --- | --- |
| [`work/translation/en`](work/translation/en) | the English text |
| [`work/glossary`](work/glossary) | characters, speaker labels and terms |
| [`tools`](tools) | extraction, build, checks, picture and font work, emulator helpers |
| [`tools/patch`](tools/patch) | the text engine (`vwf.s`) and its font |
| [`docs/formats.md`](docs/formats.md) | file formats, script bytecode and game state |
| [`docs/vwf.md`](docs/vwf.md) | how the English text engine works |
| [`docs/graphics.md`](docs/graphics.md) | every picture that was changed, and the wording used |
| [`docs/debug_tools.md`](docs/debug_tools.md) | the debug tools and how to run them |
| [`BASE_RULES.md`](BASE_RULES.md) | the general rules the project follows |
| [`CHANGELOG.md`](CHANGELOG.md) | every build, what changed and what was tested |

No disc image, game file or Japanese script is included. The tools read those from
your own disc.

## Using these tools

The build uses fonts that come with Windows for the lettering in the pictures.
`emu.py`, `jump.py` and `autoplay.py` drive the [Ymir](https://github.com/ymir-emu/Ymir)
emulator and expect a separate copy of it in `work/emulator/ymir`; the build does not
need it. The commands are in [docs/debug_tools.md](docs/debug_tools.md).

## Do not sell this

This translation is free. Do not sell it, and do not sell anything made with it: no
pre-patched discs or images, no loaded consoles, no paywalled or ad-gated downloads.

It is an unofficial fan translation. The game belongs to its rights holders, and you
need your own copy to use any of this. The [license](LICENSE) covers the tools, the
documentation and the English text only.

## Credits

| Role | |
| --- | --- |
| Project lead | pow |

The translation, tools and reverse engineering were done with Claude (Anthropic),
directed by pow. The text is machine-translated, then edited in further machine
passes.

The in-game text uses [Fusion Pixel](https://github.com/TakWolf/fusion-pixel-font) by
TakWolf, under the SIL Open Font License. Its licenses are in
[`tools/fonts/fusion-pixel`](tools/fonts/fusion-pixel).

The names in the English staff roll are our own readings of the Japanese. Please tell
us if one is wrong.

## Status

| | |
| --- | --- |
| Dialogue translated | 35,294 of 35,294 lines |
| Human proofreading | not started |
| Endings | all twelve heroines' endings were run on v0.7.0 by a script that set the date and story progress |
| Full playthrough from New Game | not done |
| Real Saturn | not tested |

The [changelog](CHANGELOG.md) lists what was checked for each build.
