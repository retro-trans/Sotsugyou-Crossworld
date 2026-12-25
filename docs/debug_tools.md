# Debug tools

All tools run with 64-bit Python: `py -3.11` (the default `python` here is 32-bit 3.8 and
cannot read the emulator's memory). Shared constants are at the top of `tools/emu.py`
(paths, pad bits, RAM addresses) and `tools/build.py` (hook addresses, VWF layout).

## Emulator: Ymir 0.3.3 (portable copy)
- `work/emulator/ymir/ymir-sdl3.exe` with its own profile in `work/emulator/ymir/profile/`
  (audio muted, volume 0, no pause on focus loss, BIOS 1.01 (J) in `profile/roms/ipl/`).
  BIOS 1.003 hangs on the logo with this setup and was set aside as `bios_1003_J.bin.unused`.
- Ymir has no remote debugger. `emu.Proc` finds the Saturn work RAM inside the emulator
  process (signature of 0KERNEL.BIN) and reads/writes it with ReadProcessMemory /
  WriteProcessMemory. WRAM-L (1 MiB) is followed by WRAM-H (1 MiB), big-endian.

| Command | What it does |
|---|---|
| `py -3.11 tools/emu.py start [CUE]` | stop our Ymir instance, start it on CUE (default: original) |
| `py -3.11 tools/emu.py stop` | stop only our Ymir instance (matched by exe path) |
| `py -3.11 tools/emu.py menu` | press START until the title menu shows |
| `py -3.11 tools/emu.py peek ADDR LEN` | hex dump Saturn memory |
| `py -3.11 tools/emu.py press C …` / `savestate` / `loadstate` | keyboard hotkeys |

### Pad input
Window key events do not reach the game pad, so `emu.install_pad_hook` patches the vblank
pad routine **in RAM only** (0x06010898, 10 bytes): port 1 data becomes
`~SMPC | mailbox << 8` with the mailbox byte at 0x06041D2B. `emu.pad(proc, 'C')`,
`'START'`, `'C+A'` … then hold buttons (high byte only: D-pad, Start, A, B, C).
This is a debugging patch and never goes into a build.

### Screenshots
`emu.snap(path)` = native 320×224 capture via Ymir's F12 (moved from the profile).
`emu.shot(path)` = window capture including menus. Shots go to `work/ui/shots/` and are never
deleted. A scripted driver lives in the session scratchpad; the pattern is:
`snap → pad C → wait → snap …`, contact sheets made with Pillow.

## Scene locator: fill-test build
`py -3.11 tools/build.py 0.1.0 --fill-test` → every untranslated dialogue row shows
`[FILE#s.l]` + filler English of varying length. Use it to find which MSG row is on
screen and to stress-test wrapping. Output is a separate `-filltest` image.

## Text checks and preview (no emulator)
- `py -3.11 tools/textcheck.py [--list]` — translation coverage per group, Japanese left in
  English, forbidden characters, menu items wider than the 88-px menu box, box pages with
  more than 3 rows (`tools/paging.py` splits long rows, so there should be none).
- `py -3.11 tools/textcheck.py preview ID …` — renders rows exactly as `vwf_fmt` wraps them
  (same font and widths) to `work/ui/shots/preview_<id>.png`.

## Font
`py -3.11 tools/font.py preview "Text"` renders a sample; edit `tools/patch/font_en.png` /
`font_en.json` and rebuild. `font.py init` recreates both from Fusion Pixel (overwrites manual edits).

## Other helpers
`unpack.py` (first step: game files out of the original disc into `work/source`).
`sh2dis.py` (disassembler), `xref.py` (literal/branch references), `sh2asm.py`
(assembler), `prs.py`, `mrg.py`, `cdimage.py`, `extract_text.py`, `tr_io.py` (dump/apply
translation slices), `strip_jp.py` (git-safe copies).

## Images
- `py -3.11 tools/gfx.py list|sheet|png FILE …` — DC images (OPDC/EDDC/EVDC/DC.MRG): list,
  contact sheet, single PNG. `gfx.pp_image()` decodes PP images, `gfx.directory()` reads the
  kernel's archive directory.
- `py -3.11 tools/signs.py preview [EVDC:79 ...]` — before/after crops of every redrawn sign.
- `py -3.11 tools/logo.py` — before/after of the title logo and wallpaper;
  `py -3.11 tools/puzzle.py OUT.png [en]` — the eight bonus jigsaw pictures assembled.
- Bonus episodes: writing 0x0FFF to `0605284A` (RAM) before opening Extras lists more chapters.
- Picture viewer: `tools/jump.py 0601BEA4`, then Backgrounds / Characters / Events; C shows the
  next picture. Event picture N on screen is entry N-1 of `EVDC.MRG`.
  LEFT / RIGHT change the number without loading. Run `jump.py` on the title screen (Press Start), not
  in the menu; if the menu opens normally, the redirect was set too late.
- `py -3.11 tools/gfxpatch.py preview` — before/after sheets of every patched image in
  `work/ui/gfx/en/`.

## Second review of flagged lines
`py -3.11 tools/review.py make [N]` (packets from `tm/flagged.txt` with context rows),
`check K`, `apply K …` (propagates each change to identical lines unless reviewers gave the
same line different versions in different branches). Brief: `docs/review_agent_brief.md`.

## Disc audit
- `py -3.11 tools/discaudit.py "<track 1.bin>"` — live Japanese text on a built disc (kernel
  strings that something points to, MSG/SCR scripts, .TXT files). Run it on every build.

## Jump to a routine
- `py -3.11 tools/jump.py ADDR [r4] [r5] [seconds] [outdir]` — with the game on the title screen,
  runs a kernel routine and takes screenshots. RAM patch only.
  `0601AF3E` staff roll (r4 heroine, r5 ending type), `06015584` r4=3 The End card,
  `0601B210` game over, `0601AE00` settings, `0601BEA4` viewer, `0601A984` map,
  `06018430` location banner, `06018CD6` save screen.
- The Japanese disc and builds up to 0.8.0 wipe internal saves at the next boot (CHANGELOG 0.8.1). Run them
  only on a profile whose saves do not matter.
- Saves made this way have month 0, which the file list shows as empty; set the date at
  `060525DA` (month, day, hour, minute, 16 bit each) first.

## Unattended play
- Run it with `MainSpeedFactor = 5.0` in `Ymir.toml` and set it back to 1.0 afterwards. At 1.0 it can take
  an opening frame for the title menu and only watch the opening loop.
- `py -3.11 tools/autoplay.py "<disc.cue>" OUTDIR [seconds] [seed] [heroine A-L] [day | finale | ending | Sxnnn] [affection]` — plays the game by itself
  (reads text, picks the least used menu entry), logs every text and choice, reports box pages over
  3 rows and stalls, stops when the title comes back. Runs well at `MainSpeedFactor = 5.0` in
  `work/emulator/ymir/profile/Ymir.toml` (set it back to 1.0 afterwards).
- With a heroine letter (A = Kiyomi) it follows her schedule in `DAYnn.SCH`. RAM changes only: the map is
  skipped, her affection is raised from 14 August (nobody at 10 on the 18th is a game over) and the balloon
  progress from 20 August (`SM091` needs 20 on the 25th). `day` moves the calendar there from 5 August.
  `finale` (A-G) moves the calendar to 15, 18 and 25 August and lets the game's scripts pick the scenes.
  `ending` (A-L) jumps to `SM064` and picks her; affection 16, 12, 8 and 2 gave the four different answers.
  A scene name such as `SC091` jumps straight to that scene.
- `py -3.11 tools/scrdis.py SM064 …` — script disassembler (menu entries only partly followed).

## Checks on a built disc
- `py -3.11 tools/integrity.py "<Track 1.bin>"` — compares every script, message and schedule file with the
  original: bytecode unchanged outside text, same string / stop / voice counts, no page over three rows.
- `py -3.11 tools/ctxfix.py` — reapplies `work/translation/en/context_fixes.en.json`; run after `tm.py apply`
  or `review.py apply`, before `build.py`.

## Patches of older builds
`py -3.11 tools/vcdiff.py encode SRC TGT PATCH` / `decode SRC PATCH OUT` — xdelta3-format
(VCDIFF) patches; encode verifies the round trip. See `work/output/patches/README.md`.
Not yet cross-checked with the official xdelta3 binary (not installed here).

## Not built yet (from debug_tools_guide.md)
Savestate reader, function tracer, safe halt, hot reload of MSG text into RAM. Workaround
for hot reload: rebuild (≈ 1 min) and replay the scene; text-only changes keep the kernel and
blob identical only if no menu/kernel strings changed.
