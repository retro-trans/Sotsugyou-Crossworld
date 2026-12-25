# English text engine (VWF)

Source: `tools/patch/vwf.s` (assembled by `tools/sh2asm.py` from `tools/build.py`).
Font: Fusion Pixel 12px proportional Latin (OFL 1.1, `tools/fonts/fusion-pixel/`), converted by
`tools/font.py init` to `tools/patch/font_en.png` + `font_en.json` (edit there).

## Where the code lives
The blob (code + width table + English menu/kernel strings) is written into **KANJI.FON**
at file offset `VWF_BASE - 0x00201000` = 0x2F000. The game loads the whole font at boot to
0x00201000, so the blob sits at **0x00230000** in LOW work RAM. Only level-2 kanji glyphs
are overwritten (17 rare kanji, 47 uses, all in lines that get translated). File sizes on
disc do not change. Budget: up to 0x0023CFC0 (≈ 53 KB; v0.1.0 uses 17 KB).

## Kernel hooks (0KERNEL.BIN, patched in place by build.py)
| Address | Original | Patch |
|---|---|---|
| 0x0601675A | formatter entry | `mov.l @(lit),r0; jmp @r0; nop` → `vwf_fmt` |
| 0x06013DA0 | mixed string drawer entry | same jump → `vwf_str` |
| 0x06016CA8 | literal 0x06013BA4 (typewriter half-width draw) | `vwf_tw_draw` |
| 0x06016CA4 | literal 0x06013CDC (typewriter full-width draw) | `vwf_tw_fw` |
| 0x06010188 | `mov.w r0,@r3` (r3 = 0x00180000, save memory) | `nop`: fixes the save-wiping bug of the original, see CHANGELOG 0.8.1 |
| pointer words in `kernel.json` refs | Japanese strings | relocated English strings |
| 0x06027624 table | SCR.MRG group sectors/sizes | rebuilt archive |

## Routines
- `vwf_glyph` — draws an 8×16 glyph at any pixel x into a 4bpp bitmap. Pixels left of x in
  the first 8-px cell are kept, the rest of that cell and the next cell are replaced, so
  left-to-right text gives the same result as the original "write" drawer (no stale pixels
  when a menu redraws). Never writes past the end of a row.
  `W` is 9 px wide: column 9 is stored in the unused glyph 0x7F and drawn by a second pass at x+8.
- `vwf_fmt` — replacement formatter. Word wrap at `LINEW` = 288 px using the width table,
  speaker column: byte `0x01` after the name moves the pen to `NAMECOL` = 56 px (or the next
  8-px step after a long name, max 120) and sets a hanging indent. Pen positions are passed
  to the typewriter as bytes `0x10+n` (x = 8n). `0x02 nn` / `0x03 nn` switch to English
  table string nn / 255+nn. `0x04` = page break: `@WaitPad()@CLS()`, then the hanging indent
  again. The build puts it into every utterance longer than 3 rows (`tools/paging.py`), at a
  sentence end if possible, then a comma. It replaces a space, so text sizes do not change. Keeps `@cmd()`, `@@`, `~`, `\n` semantics of the original.
- `vwf_tw_draw` / `vwf_tw_fw` — typewriter glyph hooks keeping a pixel pen (`vwf_x`),
  reset whenever the typewriter starts a row (its column counter is 0).
- `vwf_str` — proportional menu/date drawer with the same wrap rule as the original and the
  same table codes. Full-width (Japanese) characters still draw at 8-px alignment.

## Text encoding used by the build
ASCII as is; `@` is doubled; `~` and control bytes are dropped from translations; any other
character is encoded as Shift-JIS full width (e.g. ♪). Byte 0x01 = end of speaker name,
0x04 = page break.
SCR menu strings are replaced in place by `02 nn` / `03 nn` + the untouched original tail,
so script offsets never move.

## Real-hardware notes
- VRAM is accessed only with aligned 32-bit reads/writes, like the original drawer (VDP1
  VRAM accepts 32-bit CPU access). No DMA, interrupts, or timing changes.
- The blob runs from LOW work RAM (0x00230000). That is slower than HIGH work RAM but still
  normal code RAM on the Saturn; the original also runs code in both areas.
- SCR.MRG grows and moves to the end of track 1 (beyond the original last sector). Burned
  discs and ODEs read it like any other file; the cue/Track 2 layout is unchanged. When
  burning, keep the cue's track layout.
- Not verified on real hardware yet.
