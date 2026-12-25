# Changelog

## 0.8.0 public release — 2026-12-26
First public release. The disc is byte for byte the local test build 0.8.2 described below, so it includes the
save fix of 0.8.1 and the new font of 0.8.2. The local test builds 0.1.0 to 0.8.2, one of them also numbered
0.8.0, were never published. The next version will be 0.8.3 or higher.

## 0.8.2 — 2026-12-26 (local test build, not released)
New text font: Fusion Pixel 12px, the same one the Eberouge project uses.

### Changed
- Dialogue, menus, date display and all other text drawn by the game use Fusion Pixel 12px (proportional,
  Latin, release 2026.11.10, SIL Open Font License 1.1) instead of the game's own trimmed 8x16 font. Letters are
  smaller, so some lines and pages break in different places. No wording changed. Pictures are unchanged.
- The space is 4 px as before (the font's own is 6 px, Eberouge uses 3 px).

### Tools
- `font.py init` builds the font from `tools/fonts/fusion-pixel/` (TTF and licences included). The old
  font is kept as `tools/patch/font_en_original.png/json`.
- `unpack.py`: copies the needed game files out of the original disc, so a fresh clone can be built.
- `strip_jp.py restore` also restores `disc_text.json`.
- `vwf.s`: `W` is 9 px wide; its last column is glyph 0x7F, drawn in a second pass.

### Verified
- `textcheck.py`: no problems (menu widths, 3-row boxes). `integrity.py`: 0 problems. `discaudit.py`: 0 live
  Japanese strings.
- Emulator (Ymir 0.3.3): one minute of automatic play from New Game through 6 scenes; `W` tested in menu and
  dialogue with injected text.
- A clean copy of the published files plus the original disc rebuilds this version byte for byte.
- Not tested: real Saturn hardware, full routes with the new line breaks.
- v0.8.1 stored as a patch in `work/output/patches/`.

### Real hardware notes
- No new memory areas or VRAM access types. `W` takes two glyph draws instead of one and 20 more bytes of stack.
- Emulator save states made on older builds must not be used with this one (old code and file table in RAM).
  In-game saves are not affected by the change.

## 0.8.1 — 2026-12-25 (local test build, not released)
Starting the game no longer erases the Saturn's saves.

### Fixed
- A bug in the original game: its startup code writes to the internal save memory (`0x00180000`) and breaks
  the format mark. The BIOS then reformats that memory at the next power-on, so every save on it was
  lost, this game's own included. The Japanese disc does the same. The write is removed (one instruction at
  `0x06010188`). All builds up to 0.8.0 have the bug.

### Verified
- Only that instruction differs from 0.8.0 (plus the sector's checksum).
- `discaudit.py`: 0 live Japanese strings. `integrity.py`: 0 problems. `textcheck.py`: no problems.
- Emulator (Ymir 0.3.3, BIOS 1.01): saved to File 1 from Hayato's room, power off, start again, loaded
  through Continue. Save memory unchanged across the restart; a Super Robot Wars F save on it survived.
- Emulator (Ymir 0.4.3, BIOS 1.00): this game, then Super Robot Wars F; both saves still there.
- Not tested: real Saturn hardware, saving to a cartridge.
- v0.8.0 stored as a patch in `work/output/patches/`.

### Real hardware notes
- The removed instruction only cleared bits in save memory; its result was not used. Whether the original
  damages saves on a real Saturn is not known.

## 0.8.0 (local) — 2026-12-22 (local test build, not released)
The last Japanese lettering found in the pictures is gone. Text and program are the same as in 0.7.0.

### Graphics
- Small lettering that cannot be read is smoothed out in the opening street, 8 event pictures and the
  town backgrounds, instead of being left as original artwork. Full list: `docs/graphics.md`.
- New English signs: DIM SUM (Chinatown), SNACK (bar alley), TAKO (food stall). The readings are partly
  inferred from the strokes and from what the script says about those places.
- SHIBA CLINIC sits correctly on the night picture's board.
- To keep the original artwork for the unreadable lettering, use v0.7.0.

### Tools
- `signs.py`: `wipe` and `smear`.

### Verified
- `discaudit.py`: 0 live Japanese strings. `integrity.py`: 0 problems. `textcheck.py`: no problems.
- Compared with v0.7.0, only PP.MRG, EVDC.MRG, OPDC.MRG and EDDC.MRG differ.
- Emulator: every background, the 8 changed event pictures and the whole opening; 8 minutes of
  unattended play from New Game (13 scenes, 374 texts, no stall, no box over three rows). The play test ran
  before the last sign fixes in BG_D00.
- Not tested: the endings were played on 0.7.0 and not repeated; a natural run to an ending; real
  Saturn hardware.
- v0.7.0 stored as a patch in `work/output/patches/` (rebuilds the disc byte for byte).

### Real hardware notes
- Pictures are patched in place: same file sizes, disc positions, image sizes and palettes.

## 0.7.0 — 2026-12-22 (local test build, not released)
Long lines wait for the player, short replies fit their scene, and every ending was played.

### Text
- 1,134 dialogue lines were too long for the three-row box and scrolled off unread. They now stop for
  a button press and continue on a cleared box.
- 139 lines corrected, nearly all short replies. Identical Japanese lines shared one translation, which was wrong for
  replies that depend on the line before ("How?" for "Why?", "Work for what?" for "What do you mean?").
- Four lines with a sound effect got back their stop code (SA016A, SA016D, SA018A, SA018D).

### Tools
- `paging.py` (page breaks), `integrity.py` (built disc against the original), `ctxfix.py` (context
  fixes), `autoplay.py` (unattended play), `scrdis.py` (script disassembler).

### Verified
- `discaudit.py`: 0 live Japanese strings. `integrity.py`: 0 problems, 47,248 box pages, none over three rows.
- Emulator: Kiyomi's story from 16 August through the balloon race and the island, then the confession
  to Reiko, her epilogue, the staff roll and the opening again.
- Emulator: the finales of Shizuka, Mami, Yurika, Maina, Maki and Megumi (invitation or 17 August, date, balloon
  race, island, confession, epilogue, staff roll), and the best endings of Kiyomi, Reiko, Mika, Misako, Saori and Cindy.
- Emulator: the three lesser answers of all twelve heroines (36 runs). No box over three rows in any of these runs.
- All of these were played by `autoplay.py` with the calendar, affection, balloon progress and story flags set in RAM.
  The six finales and six best endings ran before the last 11 lines were corrected; the 36 lesser endings ran after.
- A 25-second wait on Mami's "..." in the crash scene (SC091) is in the original too: same line, three runs on each disc.
- 5 to 17 August were played in separate runs on earlier 0.7.0 builds, not every event in them.
- Not tested: a natural run without RAM changes to an ending, real Saturn hardware.
- v0.6.0 stored as a patch in `work/output/patches/`.

### Real hardware notes
- The page break is handled inside the English text engine; it uses the game's own wait and clear
  commands. No new memory area is used.

## 0.6.0 — 2026-12-22 (local test build, not released)
The series logo is now in English, and a second pass over small lettering.

### Graphics
- 卒業 -> "Graduation" on the title screen, the menu wallpaper and the eight bonus jigsaw pictures.
- Map icon of Choju-an -> SOBA.
- New signs: Chinatown gate, shrine gate, café door, two flags at the takoyaki stall, the apron in
  the second stall picture; leftover strokes on the mechanic's jacket removed.
- Lettering that cannot be read even enlarged is unchanged and listed in `docs/graphics.md`.

### Tools
- `logo.py`, `puzzle.py`; `OTHER_CG.MRG` is now patched as well.

### Verified
- `discaudit.py`: 0 live Japanese strings.
- Emulator: title, wallpaper, one bonus jigsaw, map icon, all new signs.
- Not tested: a full heroine route, real Saturn hardware.
- v0.5.0 stored as a patch in `work/output/patches/`.

### Real hardware notes
- Pictures are patched in place: same file sizes, disc positions, image sizes and palettes.

## 0.5.0 — 2026-12-22 (local test build, not released)
Signs drawn into the pictures are now in English.

### Graphics
- Readable Japanese lettering redrawn in the opening, 16 event pictures, 15 backgrounds and
  2 character sprites, plus 33 small copies of those pictures in the staff roll. Full list with
  the English used: `docs/graphics.md`.
- Left unchanged and listed there: the 卒業 Crossworld logo and its wallpaper, one map icon, and
  lettering too small or blurred to read in Japanese.

### Tools
- `signs.py`: erases and redraws lettering on a sign; `gfxpatch.py` applies it during the build.
  `DC.MRG` and `EVDC.MRG` are now patched as well.

### Verified
- `discaudit.py`: 0 live Japanese strings.
- Emulator: opening, all backgrounds, all changed event pictures and sprites, one staff roll.
- Not tested: a full heroine route, real Saturn hardware.
- v0.4.0 stored as a patch in `work/output/patches/`.

### Real hardware notes
- Pictures are patched in place: same file sizes, disc positions, image sizes and palettes.

## 0.4.0 — 2026-12-22 (local test build, not released)
Program text that earlier builds left in Japanese.

**Correction:** 0.2.0 and 0.3.0 were described as fully translated, but 42 program strings were
still Japanese. `extract_text.py` only scanned one block of the kernel and skipped strings made
of half-width katakana only, so they never appeared in the coverage count.

### Translation
- 20 save / backup-memory messages, 11 settings descriptions, 11 half-width strings (place
  names, the "Cartridge" choice, the "Char No" viewer label, the save comment shown in the
  Saturn's memory screen).
- The three disc information files (`SCW_ABS/BIB/CPY.TXT`; only visible on a PC).
- Place names in the map lists and menus now match the dialogue (Choju-an, Komarusaka,
  Think 1215): the 0.2.0 consistency pass had only covered dialogue.
- Location banner "This is %s." -> "Location: %s"; voice-viewer names shortened to first names,
  and some map entries shortened, to fit their boxes.

### Tools
- `discaudit.py`: scans a built disc for live Japanese text, independent of the extracted lists.
- `jump.py`: runs a kernel routine from the title menu in the emulator (RAM only).
- `extract_text.py` scans the whole kernel; `normalize.py` covers menus and program text;
  `textcheck.py` checks program menu widths and message rows; `emu.py` screenshots retry while
  the file is still being written.

### Verified
- `discaudit.py`: 0 live Japanese strings (v0.3.0: 44). Images and voice are not covered.
- Emulator, by jumping to the routine: staff roll and "fin", The End card, game over, some map
  destination lists, settings, viewer, long save messages, location banner, and saving a file
  and loading it back.
- Not tested: a full heroine route, real memory-error conditions, real Saturn hardware.
- v0.3.0 stored as a patch in `work/output/patches/`.

### Real hardware notes
- Same relocation method as before; save file name, size and format are unchanged. The save
  comment is now ASCII "CROSSWORLD" (10 characters, the field's maximum).

## 0.3.0 — 2026-12-17 (local test build, not released)
Second review of uncertain lines; images with Japanese text translated.

### Translation
- Second review of the ~370 rows the translators flagged (puns, idioms, unclear references):
  123 lines changed, 182 rows after propagating to identical lines. Main fixes: reversed
  "Motors" joke (SA020A), "dropping by" (SC029A), the bear uncle (SC008A), a backfired-remark
  idiom (SD030D), puns rebuilt in English (Kamatari/katamari, healthy/Tennessee, hornet's
  nest, plain/plane, wrong-proverb gags), ungrounded "he"/"the guy" for passers-by removed.
- SG002A#7.0: Nishikawa and Megumi are the friends (was reversed).
- SF094A#0.10: "That's what he said" → "That's what Osamu said" (gender not stated).
- Open questions logged in `work/translation/en/tm/review_notes.txt`.

### Graphics (`tools/gfxpatch.py`, `docs/graphics.md`)
- Ending staff roll (16 images) in English; readings without a published source are listed in
  `docs/graphics.md`.
- "The End" card (`OSHIMAI.PP`).
- Title screen copyright line romanized.
- All image archives surveyed and documented (DC/PP formats, kernel archive directory,
  OMAKE = jigsaw pieces). Shop signs in backgrounds, the title logo and map icons are kept.

### Tools
- `gfx.py` (DC/PP decoders, archive directory), `gfxpatch.py`, `review.py`.

### Verified
- Emulator: boot, title screen (new copyright), title menu, quiz, first dated scene.
- Patched archives on the disc match `gfxpatch.py` output byte for byte. Staff roll and
  The End card not seen in game (they need a finished route).
- v0.2.0 stored as a patch in `work/output/patches/`.

## 0.2.0 — 2026-12-16 (local test build, not released)
Full script translated.

### Translation
- All 35,294 dialogue rows translated (23,375 distinct lines in 37 batches; repeated lines
  share one translation). Each batch: translation, accuracy re-read, editorial/proofreading
  re-read, then `tm.py check` (completeness, forbidden characters, bracket rules).
- Name/term consistency pass (`tools/normalize.py`, rules in `work/glossary/normalize.json`):
  Honmotomachi, Choju-an, Golden Alley, Komarusaka, Sakuratei, Sylphide, Think 1215,
  Akaishi Academy, big-bike license.
- Name forms follow the Japanese line (Kiyomi's 隼人/新條, Shizuka's 新條さん) — 8 rows fixed.
- One mislabelled speaker in the source (SM011.MSG#5.12, labelled Hayato, spoken by Osamu)
  overridden.
- Glossary: 38+ new terms; Fred = Fred Verhoeven (male); Ryu = Megumi's younger brother (male);
  Misako is student council *vice* president; Maina's "Big Brother Osamu".
- 21 menu items shortened to the real 80-px menu width (e.g. "Window display" → "Display").
- Kernel: time format string (060231d4) and remaining place names translated.

### Tools
- `tm.py` (translation memory batches), `normalize.py`, `vcdiff.py` (xdelta3-format patches),
  `extract_text.py` snaps kernel strings to their referenced start.
- `textcheck.py` menu width limit corrected to 80 px (measured in game).
- Build: accented Latin letters fall back to plain ASCII.

### Verified in emulator (Ymir)
Title, quiz, opening, first scenes (wrap, scroll, speaker column), free-roam command menus,
Move → Fieldscape location banner. Not yet played through any heroine route in game.

### Output
`work/output/Sotsugyou Crossworld (English v0.2.0).cue`; v0.1.0 kept as a patch in
`work/output/patches/`.

## 0.1.0 — 2026-12-16 (local test build, not released)
First build: the English text engine works end to end; translation has started.

### Tools
- Disc/archive toolchain: `cdimage.py` (MODE1 sectors with EDC/ECC, file relocation),
  `prs.py` (game's LZ compressor/decompressor, verified on all 1441 chunks), `mrg.py`
  (SCR.MRG groups, byte-identical rebuild), `sh2dis.py`, `sh2asm.py`, `xref.py`.
- `extract_text.py`: 35,294 dialogue rows, 301 menu strings, 336 kernel strings.
- `build.py`: font, text, blob, kernel hooks, SCR.MRG rebuild, disc image; `--fill-test`
  scene-locator build.
- Debug tools (`docs/debug_tools.md`): portable muted Ymir, RAM access, pad injection hook,
  screenshots, title-menu navigation, `textcheck.py` coverage/validation/preview.
- `tr_io.py` slice dump/apply, `strip_jp.py` git-safe copies, `.gitignore`.

### Text engine
- Variable-width font with proportional ASCII trimmed from the game's own 8×16 font.
- New formatter: pixel word wrap (288 px rows), speaker-name column with hanging indent,
  table codes for SCR strings; typewriter and menu drawers draw at any pixel position.
- Japanese text still renders (untranslated lines stay readable).

### Translation
- Glossary: 25 characters (wiki + game-text sources), 76 speaker labels, 24 terms.
- All 301 menu strings and 326 kernel strings (title menu, options, quiz questions, places,
  game-over messages) drafted.
- Opening chain SM060 / SM067 / SA081A / SM080 (139 rows) translated and reviewed.

### Known issues
- Graphics with Japanese text are untouched.
- 2 kernel strings without a direct pointer are untranslated (`060231d1` time format).
- Not tested on real hardware.
