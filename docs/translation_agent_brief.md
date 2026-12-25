# Brief: translate one batch of Sotsugyou Crossworld dialogue (Japanese → English)

You are translating part of a 1997 Japanese dating-adventure game (Sega Saturn,
"Sotsugyou Crossworld"). Player character: Hayato Shinjo, a 17-year-old high-school senior
spending summer in Yokohama at his uncle Soichi Kamijo's outdoor shop "Fieldscape"; he dreams
of flying like his late father, an aerobatic pilot, and flies paper airplanes. Twelve girls
from Seika Girls' High School are the heroines. Tone: light, comedic, warm, sometimes
dramatic; casual spoken teen dialogue of the 90s.

Project root: the folder this repository is in. Use `py -3.11` for Python.

## Read first
1. `work/glossary/characters.json` — names (English given-name-first), roles, personality,
   speech style, gender **with evidence**. `work/glossary/speakers.json` — speaker labels.
   `work/glossary/terms.json` — places/terms. Use these spellings exactly.
2. Your input: `work/translation/en/tm/batch_NNN.jp.txt` (NNN given in your task).

## Input format (tab separated)
`id  speaker_jp  speaker_en  kind  text`
- `kind` = `「` speech, `（` Hayato's inner thoughts, `『` read-out text,
  `-` narration / line with no speaker (keep any 「」 in it as "..." quotes in English),
  `INLINE` = translate the whole visible line exactly as shown (it may contain a name and
  brackets; turn 「」 into "...", （） into (...)),
  `CTX` = earlier lines for context only. **Do not translate CTX lines.**
- Rows are in story order inside each file (ids `FILE.MSG#string.line`; consecutive line
  numbers of the same string are one continuous exchange).
- Each line is one text box/key press. Hayato's narration in `-` rows (often starting with a
  full-width space) is first-person monologue addressed to the player.

## Output
Write `work/translation/en/tm/batch_NNN.en.txt` (UTF-8), one line per non-CTX input line:
`id<TAB>English`
- **Do not add the outer brackets.** For `「` rows write `Y-yeah!`, not `"Y-yeah!"`; for `（`
  rows write the thought without parentheses. The game adds "..." / (...) / '...' itself.
  Quotes *inside* a line are fine.
- One line in, one line out. Never merge, split, skip or reorder ids.
- Forbidden characters: `~` `@` tab, control characters, any Japanese. Use `...` for …… / …; render a drawn-out 〜/ー tail in English
  (stretched letters "Sooo hot!", or "!"), don't just drop it;
  `--` for ——, plain ASCII quotes `"` and `'`. ♪ and ♥ are allowed if the original has them.
- Line length is free (text wraps and scrolls), but keep lines natural and not padded.

## How to translate (do all three passes before finishing)
1. **Translate**: natural spoken American English. Restore dropped subjects/objects so every
   line reads on its own. Keep jokes, puns (adapt if needed), and rudeness — do not soften.
   Keep each character's voice: Kiyomi rough tomboy (uses オレ), Reiko haughty high-class
   lady, Mami childish (refers to herself as "Mami"), Shizuka gentle and polite, Misako
   prim and formal, Saori casual Kansai flavor (no phonetic dialect spelling), Cindy energetic
   with English words mixed in, Maina dreamy and polite, Yurika hyper, Mika earnest/sporty,
   Maki curt and cool, Megumi kind shrine maiden; Sadakane gruff old man; Kamijo easygoing.
   Hayato calls Kamijo "Unc" (叔父キ / おじさん) in speech; "my uncle" in narration.
   Mami calls Hayato "Shin-chan" (新ちゃん); Kiyomi usually calls him "Shinjo" (新條) — but
   always follow the name form the Japanese line actually uses (隼人 = "Hayato").
   Honorifics: drop -san/-kun normally; keep -chan in nicknames; 先生 = "Mr./Ms. X" or
   "Doctor" only when gender is known, otherwise "Teacher"/the name. 〜お嬢さま = "miss".
2. **Accuracy review**: re-read every line against the Japanese: meaning, who is speaking to
   whom, negations, tense, numbers, names. Never assume a gender the glossary or the text does
   not show — use the name or rephrase.
3. **Editorial + proofreading**: read your English as a script in order; fix stiffness,
   inconsistent terms, typos, punctuation, repeated lines that should read identically.

Then run `py -3.11 tools/tm.py check NNN` and fix everything it reports until it says
0 missing, 0 unknown ids, 0 problems.

## Temporary files
Other translators run at the same time. Put any scratch/draft files ONLY in your own folder
`work/translation/en/tm/tmp_NNN/` (create it); never use shared temp names or other folders.

## Do not
- Edit any other file (no JSON, no glossary, no tools). Do not run `tm.py apply`.
- Print large amounts of Japanese to the console.

## Report back (short)
Rows examined vs rows in batch (non-CTX), the final `tm.py check` line, any glossary gaps or
names you had to decide (e.g. a new character's reading), and lines you are unsure about
(ids only, with a few English words why).
