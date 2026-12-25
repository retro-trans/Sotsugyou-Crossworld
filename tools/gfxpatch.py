"""English versions of images that contain Japanese text.

    py -3.11 tools/gfxpatch.py preview      -> work/ui/gfx/en/*.png (before/after sheets)

build.py calls patched_files() and writes the results onto the disc.
Everything is patched in place: same file sizes, same image sizes, same offsets.

  EDDC.MRG  images 0-15   ending staff roll, 168x224 raw RGB555 ('DC' header)
            text from work/translation/en/gfx/credits.json
  PP.MRG    OSHIMAI.PP    "The End" card shown after an ending, 320x240 8bpp + palette
  logo.py: the series logo on the title screen, the menu wallpaper (PP DAN2) and, through
            puzzle.py, the bonus jigsaw pictures; puzzle.py also redraws one map icon (OTHER_CG)
  signs.py: signs inside backgrounds (PP), opening frames (OPDC), event pictures (EVDC),
            character sprites (DC) and the
            small sepia copies of those pictures in the staff roll (EDDC)
"""
import json
import os
import struct
import sys

import numpy as np
from PIL import Image, ImageDraw, ImageFont

sys.path.insert(0, os.path.dirname(__file__))
import gfx  # noqa: E402
import signs  # noqa: E402
import logo  # noqa: E402
import puzzle  # noqa: E402

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
FILES = os.path.join(ROOT, 'work', 'source', 'files')
CREDITS = os.path.join(ROOT, 'work', 'translation', 'en', 'gfx', 'credits.json')
FONT = 'C:/Windows/Fonts/arial.ttf'
FONT_B = 'C:/Windows/Fonts/arialbd.ttf'

BG = 0x8000             # staff roll background (black, MSB set like the original)
PITCH_ROLE = 15         # role line -> first name
PITCH_NAME = 12         # name -> name
GAP = 22                # last line of a block -> next role line
CW = 168
CH = 224


def font(size, bold=False):
    return ImageFont.truetype(FONT_B if bold else FONT, size)


def fit(draw, text, size, maxw, bold=False):
    while size > 7:
        f = font(size, bold)
        if draw.textlength(text, font=f) <= maxw:
            return f
        size -= 1
    return font(size, bold)


def ink_rows(a, bg):
    ys = np.where((a != bg).any(1))[0]
    return ys


def layout(blocks):
    """-> list of (y_offset, line) from the top of the stack, total height"""
    out = []
    y = 0
    for bi, b in enumerate(blocks):
        if bi:
            y += GAP
        for li, line in enumerate(b):
            if li == 1:
                y += PITCH_ROLE
            elif li > 1:
                y += PITCH_NAME
            out.append((y, line, li == 0))
    return out, y + 11


def render_column(spec, orig):
    """orig: HxW uint16 array of the original image -> new HxW uint16 array"""
    img = Image.new('L', (CW, CH), 0)
    dr = ImageDraw.Draw(img)
    ys = ink_rows(orig, orig[0, 0])
    bottom = spec.get('bottom')
    if bottom:
        ys_main = ys[ys < 180]
    else:
        ys_main = ys
    cy = (int(ys_main[0]) + int(ys_main[-1])) / 2.0
    lines, h = layout(spec['blocks'])
    scale = 1.0
    if h > CH - 8:
        scale = (CH - 8) / h
    top = cy - h * scale / 2.0
    top = max(4, min(top, CH - 4 - h * scale))
    if bottom:
        top = min(top, 180 - h * scale)
    cast = [ln for _, ln, _ in lines if isinstance(ln, list)]
    if cast:
        for size in range(11, 7, -1):
            cf = font(size)
            mc = max(dr.textlength(c[0], font=cf) for c in cast)
            ma = max(dr.textlength(c[1], font=cf) for c in cast)
            if mc + 10 + ma <= CW - 6:
                break
        cx0 = (CW - (mc + 10 + ma)) / 2.0
        cx1 = cx0 + mc + 10
    for yo, line, is_role in lines:
        y = int(round(top + yo * scale))
        if isinstance(line, list):          # two-column cast line: character, actor
            dr.text((cx0, y), line[0], fill=200, font=cf)
            dr.text((cx1, y), line[1], fill=255, font=cf)
            continue
        f = fit(dr, line, 11, CW - 6)
        w = dr.textlength(line, font=f)
        dr.text(((CW - w) / 2.0, y), line, fill=255, font=f)
    if bottom:
        n = len(bottom[0])
        y0 = min(int(ys[ys >= 180][0]), CH - 3 - n * 10)
        for i, line in enumerate(bottom[0]):
            f = fit(dr, line, 9, CW - 4)
            w = dr.textlength(line, font=f)
            dr.text(((CW - w) / 2.0, y0 + i * 10), line, fill=255, font=f)
    g = (np.asarray(img).astype(np.uint16) * 31 + 127) // 255
    return (BG | g | (g << 5) | (g << 10)).astype('>u2')


def patch_eddc(d):
    d = bytearray(d)
    spec = json.load(open(CREDITS, encoding='utf-8'))['images']
    es = gfx.entries(bytes(d))
    for i, s in enumerate(spec):
        o, w, h = es[i]
        assert (w, h) == (CW, CH), (i, w, h)
        a = np.frombuffer(bytes(d[o + 6:o + 6 + w * h * 2]), dtype='>u2').reshape(h, w)
        new = render_column(s, a)
        d[o + 6:o + 6 + w * h * 2] = new.tobytes()
    return bytes(d)


def pp_find(d, name):
    for grp in gfx.directory(os.path.join(FILES, '0KERNEL.BIN')):
        for n, sec, size in grp:
            if n == name and d[sec * 2048:sec * 2048 + 2] == b'PP':
                return sec * 2048, size
    raise KeyError(name)


def patch_oshimai(d):
    """'おしまい' -> 'The End', drawn with the image's own palette."""
    d = bytearray(d)
    o, size = pp_find(bytes(d), 'OSHIMAI.PP')
    w, h = struct.unpack('>HH', d[o + 2:o + 6])
    pal = [gfx.rgb555(struct.unpack('>H', d[o + 6 + i * 2:o + 8 + i * 2])[0]) for i in range(256)]
    px = np.frombuffer(bytes(d[o + 0x206:o + 0x206 + w * h]), dtype='u1').reshape(h, w)
    lum = np.array([sum(c) / 3 for c in pal])
    bgi = int(np.bincount(px.flatten()).argmax())
    # palette entries the original text uses, ordered by brightness
    used = sorted(set(px.flatten().tolist()), key=lambda i: lum[i])
    ys, xs = np.where(px != bgi)
    cy = (ys.min() + ys.max()) / 2.0
    img = Image.new('L', (w, h), 0)
    dr = ImageDraw.Draw(img)
    f = font(44, True)
    t = 'The End'
    tw = dr.textlength(t, font=f)
    bb = dr.textbbox((0, 0), t, font=f)
    dr.text(((w - tw) / 2.0, cy - (bb[1] + bb[3]) / 2.0), t, fill=255, font=f)
    L = np.asarray(img)
    ul = np.array([lum[i] for i in used])
    # map each grey level to the nearest palette entry already used by the picture
    lut = np.array([used[int(np.abs(ul - v * lum[used[-1]] / 255.0).argmin())] for v in range(256)], dtype='u1')
    out = lut[L]
    d[o + 0x206:o + 0x206 + w * h] = out.tobytes()
    return bytes(d)


TITLE_FRAMES = (14, 15)          # OPDC.MRG title frames carrying the copyright line
TITLE_COPY = ['©1995,1996 SOFIX/E3 STAFF', '©1996 MARCUS/SHOGAKUKAN PRODUCTION']


def unpack555(a):
    return np.stack([(a & 31), (a >> 5) & 31, (a >> 10) & 31], -1).astype(np.float64)


def pack555(c):
    c = np.clip(np.rint(c), 0, 31).astype(np.uint16)
    return (0x8000 | c[..., 0] | (c[..., 1] << 5) | (c[..., 2] << 10)).astype('>u2')


def patch_opdc(d):
    """Title screen copyright: katakana company names -> romanized, same place and colour."""
    d = bytearray(d)
    es = gfx.entries(bytes(d))
    for i in TITLE_FRAMES:
        o, w, h = es[i]
        a = np.frombuffer(bytes(d[o + 6:o + 6 + w * h * 2]), dtype='>u2').reshape(h, w).astype(np.int32)
        c = logo.title(unpack555(a) * 8.0) / 8.0
        lum = c.sum(-1)
        band = lum[186:236]
        ys = np.where((band < band.max() - 8).any(1))[0] + 186
        y0, y1 = int(ys.min()) - 2, int(ys.max()) + 2
        ink = c[y0:y1 + 1][lum[y0:y1 + 1] == lum[y0:y1 + 1].min()][0]
        # background: per-column blend between the clean rows just outside the text band
        top, bot = c[y0 - 1], c[y1 + 1]
        for y in range(y0, y1 + 1):
            t = (y - y0 + 1) / float(y1 - y0 + 2)
            c[y] = top * (1 - t) + bot * t
        img = Image.new('L', (w, h), 0)
        dr = ImageDraw.Draw(img)
        f = font(9)
        for k, line in enumerate(TITLE_COPY):
            lw = dr.textlength(line, font=f)
            dr.text(((w - lw) / 2.0, y0 + k * 10), line, fill=255, font=f)
        al = np.asarray(img).astype(np.float64)[..., None] / 255.0
        c = c * (1 - al) + ink * al
        d[o + 6:o + 6 + w * h * 2] = pack555(c).tobytes()
    return bytes(d)


def patch_wallpaper(d):
    d = bytearray(d)
    c, info = signs.load(('PP', 'DAN2'))
    signs.store(d, ('PP', 'DAN2'), c, logo.wallpaper(c), info)
    return bytes(d)


def patched_files():
    def src(n):
        return open(os.path.join(FILES, n), 'rb').read()
    # signs read the original archives, so apply them first, then the full redraws
    return {
        'OPDC.MRG': patch_opdc(signs.patch('OPDC', src('OPDC.MRG'))),
        'DC.MRG': signs.patch('DC', src('DC.MRG')),
        'EVDC.MRG': signs.patch('EVDC', src('EVDC.MRG')),
        'EDDC.MRG': patch_eddc(signs.patch_thumbs(src('EDDC.MRG'))),
        'PP.MRG': patch_wallpaper(patch_oshimai(signs.patch('PP', src('PP.MRG')))),
        'OTHER_CG.MRG': puzzle.patch(src('OTHER_CG.MRG')),
    }


def preview():
    od = os.path.join(ROOT, 'work', 'ui', 'gfx', 'en')
    os.makedirs(od, exist_ok=True)
    src = open(os.path.join(FILES, 'EDDC.MRG'), 'rb').read()
    new = patch_eddc(src)
    es = gfx.entries(src)
    for part in range(4):
        sh = Image.new('RGB', (4 * CW * 2 + 12, CH * 2 * 2 + 4), (60, 0, 60))
        for k in range(4):
            o, w, h = es[part * 4 + k]
            for row, dd in enumerate((src, new)):
                im = gfx.raw_image(dd, o, w, h).resize((w * 2, h * 2), Image.NEAREST)
                sh.paste(im, (k * (CW * 2 + 4), row * (CH * 2 + 4)))
        sh.save(os.path.join(od, 'credits_%d.png' % part))
    pp = open(os.path.join(FILES, 'PP.MRG'), 'rb').read()
    o, _ = pp_find(pp, 'OSHIMAI.PP')
    gfx.pp_image(patch_oshimai(pp), o).save(os.path.join(od, 'oshimai.png'))
    op = open(os.path.join(FILES, 'OPDC.MRG'), 'rb').read()
    opn = patch_opdc(op)
    o, w, h = gfx.entries(op)[TITLE_FRAMES[-1]]
    sh = Image.new('RGB', (w * 2, 60 * 2 * 2))
    for row, dd in enumerate((op, opn)):
        sh.paste(gfx.raw_image(dd, o, w, h).crop((0, 180, w, 240)).resize((w * 2, 120), Image.NEAREST), (0, row * 120))
    sh.save(os.path.join(od, 'title_copyright.png'))
    print('wrote', od)


if __name__ == '__main__':
    if sys.argv[1:] == ['preview']:
        preview()
    else:
        print(__doc__)
