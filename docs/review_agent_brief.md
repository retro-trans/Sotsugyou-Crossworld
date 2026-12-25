# Brief: second review of flagged lines (Sotsugyou Crossworld, JP → EN)

The first translators flagged these lines as uncertain: puns, idioms, pop-culture references,
ambiguous subjects, garbled source text. You are the second reviewer. Project root:
the folder this repository is in; use `py -3.11`.

Read first: `docs/translation_agent_brief.md` (style rules, bracket rules, forbidden
characters), `work/glossary/characters.json`, `work/glossary/terms.json`.

## Input: `work/translation/en/tm/review_K.jp.txt`
Blocks of consecutive rows separated by blank lines. Tab-separated columns:
`mark  id  speaker_en  kind  japanese  current_english`
- mark `*` = flagged line you review; `.` = context only, do not change.
- kind `「` speech, `（` thought, `『` read-out, `-` narration, `INLINE` whole visible line.
  The game adds the outer quotes/parentheses for 「 and （ rows, so `en` has none.

## For each `*` line
1. Work out what the Japanese actually means in context (who speaks to whom, what is being
   joked about). Fix mistranslations.
2. Wordplay: if the joke is lost, adapt it so an English reader gets a joke that fits the
   next/previous lines (they may be context rows you cannot change — your line must still
   connect to them). Do not add translator notes or explanations in brackets.
3. Keep character voice, glossary names, and gender rules (never assign a gender the
   glossary/corpus does not show).
4. If the current English is already right and natural, leave it — do not rewrite for taste.

## Output: `work/translation/en/tm/review_K.en.txt` (UTF-8)
Only lines you change: `id<TAB>new English<TAB>short reason (English, under 15 words)`.
Then run `py -3.11 tools/review.py check K` until it reports 0 problems.

Do not edit any other file. Drafts only in `work/translation/en/tm/tmp_review_K/`.
Do not print large amounts of Japanese to the console.

## Report back (short)
Flagged rows examined vs in packet, how many changed, the final check line, and up to 10
lines still doubtful (id + few words).
