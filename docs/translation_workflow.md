# Translation workflow

Follows `BASE_RULES.md`: translate → accuracy review → editorial review (clarity, character
voice) → proofreading. Japanese stays in local working files only; git gets the
`*.en.json` copies from `tools/strip_jp.py`.

## Files
- `work/translation/en/msg/<GROUP>/<FILE>.json` — dialogue rows (35,294).
- `work/translation/en/menu.json` — SCR menu / inline strings (301, all drafted in v0.1.0).
- `work/translation/en/kernel.json` — program strings (quiz, title menu, places, game over).
- `work/glossary/characters.json`, `speakers.json`, `terms.json` — names and terms (with sources).

## Row model (dialogue)
`id` = `FILE.MSG#string.line`. The build composes the visible line:
`voice cue` + `speaker (speakers.json)` + `0x01` + bracket + `en` + bracket.
So **`en` holds only the inner text**:
- 「…」 speech → the build adds `"…"`.
- （…） Hayato's thoughts → the build adds `(…)`.
- 『…』 read-out text → the build adds `'…'`.
- No bracket and no speaker (narration, or a line whose 「」 is inside the text) → `en` is
  the full line; keep quotes that appear in the Japanese.
- INLINE rows (`tr_io.py dump` marks them): the whole visible line is `en`.
A row is one utterance (one key press). One row in, one row out; never merge or split.

## Style
- Spoken, natural American English. Keep each character's voice (see characters.json):
  Kiyomi rough/tomboyish, Reiko haughty-refined, Saori casual Kansai flavor (no phonetic
  dialect spelling), Cindy mixes English, Mami childish, Shizuka polite, Megumi's grandfather
  gruff old-man speech.
- Given name first. Honorifics dropped except where they carry meaning; "Unc" for 叔父キ in
  Hayato's speech, "my uncle" in narration.
- Restore dropped subjects/objects. Do not soften rude or blunt lines.
- Never assume a gender that the sources/corpus do not show; check characters.json.
- Forbidden in `en`: `~`, `@`, control characters, Japanese. Use `...` for ……, `--` for ——.
- Width is not limited by bytes; long lines wrap and scroll. Menu items must fit 88 px
  (`textcheck.py` reports it).

## Tools
```
py -3.11 tools/tr_io.py dump SM060,SM067 slice.txt     # id, speaker, bracket, jp, en
py -3.11 tools/tr_io.py apply slice_en.txt [status]    # 'id<TAB>en' lines
py -3.11 tools/textcheck.py --list                     # coverage + problems
py -3.11 tools/textcheck.py preview SM060.MSG#8.0      # render as in game
py -3.11 tools/build.py 0.x.y                          # build image in work/output
py -3.11 tools/strip_jp.py                             # before any commit
```
`status`: draft → reviewed → edited → final.

## Translation memory (how v0.2.0 was translated)
```
py -3.11 tools/tm.py make 800      # distinct untranslated lines -> tm/batch_NNN.jp.txt (+ context)
py -3.11 tools/tm.py check NNN     # validate tm/batch_NNN.en.txt
py -3.11 tools/tm.py apply NNN     # copy to every row with the same line
py -3.11 tools/normalize.py        # glossary term fixes (work/glossary/normalize.json)
```
Agent brief: `docs/translation_agent_brief.md`. Review notes: `tm/review_notes.txt`.
Per-row overrides in the msg JSON: `spk` (speaker shown), `note`.

## Slicing for parallel work
80-row slices in file order (`tr_io.py dump` per file group). Each translator reads the
neighbouring slice for context and reports rows examined vs rows in slice. Names are fixed
afterwards by script from the glossary, not by hand.
