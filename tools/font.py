"""English proportional font for the VWF: Fusion Pixel 12px (proportional, Latin).

Same font as the Eberouge project. TTF, licence (OFL 1.1) and source: tools/fonts/fusion-pixel/.
KANA.FON holds 256 half-width glyphs (8x16, 1 bpp, 16 bytes each). The VWF draws them at any
pixel x and advances the pen by a per-glyph width. 'W' is 9 px wide: its 9th column sits in the
unused slot WIDE_SLOT and vwf_glyph (vwf.s) draws it 8 px to the right.

Editable source: tools/patch/font_en.png (16 x 16 grid of 8x16 cells, white ink on
black, 1 px grey gutters) + tools/patch/font_en.json ({"widths": {"0x41": 8, ...}}).
The font used up to v0.8.1 (the game's own, trimmed) is kept as font_en_original.png/json.

    py -3.11 tools/font.py init     create the PNG/JSON from Fusion Pixel + the original kana
    py -3.11 tools/font.py preview "Text"  render a sample to work/ui/shots/font_preview.png
"""
import json
import os
import sys

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
ORIG = os.path.join(ROOT, 'work', 'source', 'files', 'KANA.FON')
PNG = os.path.join(ROOT, 'tools', 'patch', 'font_en.png')
JSN = os.path.join(ROOT, 'tools', 'patch', 'font_en.json')
CELL_W, CELL_H, GUT = 8, 16, 1
SPACE_W = 4      # the font's own space (6) is too wide for a 288 px row
TTF = os.path.join(ROOT, 'tools', 'fonts', 'fusion-pixel', 'fusion-pixel-12px-proportional-latin.ttf')
BASELINE = 12    # row under the letters; ink spans rows 2..13
WIDE, WIDE_SLOT = ord('W'), 0x7F


def glyph_rows(font, c):
    """16 rows of glyph c as 16-bit values, leftmost pixel = bit 15."""
    rows = [font[c * 16 + y] << 8 for y in range(16)]
    if c == WIDE:
        rows = [r | font[WIDE_SLOT * 16 + y] for y, r in enumerate(rows)]
    return rows


def init():
    from PIL import Image, ImageDraw, ImageFont
    font = bytearray(open(ORIG, 'rb').read())
    ttf = ImageFont.truetype(TTF, 12)
    widths = {0x20: SPACE_W, WIDE_SLOT: 2}
    assert not any(font[WIDE_SLOT * 16:WIDE_SLOT * 16 + 16])
    for c in range(0x21, 0x7F):
        im = Image.new('1', (16, 16))
        ImageDraw.Draw(im).text((0, BASELINE), chr(c), font=ttf, fill=1, anchor='ls')
        left, top, right, bottom = im.getbbox()
        assert right <= (9 if c == WIDE else 8), chr(c)
        for y in range(16):
            r = sum(0x8000 >> x for x in range(16) if im.getpixel((x, y)))
            font[c * 16 + y] = r >> 8
            if c == WIDE:
                font[WIDE_SLOT * 16 + y] = r & 0xFF
        widths[c] = round(ttf.getlength(chr(c)))
    im = Image.new('L', (16 * (CELL_W + GUT) + GUT, 16 * (CELL_H + GUT) + GUT), 96)
    for c in range(256):
        gx, gy = GUT + (c % 16) * (CELL_W + GUT), GUT + (c // 16) * (CELL_H + GUT)
        for y in range(16):
            b = font[c * 16 + y]
            for x in range(8):
                im.putpixel((gx + x, gy + y), 255 if b >> (7 - x) & 1 else 0)
    im.save(PNG)
    json.dump({'note': 'pen advance in px per byte code; codes not listed advance 8',
               'widths': {'0x%02X' % k: v for k, v in sorted(widths.items())}},
              open(JSN, 'w'), indent=1)
    print('wrote', PNG, JSN)


def load():
    """-> (font bytes 4096, wtab bytes 256) from the editable PNG/JSON."""
    from PIL import Image
    im = Image.open(PNG).convert('L')
    font = bytearray(4096)
    for c in range(256):
        gx, gy = GUT + (c % 16) * (CELL_W + GUT), GUT + (c // 16) * (CELL_H + GUT)
        for y in range(16):
            b = 0
            for x in range(8):
                if im.getpixel((gx + x, gy + y)) >= 128:
                    b |= 0x80 >> x
            font[c * 16 + y] = b
    w = json.load(open(JSN))['widths']
    wtab = bytearray([8] * 256)
    for k, v in w.items():
        wtab[int(k, 16)] = v
    for c in range(0x10, 0x20):  # pen codes: no advance
        wtab[c] = 0
    return bytes(font), bytes(wtab)


def text_width(s, wtab):
    return sum(wtab[ord(ch)] if ord(ch) < 256 else 16 for ch in s)


def preview(text, out=None):
    from PIL import Image
    font, wtab = load()
    lines = text.split('\n')
    W = max(text_width(l, wtab) for l in lines) + 8
    im = Image.new('L', (W, 16 * len(lines) + 4), 0)
    for ln, line in enumerate(lines):
        x = 2
        for ch in line:
            c = ord(ch)
            for y, b in enumerate(glyph_rows(font, c)):
                for i in range(16):
                    if b >> (15 - i) & 1 and x + i < W:
                        im.putpixel((x + i, 2 + ln * 16 + y), 255)
            x += wtab[c]
    im = im.resize((im.width * 3, im.height * 3), Image.NEAREST)
    out = out or os.path.join(ROOT, 'work', 'ui', 'shots', 'font_preview.png')
    im.save(out)
    return out


if __name__ == '__main__':
    if sys.argv[1] == 'init':
        init()
    elif sys.argv[1] == 'preview':
        print(preview(sys.argv[2].replace('\\n', '\n')))
