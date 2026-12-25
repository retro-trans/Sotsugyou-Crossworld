# Graphics with Japanese text

Survey of every image archive (contact sheets in `work/ui/gfx/`), what was changed and what was
left as artwork. Changed images are patched in place by `tools/gfxpatch.py` (same file sizes,
same image sizes); `py -3.11 tools/gfxpatch.py preview` writes before/after sheets to
`work/ui/gfx/en/`. `build.py` puts the patched archives on the disc.

## Changed
| Where | What | English |
|---|---|---|
| OPDC.MRG images 14-15 (title screen) | copyright line with katakana company names | `©1995,1996 SOFIX/E3 STAFF` / `©1996 MARCUS/SHOGAKUKAN PRODUCTION`; background rebuilt from the rows around it, original ink colour |
| EDDC.MRG images 0-15 (ending staff roll) | roles and names, Japanese | text in `work/translation/en/gfx/credits.json`, Arial 11 px, white on the original black (0x8000), each column centred where the Japanese sat |
| PP.MRG `OSHIMAI.PP` | おしまい card after an ending | "The End", drawn with the picture's own palette |

## Series logo (v0.6.0, `tools/logo.py`, `tools/puzzle.py`)
卒業 becomes "Graduation" in the original colours; "Crossworld" is untouched.

| Where | What |
|---|---|
| OPDC.MRG images 14-15 | title screen logo; sky rebuilt behind it, same gradient and drop shadow |
| PP.MRG `DAN2.PP` | menu wallpaper, every repeat of the logo (repeat steps (87,23) and (-38,81)) |
| OTHER_CG.MRG `OMAKE0-7.SCG` | small logo on the eight bonus jigsaw pictures, written back piece by piece |
| OTHER_CG.MRG `MAP_ICON.SCG` icon 5 | 庵 (Choju-an) -> SO/BA |

## Signs redrawn in English (since v0.5.0, `tools/signs.py`)
Only the lettering is erased; people, leaves and poles in front stay in front. Preview:
`py -3.11 tools/signs.py preview` -> `work/ui/gfx/en/signs_*.png` (before | after).

| Picture | Japanese | English |
|---|---|---|
| OPDC 3 (opening street) | 歩行者天国 board; red 進 sign | PEDESTRIANS ONLY; SHIN |
| EVDC 1 | student card 生徒証, 新井 | STUDENT ID, ARAI |
| EVDC 55, 150 | 卒業式 banner | GRADUATION |
| EVDC 60, 192 | poster もう | Already |
| EVDC 79 | パソコン, オーディオ | COMPUTERS, AUDIO |
| EVDC 136 | 入口 | ENTER |
| EVDC 142 | 佐渡 poster | SADO |
| EVDC 156 | 大正 | TAISHO |
| EVDC 158 | soba menu strips | EGG SOBA, TEMPURA, MOCHI, OKAME |
| EVDC 161, 162, 195 | 北口, destinations, 精(算), スポーツ用品 | NORTH (above EXIT), CENTRAL PARK, NORTH ST SHOPS, FARE, SPORTS |
| EVDC 165, 166 | たこ焼き stall, 四〇〇, えん, apron | TAKOYAKI (mirrored in 166, seen from behind), 400, YEN, TAKO |
| EVDC 165 | flags 大阪焼, たこ | OSAKA YAKI, TAKO |
| EVDC 204 | 日立ル... neon | HITACHI |
| EDDC | 33 small sepia copies of the pictures above | carried over by downsampling (mostly too small to read) |
| DC 93, 102 | jacket 新井モ..., class book 出席簿 | ARAI, ROLL |
| BG_A00A/B | 清華学... gate plaque | SEIKA |
| BG_A05A/B | 本元町駅; 中華... (day) | STATION; CHINESE |
| BG_A06A/B | ジュラシックパーラー | JURASSIC PARLOR |
| BG_B00A | soba shop curtain | SOBA |
| BG_C00A/B | ...街飯店; gate plaque (blurred) | DINING; CHINATOWN |
| BG_E01A/B | shrine gate plaque (blurred) | SHRINE |
| BG_E06A/B | café door plaque (blurred) | OPEN |
| BG_D00A/B | 新井モーターズ sign and awning | ARAI MOTORS, ARAI |
| BG_D01A/B | ラーメン天..., 一風堂, their curtains | RAMEN, IPPUDO |
| BG_F01A/B | clinic board | SHIBA CLINIC |

Shortened to fit: the second destination on each side of the station sign, the ramen shop's own
name, "Honmotomachi" on the station, "yaki" on the apron. Readings partly inferred from a few
pixels: North St Shops, the café door plaque (the board beside it already says "open"), the soba menu strips, 進, SPORTS, CHINESE.
The gate and shrine plaques cannot be read; the wording comes from the script, which names the
places Chinatown and Samidare Shrine.

## Unreadable lettering smoothed out (v0.8.0, `tools/signs.py`)
Up to v0.7.0 this small lettering was left as original artwork. It is blots of 3-5 pixels per
character, so most of it has no recoverable wording. v0.8.0 removes it instead of inventing English:
`wipe` fills the strokes with the sign's own colour, `smear` averages them into plain lines (small
print, notices, price cards). v0.7.0, with the original artwork, is kept as a patch in
`work/output/patches/`.

Three signs turned out to be identifiable from the sharper night pictures plus the script, and got English:

| Picture | Japanese | English | Support in the script |
|---|---|---|---|
| BG_C00A/B tall banner | 飲茶... | DIM SUM | "dim sum specialty shops" |
| BG_D02A/B pink sign | スナック | SNACK | "There's a snack bar" |
| BG_A08A/B stall | たこ焼き | TAKO | "a takoyaki stand" |

Smoothed:
- OPDC 3: bar board, lanterns, shop flags, small shop signs, small print on the street board.
- EVDC 1 student card small print; 23 painting label; 67 banners on the far building; 132 butcher's
  price cards and notices; 133 a fragment of one character; 142 poster small print; 156 a distant
  vertical sign; 201 departure board. The staff roll copies of 67 and 201 follow.
- BG_A04 notices; A05 noodle shop curtain (day); A08 shopfronts; B00 standing sign, B00C wall menu; B01 sandwich
  boards; C00 pole banners and small signs; D00 two tall signs and the small signs beside the motorcycle shop; D01 vertical
  sign, white sign, boards and old strokes above RAMEN and IPPUDO; D02 bar signs and awning; D03 notice;
  F01 last line of the clinic board; F02C notices and posters; G02 one trackside board.
- BG_F01B: SHIBA CLINIC moved by 2 px so it sits on the night picture's board.

Not Japanese, unchanged: the café chalkboard in BG_E06 (Hayato says in the script that it is in a
foreign language he cannot read), the bar poster in BG_D03C and "Cafe" in BG_B00 (Latin letters), the
trackside MOTOR / DINO banner, and book spines, dials and other marks that are not lettering.

No Japanese: maps, UI graphics, GAME OVER, `fin`, SHOGAKUKAN PRODUCTION logo, the other sprites.

## Staff roll readings
No English credit list could be read (MobyGames is behind a bot check, Sega Retro refused the
fetch), so names are romanized from standard readings. Character names in the cast follow the
glossary; actors' names are also our own romanizations from
standard readings, not checked against a published source.

Uncertain readings (check against a published credit list if one becomes available):
- 鹿妻秀行 Hideyuki Kazuma, 稲妻號 Go Inazuma (pen name), 播磨焼男 Yakio Harima,
  西田寛治 Kanji Nishida, 大坂城子 Shiroko Osaka, 石崎公朗 Kimiaki Ishizaki,
  大常昌文 Masafumi Otsune, 陣羽猛秀 Takehide Jinba, 萩森侚子 Junko Hagimori,
  南場千絵子 Chieko Nanba, 嶋方淳子 Junko Shimakata.
- つつがむ氏敏郎 and こがねむ氏明 are pen names punning on つつがむし / こがねむし:
  rendered Toshiro Tsutsugamushi and Akira Koganemushi.
- アトリエブーカ Atelier Bouca, 童夢 Dome, ウエストン Weston, イースリースタッフ E3 Staff.
- 製作進行 = Production Manager; 移動マップデザイン = Map Design; ボーナストラック is shown as a
  section heading (Bonus Track) above the sound-effects credits, as in the original layout.

Checked in the emulator (v0.4.0, `tools/jump.py`): title screen, staff roll, `fin` and The End
card.
v0.5.0: every event picture with a changed sign, all 78 backgrounds, both changed sprites, the
opening street and one full staff roll viewed in the running game (`0601BEA4` viewer).
v0.6.0: title screen, wallpaper, a bonus jigsaw filling in, map icon, gate, shrine, café door and
both stall pictures viewed in the running game.
v0.8.0: all 83 backgrounds, all 207 event pictures and the opening frames looked through again with the
changes applied; all 82 backgrounds of the viewer, the 8 changed event pictures and the whole opening
viewed in the running game. The two changed staff roll copies were not viewed in the running game.
