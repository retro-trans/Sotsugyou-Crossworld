"""English lettering for signs drawn into backgrounds (PP.MRG), opening frames (OPDC.MRG) and
event pictures (EVDC.MRG) and character sprites (DC.MRG). Used by gfxpatch.py; all pictures keep size, offset and palette.

    py -3.11 tools/signs.py preview [KEY ...]     -> work/ui/gfx/en/signs_*.png (before / after)

One sign = erase the lettering inside `poly` (pixels picked by `ink`), fill from the sign's own
background, then draw the English. Text only lands on sign background, so people and objects in
front of a sign stay in front: `bg` = (sign colour, max distance), `keep` = polygons and `avoid` = colours never touched,
`area` = extra polygons text may cover. `tiny` text is a 3x5 pixel font at an exact position.
"""
import math
import os
import struct
import sys

import numpy as np
from PIL import Image, ImageDraw, ImageFont

sys.path.insert(0, os.path.dirname(__file__))
import gfx  # noqa: E402

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
FILES = os.path.join(ROOT, 'work', 'source', 'files')
FONTS = {'sans': 'arialbd.ttf', 'narrow': 'ARIALNB.TTF', 'serif': 'timesbd.ttf', 'black': 'ariblk.ttf'}

# 5-pixel-high letters for signs too small for a scaled font
TINY = {
    'A': '010101111101101', 'B': '110101110101110', 'C': '011100100100011', 'D': '110101101101110',
    'E': '111100110100111', 'F': '111100110100100', 'H': '101101111101101', 'I': '11111',
    'J': '001001001101010', 'K': '101101110101101', 'L': '100100100100111',
    'M': '1000111011101011000110001', 'N': '10011101101110011001', 'O': '010101101101010',
    'P': '110101110100100', 'R': '110101110101101', 'S': '011100010001110', 'T': '111010010010010',
    'U': '101101101101111', 'W': '1000110001101011101110001', 'Y': '101101010010010', '0': '111101101101111', '4': '101101111001001',
}


def tiny_mask(text, gap=1):
    cols = []
    for ch in text:
        if ch == ' ':
            cols.append(np.zeros((5, 2), bool))
            continue
        b = TINY[ch]
        g = np.array([c == '1' for c in b]).reshape(5, len(b) // 5)
        cols.append(np.hstack([g, np.zeros((5, gap), bool)]))
    m = np.hstack(cols)
    return m[:, :-gap] if gap else m


def poly_mask(shape, pts):
    h, w = shape
    im = Image.new('L', (w * 4, h * 4), 0)
    ImageDraw.Draw(im).polygon([(x * 4, y * 4) for x, y in pts], fill=255)
    return np.asarray(im.resize((w, h), Image.BOX)) >= 128


def grow(m, n=1):
    for _ in range(n):
        p = np.pad(m, 1)
        m = p[1:-1, 1:-1] | p[:-2, 1:-1] | p[2:, 1:-1] | p[1:-1, :-2] | p[1:-1, 2:]
    return m


def fill(c, hole, src):
    """Diffuse the colours of `src` pixels into `hole`."""
    val = np.where(src[..., None], c, 0.0)
    known = src.astype(float)
    todo = hole.copy()
    for _ in range(400):
        if not todo.any():
            break
        pv, pk = np.pad(val, ((1, 1), (1, 1), (0, 0))), np.pad(known, 1)
        sv, sk = np.zeros_like(val), np.zeros_like(known)
        for dy in (-1, 0, 1):
            for dx in (-1, 0, 1):
                sl = (slice(1 + dy, pv.shape[0] - 1 + dy), slice(1 + dx, pv.shape[1] - 1 + dx))
                sv += pv[sl]
                sk += pk[sl]
        new = todo & (sk > 0)
        val[new] = sv[new] / sk[new][:, None]
        known[new] = 1.0
        todo &= ~new
    for _ in range(12):                 # smooth the filled area only
        pv, pk = np.pad(val, ((1, 1), (1, 1), (0, 0))), np.pad(known, 1)
        sv = pv[:-2, 1:-1] + pv[2:, 1:-1] + pv[1:-1, :-2] + pv[1:-1, 2:]
        sk = pk[:-2, 1:-1] + pk[2:, 1:-1] + pk[1:-1, :-2] + pk[1:-1, 2:]
        ok = hole & (sk > 0) & (known > 0)
        val[ok] = sv[ok] / sk[ok][:, None]
    out = c.copy()
    ok = hole & (known > 0)
    out[ok] = val[ok]
    return out


def warp(text, quad, shape, font='sans', mirror=False, stroke=0.0):
    """Text stretched to fill quad (TL, TR, BR, BL) -> (alpha, stroke alpha)."""
    f = ImageFont.truetype('C:/Windows/Fonts/' + FONTS[font], 96)
    sw = 0
    H = max(math.dist(quad[0], quad[3]), 1)
    bb = f.getbbox(text)
    if stroke:
        sw = max(1, int(round(stroke * (bb[3] - bb[1]) / H)))
    W0, H0 = bb[2] - bb[0] + 2 * sw, bb[3] - bb[1] + 2 * sw
    out = []
    for s in ((0, sw) if sw else (0,)):
        im = Image.new('L', (W0, H0), 0)
        ImageDraw.Draw(im).text((sw - bb[0], sw - bb[1]), text, fill=255, font=f, stroke_width=s)
        if mirror:
            im = im.transpose(Image.FLIP_LEFT_RIGHT)
        z = 6
        h, w = shape
        src = [(0, 0), (W0, 0), (W0, H0), (0, H0)]
        A, B = [], []
        for (x, y), (u, v) in zip(quad, src):
            x, y = x * z, y * z
            A += [[x, y, 1, 0, 0, 0, -u * x, -u * y], [0, 0, 0, x, y, 1, -v * x, -v * y]]
            B += [u, v]
        co = np.linalg.solve(np.array(A, float), np.array(B, float))
        big = im.transform((w * z, h * z), Image.PERSPECTIVE, tuple(co), Image.BILINEAR)
        out.append(np.asarray(big.resize((w, h), Image.BOX)) / 255.0)
    return out if sw else (out[0], None)


def box(cx, cy, w, h, deg=0.0):
    a = math.radians(deg)
    ux, uy, vx, vy = math.cos(a), math.sin(a), -math.sin(a), math.cos(a)
    return [(cx + sx * w / 2 * ux + sy * h / 2 * vx, cy + sx * w / 2 * uy + sy * h / 2 * vy)
            for sx, sy in ((-1, -1), (1, -1), (1, 1), (-1, 1))]


def rect(x0, y0, x1, y1):
    return [(x0, y0), (x1, y0), (x1, y1), (x0, y1)]


def lum(c):
    return c @ np.array([.3, .59, .11])


def dark(t):
    return lambda c: lum(c) < t


def light(t):
    return lambda c: lum(c) > t


def near(rgb, d):
    return lambda c: np.abs(c - np.array(rgb, float)).max(-1) < d


def far(rgb, d):
    return lambda c: np.abs(c - np.array(rgb, float)).max(-1) > d


def wipe(c, polys, side=None, d=16, keep=(), avoid=None):
    """Remove lettering that has no recoverable wording: fit the sign's own colour (a plane over x, y)
    to the pixels on `side` ('light', 'dark' or None = most common) and put it where the ink was."""
    out = c.copy()
    shape = c.shape[:2]
    yy, xx = np.mgrid[:shape[0], :shape[1]]
    for poly in polys:
        pm = poly_mask(shape, poly)
        for k in keep:
            pm &= ~poly_mask(shape, k)
        if avoid is not None:
            pm &= ~grow(avoid(c) & pm)
        A = np.stack([np.ones(pm.sum()), xx[pm], yy[pm]], 1).astype(float)
        v = c[pm]
        L = lum(v)
        if side == 'light':
            ok = L >= np.percentile(L, 60)
        elif side == 'dark':
            ok = L <= np.percentile(L, 40)
        else:
            ok = np.abs(v - np.median(v, 0)).max(-1) < 2 * d
        for _ in range(6):
            base = A @ np.linalg.lstsq(A[ok], v[ok], rcond=None)[0]
            lo, hi = v[ok].min(0), v[ok].max(0)
            base = np.clip(base, lo, hi)
            new = np.abs(v - base).max(-1) < d
            if new.sum() < 12:
                break
            ok = new
        ink = np.zeros(shape, bool)
        ink[pm] = np.abs(v - base).max(-1) >= d
        ink = grow(ink) & pm
        full = np.zeros_like(c)
        full[pm] = base
        out[ink] = full[ink]
    return out


def smear(c, polys, deg=0.0, r=7, keep=()):
    """Small print: average along the line direction, so rows stay visible but no letter shapes do."""
    out = c.copy()
    shape = c.shape[:2]
    ux, uy = math.cos(math.radians(deg)), math.sin(math.radians(deg))
    for poly in polys:
        pm = poly_mask(shape, poly)
        for k in keep:
            pm &= ~poly_mask(shape, k)
        for y, x in zip(*np.where(pm)):
            t = np.arange(-r, r + 1)
            px, py = np.rint(x + t * ux).astype(int), np.rint(y + t * uy).astype(int)
            ok = (px >= 0) & (py >= 0) & (px < shape[1]) & (py < shape[0])
            ok[ok] = pm[py[ok], px[ok]]
            out[y, x] = c[py[ok], px[ok]].mean(0)
    return out


def paint(c, s):
    """c: HxWx3 float RGB -> new array"""
    if 'wipe' in s:
        c = wipe(c, s['wipe'], s.get('side'), s.get('d', 16), s.get('keep', ()), s.get('avoid'))
        return paint(c, dict(poly=s['wipe'], ink=lambda c: np.zeros(c.shape[:2], bool), col=s.get('col'), text=s['text'])) if s.get('text') else c
    if 'smear' in s:
        return smear(c, s['smear'], s.get('deg', 0.0), s.get('r', 7), s.get('keep', ()))
    shape = c.shape[:2]
    allowed = np.zeros(shape, bool)
    out = c.copy()
    keep = np.zeros(shape, bool)
    for k in s.get('keep', []):
        keep |= poly_mask(shape, k)
    if 'avoid' in s:
        keep |= s['avoid'](c)
    for poly in s['poly']:
        pm = poly_mask(shape, poly) & ~keep
        ink = pm & s['ink'](c)
        hole = grow(ink, s.get('grow', 1)) & pm
        src = pm & ~hole
        if 'src' in s:
            src &= s['src'](c)
        out = fill(out, hole, src)
        allowed |= hole
    if 'bg' in s:
        rgb, d = s['bg']
        allowed |= near(rgb, d)(c) & ~keep
    else:
        for poly in s['poly']:
            allowed |= poly_mask(shape, poly) & ~keep
    for poly in s.get('area', []):
        allowed |= poly_mask(shape, poly) & ~keep
    for t in s['text']:
        col = np.array(t.get('col', s.get('col')), float)
        if 'tiny' in t:
            m = tiny_mask(t['tiny'])
            if t.get('rot'):
                m = np.rot90(m, -1)
            al = np.zeros(shape)
            for y, x in zip(*np.where(m)):
                xx = t['at'][0] + x
                yy = int(round(t['at'][1] + y + x * t.get('slope', 0.0)))
                if 0 <= xx < shape[1] and 0 <= yy < shape[0]:
                    al[yy, xx] = t.get('a', 1.0)
            sa = None
        else:
            al, sa = warp(t['s'], t['q'], shape, t.get('font', 'sans'), t.get('mirror', False), t.get('stroke', 0))
        for a, k in ((sa, t.get('scol')), (al, col)):
            if a is not None:
                a = np.where(allowed, a, 0.0)[..., None]
                out = out * (1 - a) + np.array(k, float) * a
    return out


def stacked(word, cx, y0, y1, w, **kw):
    n = len(word)
    p = (y1 - y0) / n
    return [dict(s=ch, q=rect(cx - (w if ch != 'I' else w * .35) / 2, y0 + i * p + .6, cx + (w if ch != 'I' else w * .35) / 2,
                              y0 + (i + 1) * p - .6), **kw) for i, ch in enumerate(word)]


NAVY = (24, 24, 60)


def north_exit(dx, dy):
    """Station exit sign (three pictures, same artwork at different offsets)."""
    G = (72, 88, 112)
    R = lambda a, b, c, d: rect(a + dx, b + dy, c + dx, d + dy)
    return dict(poly=[R(88, 31, 141, 42), R(74, 49, 115.4, 69), R(118, 49, 161.5, 69)],
                ink=lambda c: (lum(c) < 212) & (c[..., 0] - c[..., 2] < 40), grow=1, text=[
        dict(s='NORTH', q=R(95, 32.5, 136, 40.5), col=(56, 80, 96)),
        dict(tiny='CENTRAL', at=(80 + dx, 50 + dy), col=G), dict(tiny='PARK', at=(86 + dx, 56 + dy), col=G),
        dict(tiny='NORTH ST', at=(124 + dx, 50 + dy), col=G), dict(tiny='SHOPS', at=(130 + dx, 56 + dy), col=G)])


def fare(dx, dy):
    return dict(poly=[rect(309 + dx, 82.6 + dy, 335.4, 103 + dy)], ink=dark(150), grow=1, bg=((248, 248, 248), 26), col=(88, 104, 120), text=[
        dict(s='FARE', q=rect(310.5 + dx, 86.5 + dy, 334 + dx, 99.5 + dy))])


def sports(bottom):
    return dict(poly=[rect(234.4, 102.6, 241.6, bottom)], ink=light(165), grow=1, col=(232, 248, 248),
                text=[dict(tiny='SPORTS', at=(236, 106), rot=True)])


def poster():
    return dict(poly=[rect(46, 6, 68, 50)], ink=lambda c: c[..., 0] < 120, grow=2, area=[rect(34, 12, 84, 40)], col=(16, 88, 136), text=[
        dict(s='Already', q=rect(36, 20, 76, 33))])


def seika():
    return dict(poly=[rect(33.4, 112, 44.4, 163)], ink=dark(62), grow=1, col=(16, 12, 8), text=stacked('SEIKA', 39, 112.6, 162.6, 8.6))


def parlor(col, ink):
    return dict(poly=[[(110, 101), (117, 97.6), (141, 97.6), (149, 101), (149.4, 109), (141, 115), (117, 115), (110, 110)]],
                ink=ink, src=lambda c: lum(c) > 130, grow=1, col=col, text=[dict(tiny='JURASSIC', at=(115, 100)), dict(tiny='PARLOR', at=(118, 107))])


def dining(col, ink):
    return dict(poly=[rect(17.4, 0, 38, 46.6)], ink=ink, grow=1, col=col, text=stacked('DINING', 28, 0.4, 46, 10.5))


def arai(col, x=141):
    return dict(poly=[[(x, 60.6), (181.6, 50.4), (182.6, 57), (x, 68.6)]], ink=lambda c: lum(c) < np.median(lum(c[52:66, 142:181])) - 14, grow=1, col=col, text=[
        dict(tiny='ARAI MOTORS', at=(142, 62), slope=-0.26)])


def awning(col, x=164):
    return dict(poly=[[(x, 69.4), (190.6, 66.4), (190.6, 71.4), (x, 75.4)]], ink=lambda c: lum(c) > np.median(lum(c[68:73, 166:189])) + 14, grow=1, col=col,
                text=[dict(tiny='ARAI', at=(171, 69), slope=-0.12)])


def shops(red, green):
    return [
        dict(poly=[rect(47.4, 90, 54.6, 101), rect(56.6, 90, 63.8, 101), rect(66.4, 90, 73.6, 101)], ink=lambda c: lum(c) < np.median(lum(c[92:100, 48:54])) - 8,
             grow=1, col=red, text=[dict(tiny='RA', at=(48, 93)), dict(tiny='M', at=(58, 93)), dict(tiny='EN', at=(66, 93))]),
        dict(poly=[[(32, 72.4), (72, 75), (72, 81.6), (32, 80.6)]], ink=lambda c: lum(c) < np.median(lum(c[73:80, 33:71])) - 12, grow=1, col=red, text=[
            dict(s='RAMEN', q=[(37, 72.4), (67, 74), (67, 81), (37, 79.8)])]),
        dict(poly=[[(199.6, 56.4), (229.6, 51.8), (229.6, 63.4), (199.6, 66.8)]], ink=dark(196 if green[2] > 100 else 172), grow=1, col=green, text=[
            dict(s='IPPUDO', q=[(200, 57.6), (229, 53.2), (229, 62), (200, 66.2)])]),
        dict(poly=[rect(204.4, 84, 215, 105), rect(218.6, 84, 230, 105), rect(232.4, 83, 244.6, 104)], ink=dark(170), grow=1, col=green, text=[
            dict(s=t, q=rect(x - 4.6, y - 4, x + 4.6, y + 4)) for t, x, y in (('IP', 209.6, 97.4), ('PU', 224.2, 97.4), ('DO', 238.6, 96.6))])]


def clinic(dx=0, dy=0):
    return dict(poly=[rect(109 + dx, 96.4 + dy, 129 + dx, 108.6 + dy)], ink=lambda c: lum(c) < np.median(lum(c[97 + dy:107 + dy, 109 + dx:128 + dx])) - 8,
                grow=1, col=(72, 120, 136), text=[
        dict(tiny='SHIBA', at=(110 + dx, 97 + dy)), dict(tiny='CLINIC', at=(109 + dx, 103 + dy))])


def gate(col):
    return dict(poly=[rect(112.6, 37.6, 134, 47.4)], ink=lambda c: lum(c) < np.median(lum(c[38:47, 113:134])) - 10, grow=1,
                area=[rect(112, 36, 134.6, 48)], col=col, text=[dict(tiny='CHINA', at=(114, 37)), dict(tiny='TOWN', at=(114, 43))])


def shrine(col):
    return dict(poly=[rect(120.6, 26.6, 128.4, 47)], ink=lambda c: lum(c) < np.median(lum(c[27:47, 121:128])) - 4, grow=1,
                area=[rect(120, 25, 129, 49)], col=col, text=[dict(tiny='SHRINE', at=(122, 26), rot=True)])


def door(col):
    return dict(poly=[rect(47, 76.6, 64.4, 82.4)], ink=lambda c: lum(c) > np.median(lum(c[77:82, 47:64])) - 6, grow=1,
                area=[rect(47, 76, 65, 83)], col=col, text=[dict(tiny='OPEN', at=(49, 77))])


SIGNS = {
    ('OPDC', 3): [dict(
        poly=[[(177.5, 196), (186, 191.5), (186, 188.5), (222, 180.5), (232, 182.5), (233.5, 200.8), (180, 212)]],
        ink=dark(215), col=(16, 16, 16), text=[
            dict(s='PEDESTRIANS', q=[(178.4, 195), (230.6, 183.6), (232, 190.6), (180, 202)]),
            dict(s='ONLY', q=[(191, 202.2), (219, 196), (220.4, 202.4), (192.4, 208.6)])]),
        dict(poly=[rect(107, 28, 126.4, 57)], ink=lambda c: (c[..., 0] - c[..., 1] > 40) | (lum(c) < 222), grow=1, col=(240, 72, 120), text=[
            dict(s='SHIN', q=[(107.6, 38), (125, 36.4), (124.4, 46.6), (107, 48.2)])])],
    ('DC', 93): [dict(poly=[[(157, 155), (165, 157), (165, 168), (162.6, 168), (160, 162)]], ink=dark(74), grow=1, src=lambda c: lum(c) > 80, text=[], col=(0, 0, 0)), dict(poly=[[(145.6, 155), (151, 154), (152.6, 158), (153.4, 163), (154.4, 177), (145.6, 177)]], ink=dark(92), grow=1,
                      col=(16, 16, 40), text=[dict(tiny='ARAI', at=(147, 158), rot=True)])],
    ('DC', 102): [dict(poly=[[(210.6, 151.4), (227, 177.6), (215.6, 185.4), (200.4, 159)]], ink=dark(190), grow=1, col=(40, 40, 48), text=[
        dict(s='ROLL', q=box(213.6, 168.4, 25, 9.4, 58))])],
    ('EVDC', 79): [
        dict(poly=[[(95, 39.2), (142, 20), (146.8, 30), (100.5, 48.2)]], ink=dark(135), col=(24, 24, 208), text=[
            dict(s='COMPUTERS', q=[(97.4, 40.2), (141.4, 22.4), (144.6, 28.8), (100.8, 46)])]),
        dict(poly=[[(49.8, 86.6), (74, 77), (75.6, 81.8), (51.4, 91.4)]], ink=dark(150), col=(72, 56, 200), text=[
            dict(s='AUDIO', q=[(51.6, 86.9), (73.2, 78.4), (74.4, 81.8), (52.8, 90.2)])])],
    ('EVDC', 136): [dict(poly=[[(282.4, 75.4), (311.6, 81), (310, 89.6), (280.8, 83.6)]], ink=light(150), col=(248, 248, 248), text=[
        dict(s='ENTER', q=[(284.6, 77.1), (308.8, 81.9), (307.7, 87.7), (283.5, 82.8)])])],
    ('EVDC', 142): [dict(poly=[rect(176.4, 37.4, 189.6, 57)], ink=lambda c: c[..., 1] > 100, col=(248, 240, 240), text=[
        dict(s='SA', q=rect(177.5, 39, 188.6, 46.6)), dict(s='DO', q=rect(177.5, 48.6, 188.6, 56))])],
    ('EVDC', 156): [dict(poly=[rect(280.4, 48, 294.8, 70.6)], ink=light(150), col=(248, 216, 240), text=[
        dict(tiny='TAI', at=(284, 53)), dict(tiny='SHO', at=(282, 61))])],
    ('EVDC', 161): [north_exit(-2, -9), fare(4, -6)],
    ('EVDC', 162): [north_exit(0, 0), fare(0, 0), sports(110.4)],
    ('EVDC', 195): [north_exit(0, 0), fare(0, 0), sports(133.6)],
    ('EVDC', 60): [poster()],
    ('EVDC', 192): [poster()],
    ('EVDC', 150): [dict(
        poly=[[(244, 64), (270, 58), (296, 84), (296, 102), (270, 104)],
              [(270, 104), (300, 98), (326, 122), (322, 140), (290, 142)],
              [(313.5, 143), (324, 136), (336, 140), (336, 182), (323, 176.2), (314, 171.4)]],
        ink=lambda c: (lum(c) < 165) & (c[..., 1] - c[..., 2] < 12) & (c[..., 2] >= c[..., 0] - 4), grow=2, bg=((224, 236, 234), 34), col=(12, 12, 40), text=[
            dict(s='GRADUATION', q=box(291.5, 113, 130, 21, 54), font='serif')])],
    ('EVDC', 55): [dict(
        poly=[[(98, 60), (108, 48), (140, 48), (140, 92), (112, 94), (98, 80)],
              [(62, 118), (76, 100), (108, 100), (106, 121), (102, 126), (82, 134), (80, 142), (62, 142)]],
        ink=lambda c: c.max(-1) < 110, avoid=lambda c: c[..., 1] - c[..., 2] > 14, grow=2, bg=((240, 244, 248), 26),
        col=(8, 8, 8), text=[dict(s='GRADUATION', q=box(107, 86, 150, 24, 118), font='serif')])],
    ('EVDC', 158): [dict(poly=[rect(219, 106, 228.4, 122), rect(241, 102, 251.6, 124), rect(266, 97, 276.6, 150), rect(292, 93, 303.6, 149)],
                         keep=[[(200, 128), (214.5, 125), (240, 119.6), (260, 128.4), (270, 142), (273, 175), (200, 175)]],
                         ink=dark(222), grow=1, col=(104, 112, 192), text=[
        dict(s='TEMPURA', q=box(271.2, 122.5, 46, 7.4, 90)), dict(s='EGG SOBA', q=box(297.8, 121, 50, 7.8, 90)),
        dict(s='MOCHI', q=box(246.2, 115, 24, 6.6, 90)), dict(s='OKAME', q=box(223.8, 119, 24, 6, 90))])],
    ('EVDC', 165): [
        dict(poly=[[(85, 30), (127.6, 28), (127.6, 76), (85, 76)],
                   [(154, 37.4), (160, 32), (168, 24.6), (183.6, 24.6), (183.6, 29.4), (170, 34), (164, 38.4), (160, 37), (157, 36.6)],
                   [(171.4, 43.6), (182, 34.4), (183.4, 37.6), (173, 46)],
                   [(241, 24), (259, 24.6), (273, 27), (272.4, 34), (268.2, 43), (268.2, 61), (264, 68), (258, 69), (238, 65), (238, 56), (241, 48)],
                   [(272, 36), (276, 27), (284, 27), (292.4, 32), (292.4, 36), (284, 37.6), (277, 41), (272, 41.4)],
                   [(260, 70), (266, 65), (270, 60.4), (272, 63), (274, 69), (272, 72.6), (260, 73.4)]],
             ink=far((248, 128, 232), 34), grow=1, bg=((248, 128, 232), 40), col=NAVY, text=[
                 dict(s=t, q=box(x, 50, 40, 36), stroke=1.6, scol=(232, 208, 248)) for t, x in (('TA', 106), ('KO', 158), ('YA', 262), ('KI', 306))]),
        dict(poly=[[(0, 24), (25, 36), (25, 88), (18, 86), (0, 76)]], ink=lambda c: (c[..., 2] < 196) & (lum(c) < 104), avoid=lambda c: lum(c) < 34, grow=1,
             bg=((72, 128, 216), 44), col=(40, 64, 112), text=[dict(s='OSAKA', q=box(18.6, 60, 40, 9, 90)), dict(s='YAKI', q=box(7.6, 54, 32, 9, 90))]),
        dict(poly=[[(64, 15), (72.4, 20), (72.4, 48), (66, 48), (64, 40)]], ink=lambda c: lum(c) < 150, avoid=lambda c: lum(c) < 40, grow=1,
             bg=((160, 208, 232), 40), col=(72, 88, 120), text=[dict(s='TAKO', q=box(68, 32, 24, 6, 90))]),
        dict(poly=[[(195, 152), (218, 154), (236, 153), (236, 166.4), (195, 166.4)]], ink=lambda c: (c[..., 0] > 140) & (c[..., 1] < 70),
             avoid=lambda c: (c[..., 0] > 200) & (c[..., 1] > 110), src=lambda c: c[..., 2] > c[..., 0], grow=1, col=(216, 16, 48), text=[
                 dict(s='TAKO', q=box(215.4, 159, 34, 10.6, 0))]),
        dict(poly=[rect(255.6, 153, 269, 169.6)], ink=dark(190), col=(64, 72, 104), text=[dict(tiny='400', at=(257, 157))]),
        dict(poly=[rect(215.6, 181, 241, 210)], ink=lambda c: c[..., 0] - c[..., 1] > 24, col=(216, 16, 48), text=[
            dict(s='YEN', q=rect(217, 189, 240, 206.4))])],
    ('EVDC', 166): [
        dict(poly=[[(163, 156), (169, 156), (176, 163), (182, 170), (182, 176), (177, 182), (172, 182.6), (168, 184), (170, 191), (166, 194), (159, 187), (157, 176), (161, 170)]],
             ink=lambda c: (c[..., 0] - c[..., 2] > 20) | (lum(c) < 110), avoid=lambda c: (lum(c) < 130) & (c[..., 0] - c[..., 2] < 4) & (np.arange(c.shape[1])[None] < 163), src=lambda c: (c[..., 2] > c[..., 0] + 24) & (lum(c) > 130),
             grow=1, col=(224, 0, 64), text=[dict(s='TAKO', q=box(169.6, 175.6, 26, 9.4, 74))]),
        dict(poly=[[(7, 42.6), (16, 42), (32, 49), (33, 60), (44.4, 66), (44.4, 75), (38, 76), (45.6, 94), (40, 97.4), (20, 89), (11, 75), (7, 58)],
                   [(211.6, 29), (226, 26), (227, 7.6), (236, 8), (246, 17), (260, 10.6), (267, 12), (267, 20), (257, 27), (277, 40), (276, 47.6), (266, 47.6),
                    (250, 35), (247.4, 37), (247.4, 44), (234, 50), (255, 49.6), (255, 58), (236, 69), (227, 69), (227, 59), (229, 52.6), (219, 54),
                    (219, 46), (224, 38.6), (211.6, 38.6)],
                   [(188, 77), (202, 68.6), (210.4, 68.6), (210.4, 75), (199, 85), (195, 84)], [(182, 40), (193.6, 40), (193.6, 49.6), (182, 49.6)],
                   [(79, 62), (88, 53), (95, 53), (95, 88), (104, 92), (112, 97), (121, 104), (120, 110), (105, 103), (104, 112.6), (84, 113.4), (82, 100), (83, 74)]],
             ink=lambda c: ((c[..., 0] < 128) & (c[..., 2] - c[..., 0] > 24) & (lum(c) > 44)) | ((c[..., 1] > 124) & (c[..., 2] > 170)),
             avoid=lambda c: (c.max(-1) < 78) | (np.ptp(c, axis=-1) < 20), grow=1, src=lambda c: (c[..., 0] - c[..., 1] > 50) & (c[..., 2] - c[..., 1] > 60),
             bg=((208, 100, 220), 52), col=(80, 72, 136), text=[
                 dict(s='TA', q=box(244, 39, 46, 38, -17), mirror=True, stroke=1.4, scol=(200, 184, 232)),
                 dict(s='KO', q=box(190, 56, 46, 38, -14), mirror=True, stroke=1.4, scol=(200, 184, 232)),
                 dict(s='YA', q=box(96, 84, 42, 36, 8), mirror=True, stroke=1.4, scol=(200, 184, 232)),
                 dict(s='KI', q=box(27, 69, 28, 34, 34), mirror=True, stroke=1.4, scol=(200, 184, 232))]),
        dict(poly=[[(34, 121), (62, 119), (66, 144), (38, 148)]], ink=lambda c: (lum(c) < 165) & (c[..., 2] > c[..., 0] + 10), src=lambda c: c[..., 2] > c[..., 0] + 10, grow=1, col=(80, 88, 128), text=[
            dict(s='YAKI', q=box(50, 135, 25, 13, -8), mirror=True)]),
        dict(poly=[[(240, 98), (249, 91), (264, 90), (270, 110), (240, 104)]], ink=dark(128), avoid=lambda c: c[..., 2] - c[..., 0] < 26, grow=1,
             bg=((112, 180, 232), 40), col=(64, 88, 128), text=[dict(s='YAKI', q=box(260, 95, 26, 12, -21), mirror=True)])],
    ('EVDC', 204): [dict(
        poly=[[(268, 120), (282.6, 118), (288, 150), (295, 183), (301, 219), (304.4, 240), (268, 240)]], area=[[(268, 120), (282.6, 118), (304.4, 240), (268, 240)]],
        ink=lambda c: (lum(c) > 178) | (c[..., 2] > 236), src=lambda c: lum(c) < 165, grow=2, col=(120, 200, 248), text=[
            dict(s=ch, q=box(277.4 + i * 1.3, 131.6 + i * 16.6, 4 if ch == 'I' else 11.6, 12.4, -3), stroke=1.3, scol=(248, 248, 248))
            for i, ch in enumerate('HITACHI')])],
    ('EVDC', 1): [dict(poly=[[(163, 97), (188, 81), (204, 70), (211, 74), (166, 103)], [(190, 80), (205, 68.6), (211, 71), (206, 78), (192, 83)], [(192, 97.4), (214, 83), (219.6, 87), (197, 102.4)]],
                       ink=dark(175), grow=1, col=(72, 40, 40), text=[
        dict(s='STUDENT ID', q=[(163.5, 96), (205.5, 69.8), (208.6, 74.2), (166.6, 100.4)]),
        dict(s='ARAI', q=[(193.4, 96.4), (213.6, 83.8), (216.6, 88.8), (196.4, 101.4)])])],
    ('PP', 'BG_A00A'): [seika()],
    ('PP', 'BG_A00B'): [seika()],
    ('PP', 'BG_A05A'): [
        dict(poly=[rect(129, 42.6, 154.4, 51), rect(157, 42.6, 170.4, 51)], ink=dark(208), col=(104, 112, 176), text=[dict(tiny='STATION', at=(136, 44))]),
        dict(poly=[[(8.5, 23), (17, 24), (46.6, 40), (46, 49.5), (38, 48), (9, 34)]], ink=dark(80), grow=1, col=(20, 12, 0), text=[
            dict(s='CHINESE', q=[(9.5, 24), (46.8, 40.2), (45.6, 48.4), (9.3, 32.2)])])],
    ('PP', 'BG_A05B'): [dict(poly=[rect(125, 43.6, 149.6, 52), rect(152.4, 43.6, 166, 52)], ink=dark(120), col=(8, 48, 136), text=[dict(tiny='STATION', at=(131, 45))])],
    ('PP', 'BG_A06A'): [parlor((216, 80, 168), lambda c: c[..., 0] - c[..., 1] > 44)],
    ('PP', 'BG_A06B'): [parlor((120, 16, 152), lambda c: (c[..., 1] < 122) & (lum(c) > 70))],
    ('PP', 'BG_B00A'): [dict(poly=[[(61.4, 89), (100.6, 100), (100.6, 109.6), (61.4, 101.6)]], ink=light(158), grow=1, col=(232, 240, 248), text=[
        dict(s=ch, q=rect(x - 3.4, y - 4, x + 3.4, y + 4)) for ch, x, y in (('S', 66.2, 95.6), ('O', 77, 98.8), ('B', 87.2, 102), ('A', 96.2, 104.6))])],
    ('PP', 'BG_E01A'): [shrine((104, 144, 160))],
    ('PP', 'BG_E01B'): [shrine((24, 104, 176))],
    ('PP', 'BG_E06A'): [door((248, 224, 232))],
    ('PP', 'BG_E06B'): [door((192, 208, 200))],
    ('PP', 'BG_C00A'): [gate((152, 64, 72)), dining((184, 200, 232), light(118))],
    ('PP', 'BG_C00B'): [gate((88, 72, 40)), dining((224, 232, 144), lambda c: c[..., 0] - c[..., 2] > 42)],
    ('PP', 'BG_D00A'): [arai((96, 168, 184)), awning((248, 200, 200))],
    ('PP', 'BG_D00B'): [arai((56, 104, 152), 137.6), awning((160, 176, 208), 154)],
    ('PP', 'BG_D01A'): shops((184, 0, 8), (96, 144, 144)),
    ('PP', 'BG_D01B'): shops((152, 88, 40), (120, 128, 88)),
    ('PP', 'BG_F01A'): [clinic()],
    ('PP', 'BG_F01B'): [clinic(2, 1)],
}


# ---------------------------------------------------------------- archives
_cache = {}


def more(key, *signs_):
    SIGNS.setdefault(key, []).extend(signs_)


R_ = rect
# --- lettering with no recoverable wording (v0.8.0): wiped or smeared; three signs the script names get English
more(('OPDC', 3),
     dict(poly=[[(266, 4), (309, 4), (309, 20), (266, 31)]], ink=lambda c: (c[..., 0] < 150), grow=2, col=(0, 0, 0), text=[]),
     dict(wipe=[[(274, 53), (320, 43), (320, 59), (274, 66)]], side='light', d=30),
     dict(wipe=[R_(283, 80, 288, 98)], side='light', d=30),
     dict(wipe=[R_(249, 123, 264, 137), R_(249, 141, 264.6, 172)], side='light', d=30),
     dict(wipe=[[(271, 122.6), (291.6, 122.6), (291.6, 127.6), (286, 130.6), (284, 134), (284, 138), (271, 138)],
                [(271, 141), (283.4, 141), (282.8, 150), (281.4, 157), (280.4, 163), (278.6, 170), (278.6, 172), (271, 172)]], side='light', d=24),
     dict(wipe=[[(70, 95), (77, 91), (78, 112), (74, 105)], [(85, 85), (99, 81), (99, 101), (85, 102)]], side='dark', d=30),
     dict(wipe=[R_(177, 76, 190, 89)], side='light', d=20),
     dict(smear=[R_(212, 90, 229, 99), R_(233, 90, 249, 98)], r=9),
     dict(wipe=[[(190, 222), (237, 211.6), (237, 220), (191, 230)]], side='light', d=12))
more(('EVDC', 1),
     dict(smear=[[(150, 111), (163, 103), (165, 106), (152, 114)], [(165, 104), (212, 74), (216, 77), (170, 108)],
                 [(174, 101), (184, 95), (187, 98), (177, 104)], [(189, 92), (206, 82), (209, 85), (192, 95)],
                 [(183, 107), (192, 101), (195, 104), (186, 110)], [(190, 114), (232, 88), (248, 97), (205, 124)]], deg=-32, r=9))
more(('EVDC', 1), dict(smear=[[(200, 104.6), (220.6, 91.4), (223.4, 95), (203.6, 108)]], deg=-32, r=12),
     dict(wipe=[[(190.6, 98), (192.8, 97), (195.4, 101.6), (193, 103)], [(207.6, 77), (213, 75), (217.6, 77), (217.6, 80), (212.4, 83.6), (209, 85.6), (206.4, 85), (206.4, 81.6)],
                [(201.4, 101), (204.4, 95.6), (207, 95.8), (209.6, 94.2), (210.6, 92.8), (214, 91.6), (216.4, 90), (219.6, 91), (220, 96), (206, 103)]], side='light', d=9))
for k_ in (67,):
    more(('EVDC', k_), dict(wipe=[R_(224, 71, 232, 79), R_(78, 103, 86, 110)], side='light', d=10))
more(('EVDC', 133), dict(wipe=[R_(144.5, 6, 154.5, 33)], side='dark', d=24))
more(('EVDC', 142),
     dict(smear=[R_(189.6, 38, 192.6, 56)], deg=90, r=9), dict(smear=[R_(203, 39, 217, 57)], r=9),
     dict(smear=[R_(274, 26, 286, 32), R_(273, 57, 292, 62)], r=9), dict(wipe=[R_(300, 65, 307, 73)], side='light', d=20))
more(('EVDC', 201),
     dict(smear=[R_(254, 61, 272, 64)], r=9), dict(smear=[R_(254, 65, 290.6, 103)], r=5),
     dict(smear=[R_(258, 133, 285, 149)], r=6), dict(smear=[R_(284, 157, 300, 161)], r=8), dict(wipe=[R_(259, 156, 263, 163)], side='light', d=14))
for k_ in 'AB':
    n_ = k_ == 'B'
    more(('PP', 'BG_A04' + k_), dict(smear=[R_(155, 32, 196, 45) if not n_ else R_(154, 34, 194, 43)], r=9), dict(smear=[R_(210, 28, 225, 42), R_(210, 53, 225, 61)], r=6))
    more(('PP', 'BG_C00' + k_),
         dict(wipe=[R_(180, 23, 194, 73)], side='light', d=22, col=(96, 112, 152) if not n_ else (80, 112, 80),
              text=stacked('DIM', 187, 25, 46, 7.5) + stacked('SUM', 187, 50, 71, 7.5)),
         dict(wipe=[R_(197, 19, 206.4, 47)], d=30), dict(wipe=[R_(72, 28, 79, 51), R_(88, 56, 92, 73), R_(161.6, 53, 167, 72)], side='light', d=30 if not n_ else 18),
         dict(wipe=[R_(224, 28, 229.6, 44), R_(218.6, 75, 229.4, 82)], side='light', d=22), dict(wipe=[R_(17, 50.6, 39, 62) if not n_ else R_(16.4, 52, 38.6, 64.4)], side='light', d=16),
         dict(wipe=[R_(60.6, 42, 63.6, 80), R_(80.6, 60, 83, 82), R_(170.6, 65, 173, 88), R_(212.6, 46, 216.4, 81)] if not n_ else
              [R_(59.6, 44, 64, 75.4), R_(80.4, 60, 83.4, 83), R_(169.6, 60, 172.6, 83), R_(212.6, 42, 216.6, 74.6)], side='light', d=26),
         dict(smear=[R_(186, 95, 194, 99)], r=6))
    more(('PP', 'BG_D01' + k_),
         dict(smear=[[(110, 67), (145, 60), (145, 74), (110, 79)] if not n_ else [(111, 63), (144, 57), (144, 72), (111, 75)]], deg=-9, r=9), dict(wipe=[[(111, 82), (138, 79), (138, 86.4), (111, 88.6)] if not n_ else [(110.6, 80.6), (137.6, 77.6), (137.6, 85.4), (110.6, 87.4)]], side='light', d=16),
         dict(wipe=[R_(171, 8, 177, 47) if not n_ else R_(170, 4, 175.6, 45.6)], side='light', d=26), dict(wipe=[R_(76, 52, 79, 72) if not n_ else R_(75.6, 52, 78, 67)], side='light', d=20),
         dict(smear=[[(231, 53), (249, 49), (249, 61), (231, 64)]], deg=-8, r=9), dict(smear=[R_(174, 96, 179.6, 110)], r=6),
         dict(smear=[R_(30, 92, 42, 97), R_(30, 98, 42, 104), R_(30, 105, 42, 111), R_(30, 113, 42, 119)], r=9), dict(smear=[R_(131, 96, 142, 114)], r=3))
    more(('PP', 'BG_D02' + k_),
         dict(wipe=[R_(131, 28, 140.6, 63) if not n_ else R_(127.6, 28.6, 137.4, 60.6)], d=26, side='dark', col=(248, 240, 248),
              text=stacked('SNACK', 135.8 if not n_ else 132.6, 29, 63 if not n_ else 60.6, 6.4)),
         dict(wipe=[R_(93, 32, 100, 54) if not n_ else R_(90.6, 33, 96.6, 53.6)], side='light', d=24),
         dict(wipe=[[(145, 72), (162, 47), (162, 73), (146, 82)] if not n_ else [(141.6, 71), (159.4, 49), (159.4, 73), (142, 83)]],
              d=18 if not n_ else 26, side='light'))
    more(('PP', 'BG_D03' + k_), dict(smear=[[(195, 111), (218, 111), (216, 126), (193, 126)]], r=12))
# leftovers of the original strokes above the two shop names at night: clear the boards before the English goes on
SIGNS[('PP', 'BG_D01B')][:0] = [dict(wipe=[[(200, 54.6), (230, 51.2), (230, 61), (200, 64)], [(32, 69), (71, 69.6), (71, 77.4), (32, 77.4)]], side='light', d=16)]
more(('PP', 'BG_A08A'), dict(wipe=[R_(57, 86, 67, 92)], side='light', d=24),
     dict(wipe=[[(70.6, 87), (87, 84.6), (87, 94), (70.6, 95.4)]], side='light', d=24, col=(224, 64, 72), text=[
         dict(tiny='TAKO', at=(72, 89), slope=-0.1)]))
more(('PP', 'BG_A08B'), dict(wipe=[R_(53, 87, 60, 93)], side='light', d=24),
     dict(wipe=[[(68, 88), (84.6, 86), (84.6, 96), (68, 97)]], side='light', d=24, col=(216, 72, 72), text=[
         dict(tiny='TAKO', at=(69, 90), slope=-0.1)]))
more(('PP', 'BG_B00A'), dict(wipe=[R_(105.6, 128.6, 115, 135)], side='dark', d=14))
more(('PP', 'BG_B00C'), dict(smear=[R_(1, 73, 7, 92), R_(8, 74, 13, 92), R_(19, 75, 24, 91), R_(72, 81, 92, 99)], deg=90, r=9), dict(smear=[R_(31, 83, 38, 91)], r=6))
more(('PP', 'BG_B01A'), dict(smear=[R_(2, 102, 14, 110), R_(38, 110, 50, 115)], r=6))
more(('EVDC', 132), dict(smear=[R_(111, 22, 118, 35), R_(121, 19, 135, 35), R_(137, 21, 145, 35)], deg=90, r=9),
     dict(smear=[R_(115, 60, 129, 68), R_(130, 61, 138, 68), R_(140, 61, 154, 68), R_(164, 62, 176, 68), R_(93, 61, 104, 68), R_(72, 61, 84, 68)], r=9),
     dict(smear=[R_(157, 57, 163, 68), R_(85, 60, 91, 68)], deg=90, r=9))
more(('EVDC', 23), dict(smear=[R_(49, 158, 73, 167)], r=12))
more(('EVDC', 156), dict(smear=[R_(39, 107, 44, 131)], deg=90, r=12))
more(('PP', 'BG_F01A'), dict(smear=[R_(109, 109, 129, 114)], r=10))
more(('PP', 'BG_F01B'), dict(smear=[R_(111, 110, 131, 115)], r=10))
more(('PP', 'BG_A05A'), dict(wipe=[[(13, 60), (22, 60), (22, 65), (13, 65)], [(24, 61), (29, 62), (29, 67), (24, 67)], [(30, 62), (34, 62), (34, 68), (30, 68)]], side='dark', d=20))
more(('PP', 'BG_G02A'), dict(smear=[[(143, 78.6), (159, 78.6), (159, 88), (143, 84.6)]], deg=8, r=9))
more(('PP', 'BG_G02B'), dict(smear=[[(142.6, 79.6), (157, 80), (157, 89), (142.6, 85.6)]], deg=8, r=9))
more(('PP', 'BG_D00A'), dict(smear=[[(121.6, 101), (125.4, 99.6), (132, 118), (128.6, 120.4)]], deg=70, r=9),
     dict(smear=[R_(46, 88, 67, 93)], r=9), dict(smear=[R_(203, 37, 214, 42)], r=9))
more(('PP', 'BG_D00B'), dict(smear=[R_(202, 39, 212, 43)], r=9))
more(('PP', 'BG_D00A'), dict(smear=[R_(40, 66, 45, 87)], deg=90, r=16))
more(('PP', 'BG_D00B'), dict(smear=[R_(39, 65, 44, 86)], deg=90, r=16))
more(('PP', 'BG_D00A'), dict(wipe=[[(120, 53), (126, 53), (126, 73), (120, 75)]], side='light', d=8), dict(smear=[R_(120, 86, 127, 95)], deg=90, r=9))
more(('PP', 'BG_D00B'), dict(wipe=[[(120, 55), (125, 55), (125, 73.4), (120, 75)]], side='light', d=8), dict(smear=[R_(119, 86, 125, 94)], deg=90, r=9))
more(('PP', 'BG_F02C'), dict(smear=[[(8, 49), (22, 51), (18, 70), (7, 70)]], deg=8, r=9))


def raw(name):
    if name not in _cache:
        _cache[name] = open(os.path.join(FILES, name + '.MRG'), 'rb').read()
    return _cache[name]


def pp_offset(name):
    for grp in gfx.directory(os.path.join(FILES, '0KERNEL.BIN')):
        for n, sec, _ in grp:
            if n == name + '.PP' and raw('PP')[sec * 2048:sec * 2048 + 2] == b'PP':
                return sec * 2048
    raise KeyError(name)


def load(key):
    """-> (float RGB array, info for store())"""
    d = raw(key[0])
    if key[0] == 'PP':
        o = pp_offset(key[1])
        w, h = struct.unpack('>HH', d[o + 2:o + 6])
        pal = np.array([gfx.rgb555(v) for v in struct.unpack('>256H', d[o + 6:o + 0x206])], float)
        idx = np.frombuffer(d, 'u1', w * h, o + 0x206).reshape(h, w)
        return pal[idx], (o, w, h, pal, idx)
    o, w, h = gfx.entries(d)[key[1]]
    a = np.frombuffer(d, '>u2', w * h, o + 6).reshape(h, w)
    c = np.stack([(a & 31) << 3, ((a >> 5) & 31) << 3, ((a >> 10) & 31) << 3], -1).astype(float)
    return c, (o, w, h, None, a)


def store(buf, key, old, new, info):
    """Write changed pixels only."""
    o, w, h, pal, a = info
    ch = np.abs(new - old).max(-1) >= 2
    if pal is not None:
        used = np.unique(a)
        flat = new[ch]
        dist = ((flat[:, None, :] - pal[used][None]) ** 2 * np.array([.3, .59, .11])).sum(-1)
        px = a.copy()
        px[ch] = used[dist.argmin(1)]
        buf[o + 0x206:o + 0x206 + w * h] = px.tobytes()
    else:
        v = np.clip(np.rint(new / 8.0), 0, 31).astype(np.uint16)
        px = a.astype(np.uint16).copy()
        px[ch] = (0x8000 | v[..., 0] | (v[..., 1] << 5) | (v[..., 2] << 10))[ch]
        buf[o + 6:o + 6 + w * h * 2] = px.astype('>u2').tobytes()


def painted(key):
    c, info = load(key)
    new = c
    for s in SIGNS[key]:
        new = paint(new, s)
    return c, new, info


def patch(archive, data):
    """Apply every sign of `archive` ('PP', 'OPDC', 'EVDC', 'DC') to its bytes."""
    buf = bytearray(data)
    for key in SIGNS:
        if key[0] == archive:
            c, new, info = painted(key)
            store(buf, key, c, new, info)
    assert len(buf) == len(data)
    return bytes(buf)


# Ending roll photos (EDDC.MRG, 128x96 sepia) that are small copies of changed event pictures
THUMBS = {79: [81], 136: [117], 142: [116], 156: [23, 38, 56, 71, 87, 103, 119, 136, 152, 168, 184, 200],
          162: [129, 145, 161, 177, 193], 60: [67], 150: [124], 158: [131, 147, 163, 179, 195],
          166: [130, 146, 162, 178, 194], 204: [190], 67: [72], 201: [173]}


def patch_thumbs(data):
    """Carry the sign changes over to the sepia copies, using each photo's own colours."""
    buf = bytearray(data)
    es = gfx.entries(data)

    def small(a):
        return lum(np.asarray(Image.fromarray(np.clip(a, 0, 255).astype('u1')).resize((128, 96), Image.BOX), float))
    for key, ids in THUMBS.items():
        c, new, _ = painted(('EVDC', key))
        a, b = small(c), small(new)
        for i in ids:
            o, w, h = es[i]
            assert (w, h) == (128, 96)
            px = np.frombuffer(data, '>u2', w * h, o + 6).reshape(h, w).astype(np.uint16)
            rgb = np.stack([(px & 31) << 3, ((px >> 5) & 31) << 3, ((px >> 10) & 31) << 3], -1).astype(float)
            t = lum(rgb)
            assert np.corrcoef(a.ravel(), t.ravel())[0, 1] > .9, (key, i)
            k = np.polyfit(a.ravel(), t.ravel(), 1)[0]
            want = t + k * (b - a)
            ch = np.abs(b - a) > 2
            vals, first = np.unique(np.rint(t).astype(int), return_index=True)
            near_ = np.abs(want[ch][:, None] - vals[None]).argmin(1)
            px[ch] = px.ravel()[first[near_]]
            buf[o + 6:o + 6 + w * h * 2] = px.astype('>u2').tobytes()
    return bytes(buf)


def preview(keys, out, zoom=4, pad=8):
    """before | after crops around each changed area, after a real store() round trip"""
    ims = []
    for key in keys:
        c, new, info = painted(key)
        buf = bytearray(raw(key[0]))
        store(buf, key, c, new, info)
        old = _cache[key[0]]
        _cache[key[0]] = bytes(buf)
        res = load(key)[0]
        _cache[key[0]] = old
        ys, xs = np.where(np.abs(res - c).max(-1) > 0)
        x0, x1 = max(xs.min() - pad, 0), min(xs.max() + pad, c.shape[1])
        y0, y1 = max(ys.min() - pad, 0), min(ys.max() + pad, c.shape[0])
        for a in (c, res):
            im = Image.fromarray(a[y0:y1, x0:x1].astype('u1'))
            ims.append(('%s %s @%d,%d' % (key + (x0, y0)), im.resize((im.width * zoom, im.height * zoom), 0)))
    W = 1560
    x = y = rh = 0
    pos = []
    for i in range(0, len(ims), 2):
        pw = ims[i][1].width + ims[i + 1][1].width + 8
        if x and x + pw > W:
            x, y, rh = 0, y + rh + 4, 0
        for t, im in ims[i:i + 2]:
            pos.append((x, y, t, im))
            x += im.width + 4
        rh = max(rh, ims[i][1].height + 12)
    sh = Image.new('RGB', (max(W, max(p[0] + p[3].width for p in pos)), y + rh), (120, 0, 120))
    dr = ImageDraw.Draw(sh)
    for x, y, t, im in pos:
        sh.paste(im, (x, y + 12))
        dr.text((x, y), t, fill=(255, 255, 255))
    sh.save(out)
    print(out, sh.size)


if __name__ == '__main__':
    a = sys.argv[2:]
    od = os.path.join(ROOT, 'work', 'ui', 'gfx', 'en')
    if sys.argv[1:2] != ['preview']:
        sys.exit(__doc__)
    if a:
        ks = [k for k in SIGNS if '%s:%s' % k in a]
        preview(ks, os.path.join(od, 'signs_sel.png'))
    else:
        for g in ('PP', 'OPDC', 'EVDC', 'DC'):
            ks = [k for k in SIGNS if k[0] == g]
            if ks:
                preview(ks, os.path.join(od, 'signs_%s.png' % g))
