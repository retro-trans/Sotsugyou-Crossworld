"""English version of the series logo: the kanji for "Graduation" above "Crossworld" become the word
"Graduation" in the same colours. Used by gfxpatch.py; "Crossworld" itself is untouched.

  title(c)       opening/title frames 14-15 of OPDC.MRG (pink, gradient, soft drop shadow)
  wallpaper(c)   DAN2.PP, the menu wallpaper (flat green, repeated on a lattice)
Both take and return an HxWx3 float RGB array.
"""
import os
import sys

import numpy as np
from PIL import Image, ImageFilter

sys.path.insert(0, os.path.dirname(__file__))
import signs  # noqa: E402

signs.FONTS.update(logo='georgiaz.ttf', logo_small='timesbi.ttf')
TITLE_QUAD = [(119, 49), (269, 49), (261, 98), (111, 98)]
SHADOW = (11, 2)

# wallpaper: outline of the kanji in the centre copy, and the two lattice steps
KANJI = [(133.5, 114), (136, 95), (150, 83), (163, 79), (169, 75), (188, 67), (192, 72), (190.5, 90), (188.5, 101.5),
         (177, 108.6), (170, 107), (161, 114.6), (153, 108), (151.6, 120.4), (145, 120.4), (145, 111.6), (137, 118)]
STEP_A, STEP_B = (87, 23), (-38, 81)
WORD = signs.box(166.5, 88.6, 62, 17, -14.8)


def shift(m, dx, dy):
    out = np.zeros_like(m)
    h, w = m.shape
    out[dy:, dx:] = m[:h - dy, :w - dx]
    return out


def title(c):
    h, w = c.shape[:2]
    y, x = np.mgrid[:h, :w]
    area = (x > 105) & (x < 284) & (y > 30) & (y < 107)
    r, g, b = c[..., 0], c[..., 1], c[..., 2]
    blue = signs.grow((b - r > 120) & (b > 224) & (y > 66) & ((x < 118) | (y > 84)))
    pink = area & (r - g > 40) & (r > 185)
    hole = signs.grow(pink, 2) | signs.grow(shift(pink, *SHADOW), 3) | signs.grow(shift(pink, SHADOW[0] - 4, 1), 2)
    hole &= area & ~blue
    out = signs.fill(c, hole, ~hole & ~blue & ~signs.grow(pink, 2))
    al, _ = signs.warp('Graduation', TITLE_QUAD, (h, w), 'logo')
    al = np.where(blue, 0, al)
    sh = Image.fromarray((shift(al, *SHADOW) * 255).astype('u1')).filter(ImageFilter.GaussianBlur(1.4))
    sh = np.where(blue, 0, np.asarray(sh) / 255.0)[..., None]
    out = out * (1 - 0.42 * sh)
    t = np.clip((y - 46) / 53.0, 0, 1)[..., None]
    col = np.array([252, 128, 212.]) * (1 - t) + np.array([250, 16, 184.]) * t
    al = al[..., None]
    return out * (1 - al) + col * al


def wallpaper(c):
    h, w = c.shape[:2]
    base = c
    for i in range(-4, 5):
        for j in range(-4, 5):
            dx, dy = i * STEP_A[0] + j * STEP_B[0], i * STEP_A[1] + j * STEP_B[1]

            def mv(pts):
                return [(px + dx, py + dy) for px, py in pts]
            if not signs.poly_mask((h, w), mv(KANJI)).any() and not signs.poly_mask((h, w), mv(WORD)).any():
                continue
            c = signs.paint(c, dict(
                poly=[mv(KANJI)], area=[mv(signs.box(166.5, 88.6, 68, 21, -14.8))],
                ink=lambda k: (k[..., 2] - k[..., 0] > -24) & (k[..., 1] >= k[..., 0]) & (signs.lum(k) < 196), grow=1,
                col=(88, 160, 128), text=[dict(s='Graduation', q=mv(WORD), font='logo_small')]))
    return c


def puzzle_logo(c, dx, dy):
    """Small logo on a bonus jigsaw picture; (dx, dy) = offset from its place on picture 0."""
    h, w = c.shape[:2]
    y, x = np.mgrid[:h, :w]
    area = (x >= 35 + dx) & (x <= 92 + dx) & (y >= 177 + dy) & (y <= 203 + dy)
    r, g, b = c[..., 0], c[..., 1], c[..., 2]
    blue = area & (b - r > 60) & (b > 200) & ((y > 201 + dy) | (x < 37 + dx) | ((x > 84 + dx) & (y > 194 + dy)))
    guard = signs.grow(blue, 1)
    pink = area & (r - g > 60) & (b - g > 24) & (r > 200)
    hole = signs.grow(pink, 2) & area & ~guard
    near = (x >= 26 + dx) & (x <= 101 + dx) & (y >= 170 + dy) & (y <= 203 + dy)
    out = signs.fill(c, hole, near & ~hole & ~guard)
    quad = [(px + dx, py + dy) for px, py in ((39, 182), (94.5, 182), (92, 200.6), (36.5, 200.6))]
    al, st = signs.warp('Graduation', quad, (h, w), 'logo_small', stroke=1.6)
    al, st = (np.where(guard, 0, k)[..., None] for k in (al, st))
    t = np.clip((y - 183 - dy) / 16.0, 0, 1)[..., None]
    col = np.array([252, 124, 212.]) * (1 - t) + np.array([250, 8, 184.]) * t
    out = out * (1 - st * .85) + 248 * st * .85
    return out * (1 - al) + col * al


if __name__ == '__main__':
    out = os.path.join(signs.ROOT, 'work', 'ui', 'gfx', 'en', 'logo.png')
    ims = []
    for key, f in ((('OPDC', 14), title), (('PP', 'DAN2'), wallpaper)):
        a = signs.load(key)[0]
        ims += [a, f(a)]
    sh = Image.new('RGB', (1288, 968))
    for k, a in enumerate(ims):
        im = Image.fromarray(np.clip(a, 0, 255).astype('u1')).resize((640, 480), 0)
        sh.paste(im, (k % 2 * 648, k // 2 * 488))
    sh.save(out)
    print(out)
