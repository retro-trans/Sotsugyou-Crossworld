# Sotsugyou Crossworld (Sega Saturn, T-10503G V1.002) — data formats

All addresses are SH-2 (big-endian) unless noted. Tools named here live in `tools/`.

## Disc
- `.cue` with Track 1 MODE1/2352 data (226143 sectors) and Track 2 audio.
- Root directory only (no subdirectories). `cdimage.py` reads/writes user data and
  regenerates EDC/ECC for every written sector; a file that grows is appended at the end of
  track 1 and its directory record (both-endian LBA and size) and the PVD volume size are updated.

| File | LBA | Size | Notes |
|---|---|---|---|
| 0KERNEL.BIN | 21 | 349436 | Main program, loaded at 0x06010000 |
| KANA.FON | 205 | 4096 | 256 half-width glyphs, 8x16 1bpp, loaded at 0x00200000 |
| KANJI.FON | 207 | 249792 | 7806 full-width glyphs 16x16 1bpp (JIS order), loaded at 0x00201000 |
| SCR.MRG | 21928 | 1173504 | Scripts and messages (11 groups) |
| *_PCM.MRG | | | Voice banks, one per character letter used by `@P(X,nnn)` |

## "prs" compression (`prs.py`)
Header `prs\0`, u32le uncompressed size, u32le compressed size, 4 zero bytes. Flags are
16-bit LE words read MSB first; bit 1 = literal byte, bit 0 = back-reference of 2 bytes:
`off = ((b1 & 0xF) << 8) | b0`, `len = b1 >> 4` (0 → next byte + 15), then `len += 2`.
Quirk: the next flag word is fetched before the 16th item's data (kernel 0x06014CF6).

## SCR.MRG (`mrg.py`)
Sequence of groups, each starting on a 2048-byte boundary:
`'fp'`, u16le count, 12 zero bytes; count × 16-byte entries (name[12], 0, u24le stored size);
entry data 16-byte aligned. Every entry is a prs chunk.

The kernel table at **0x06027624** (11 × 24 bytes: name[16], u32 sector offset inside
SCR.MRG, u32 size = end of last entry rounded to 16) locates the groups:
SCDEF, SCHEDULE, SC_A … SC_G, SC_HIJKL, SC_M. Groups load to 0x00280000;
MSG files decompress to 0x00260000 (128 KB limit). `build.py` rewrites the table.

## MSG files
`msg\0`, u16le count, u16le size of string data, 8 zero bytes, count × u16le offsets,
then NUL-terminated Shift-JIS strings. One string holds several utterances separated by
`\n`; each utterance waits for a key press. Utterance syntax:
`[@P(X,nnn)]Speaker「text」` — `@P` = voice cue, 「」 speech, （） Hayato's thoughts /
narration, 『』 read-out text; rows without a speaker are narration. `~` = `@Stop()`.

## SCR files (bytecode)
Interpreter at 0x06019960, 47 opcodes (dispatch table 0x060199E0). Decoder 0x06019874:
op byte + N 16-bit LE arguments, N from the table at 0x0602A0F0.
Inline text: menu items `01 00 <s16 rel> SJIS\0` (or `00 00 ...`) and inline messages after
opcode `0x09`. Code skips strings by scanning to NUL, so a string can be rewritten in place
as long as its length stays the same (the build writes a 2-byte table code + original tail).

Useful opcodes: 8 goto, 9 menu, 14 end of script (-2 good ending, -3 normal ending, -4 game over),
15 time test, 17 set time, 34 message, 42 go to scene (high byte character, low byte number).
Endings, characters A-G: `Sx093` confession and her answer, `Sx094` epilogue (best answer), `Sx095` epilogue
(refusal; Megumi's was not seen to run). H-L have it all in `SM095`-`SM099`.
`SM064` asks whom to pursue and lists every heroine met.

## Game state (RAM)
Variables are halfwords from 0x0605259A: +0x40 month, +0x42 day, +0x44 hour, +0x46 minute,
+0x48 location, +0x52 character (0 = A … 12 = M), +0x54 scene number, +0x5E ending heroine.
`DAYnn.SCH` (one per day, 5-25): 50 locations x 24 hours starting at 06:00, each entry
(scene, character) or FFFF.
Variable 0 = balloon progress, 1-7 = affection A-G, 8 = Mika met. Story flags: one byte each from 0x0605263A.
Interpreter: state word 0x060512B0 (2 text, 4 menu, 9 waiting for a jingle), next opcode address at 0x060512AC,
script buffer at 0x00240000.

Route gates, run by `SM000`: phone invitation `Sx089` in Hayato's room from 09:00 before 18 August (Megumi before the
16th) with affection 10 or more; Shizuka also needs flag 186; Maki has no call and needs flag 150. 18 August: `SM066`,
date `Sx085`, `SM065`, or `SM062` (game over). 25 August: `SM091` needs balloon progress 20, then the race and `SM064`.

## Kernel text
Strings at 0x06020280–0x06024200, reached through 32-bit pointer words (tables at
0x0602772C, 0x0602805C quiz, 0x06028C48 chapters/menu, 0x0602986C, 0x06038268, and literal
pools). The build relocates translated strings into the VWF blob and rewrites every pointer
word listed in `kernel.json` `refs`. 0x060207C0 is the line-break (kinsoku) character table:
do not translate.

## Text engine (original)
- Formatter 0x0601675A (r4 src, r5 flags: bit0 speaker-name indent, bit1 final WaitPad)
  expands `\n` → `@WaitPad()@CLS()`, `~` → `@Stop()`, wraps at 36 half-width columns, writes
  to 0x0604EB88 (8 KB).
- Typewriter 0x06016B9C draws one glyph per frame into 4 line bitmaps
  (0x25C0A800 + n × 0x900, 288×16 4bpp, VDP1 VRAM).
- Glyph drawers: 0x06013BA4 half-width, 0x06013CDC full-width, 0x06013DA0 mixed string
  (menus, date; r6 = bitmap width, stack x, y), 0x06013B10 byte → 4bpp long.
See `docs/vwf.md` for the English replacement.

## Input
vblank routine 0x0601086E stores pad data: port 1 at 0x06041D1C (+0 raw, +2 held,
+6 pressed …), copied to 0x06041D3C each frame. SBL bit values: RIGHT 0x8000, LEFT 0x4000,
DOWN 0x2000, UP 0x1000, START 0x0800, A 0x0400, C 0x0200, B 0x0100, R 0x80, X 0x40,
Y 0x20, Z 0x10, L 0x08.

## Images
Image archives have no header of their own. `0KERNEL.BIN` holds a directory at 0x06026BD4:
24-byte entries `name[16], u32 sector (2048-byte units), u32 size`; a new archive's list starts
where the sector drops back to 0 (OTHER_CG.MRG, then PP.MRG, then the SCR.MRG groups).
`gfx.directory()` reads it.

| Archive | Content | Format |
|---|---|---|
| OPDC.MRG | opening frames + title (16 × 320×240) | `DC` image |
| EDDC.MRG | ending: 16 staff-roll columns (168×224) + ending CGs | `DC` image |
| EVDC.MRG | event CGs (207) | `DC` image |
| DC.MRG | character sprites (103) | `DC` image |
| PP.MRG | backgrounds, maps, GAME OVER, `fin`, `OSHIMAI.PP` (The End) | `PP` image |
| OTHER_CG.MRG | FLAME/MAP_ICON/SHOPRO.SCG (4bpp UI parts), OMAKE0-7.SCG, SHGAKU/PRO.PP (logos) | mixed |

- `DC` image: `'DC'`, BE16 width, BE16 height, then raw 16-bit pixels (bit 15 set, B5 G5 R5 from
  the top bit down to bit 0). Entries start on 2048-byte boundaries.
- `PP` image: `'PP'`, BE16 width, BE16 height, 256 × 16-bit palette, then 8-bit pixels
  (pixel data at +0x206).
- `OMAKE*.SCG` are loaded straight into VDP1 RAM (0x25C1B000) by the bonus menu; they are
  jigsaw-puzzle pieces cut from character art (16-bit, 0 = transparent, varied piece widths).
  Layout: 70 pieces, kernel tables 0x060286BC (12 bytes: mode, w, h, 0, u32 offset) and 0x06028A04
  (8 bytes: frame, 0, x, y); `tools/puzzle.py` assembles and patches them. The table at 0x06037F6C next to it lists the bonus audio (`BNS_PCM.MRG`:
  PROLOG/ACT1-4/EPILOG.AIF).

`gfx.py list|sheet|png` dumps them; `gfxpatch.py` writes the English versions (see
`docs/graphics.md`).

## Left on purpose
- `060207C0`: line-break (kinsoku) character table, not displayed.
- `06020868`: the file name OPDC.MRG.
- `06029F07`: a message about saving extras; no pointer to it was found, so it appears unused.

`tools/discaudit.py` checks a built disc for any other live Japanese text.
