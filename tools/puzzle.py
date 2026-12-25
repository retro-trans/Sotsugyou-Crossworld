"""Bonus jigsaw pictures (OMAKE0-7.SCG in OTHER_CG.MRG): 70 pieces forming one 320x224 picture.

Kernel tables: 0x060286BC piece images (12 bytes: colour mode, w, h, 0, u32 offset into the file),
0x06028A04 piece positions (8 bytes: frame, 0, x, y). Pixels are RGB555, 0 = transparent.

  assemble(data)         -> (320x224 pixel words, source index of each pixel, -1 = no piece)
  py -3.11 tools/puzzle.py OUT.png    contact sheet of all eight (add 'en' for the patched ones)
"""
import os
import struct
import sys

import numpy as np

sys.path.insert(0, os.path.dirname(__file__))

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
FILES = os.path.join(ROOT, 'work', 'source', 'files')
W, H = 320, 240
FILE_SECTOR = [16 + 140 * i for i in range(8)]


def pieces():
    k = open(os.path.join(FILES, '0KERNEL.BIN'), 'rb').read()
    out = []
    for i in range(70):
        _, w, h, _, off = struct.unpack('>HHHHI', k[0x186BC + i * 12:0x186BC + i * 12 + 12])
        _, _, x, y = struct.unpack('>4H', k[0x18A04 + i * 8:0x18A04 + i * 8 + 8])
        out.append((x, y, w, h, off))
    return out


def assemble(d):
    n = len(d) // 2
    px = np.frombuffer(d[:n * 2], '>u2')
    pic, src = np.zeros((H + 64, W + 64), np.uint16), np.full((H + 64, W + 64), -1)
    dup = 0
    for x, y, w, h, off in pieces():
        idx = np.arange(w * h).reshape(h, w) + off // 2
        ok = idx < n
        v = np.where(ok, px[np.minimum(idx, n - 1)], 0)
        op = v != 0
        dup += int((op & (src[y:y + h, x:x + w] >= 0)).sum())
        pic[y:y + h, x:x + w][op] = v[op]
        src[y:y + h, x:x + w][op] = idx[op]
    return pic[:H, :W], src[:H, :W], dup


def rgb(a):
    return np.stack([(a & 31) << 3, ((a >> 5) & 31) << 3, ((a >> 10) & 31) << 3], -1).astype(float)


# offset of the small logo on each picture, relative to picture 0
LOGO_AT = [(0, 0), (0, -173), (0, 0), (0, -173), (0, 0), (207, -10), (0, 0), (0, 0)]
# map icon 5 (16x16, 4bpp, MAP_ICON.SCG at sector 14): the kanji of Choju-an -> SO/BA
ICON = 14 * 2048 + 5 * 128
ICON_BG = '888999aaabbc'


def patch_icon(buf):
    import signs
    a = np.array([[int(ch, 16)] * 12 for ch in ICON_BG])
    for k, word in enumerate(('SO', 'BA')):
        m = signs.tiny_mask(word)
        a[k * 6 + 1:k * 6 + 6, 2:2 + m.shape[1]][m] = 1
    for y in range(12):
        row = buf[ICON + (y + 2) * 8:ICON + (y + 2) * 8 + 8].hex()
        row = row[:2] + ''.join('%x' % v for v in a[y]) + row[14:]
        buf[ICON + (y + 2) * 8:ICON + (y + 2) * 8 + 8] = bytes.fromhex(row)


def patch(data):
    """OTHER_CG.MRG with the English logo on all eight pictures and the map icon."""
    import logo
    buf = bytearray(data)
    for s, (dx, dy) in zip(FILE_SECTOR, LOGO_AT):
        o = s * 2048
        a, src, _ = assemble(data[o:o + 286720])
        c = rgb(a)
        new = logo.puzzle_logo(c, dx, dy)
        ch = (np.abs(new - c).max(-1) >= 4) & (src >= 0)
        q = np.clip(np.rint(new / 8.0), 0, 31).astype(int)
        v = 0x8000 | q[..., 0] | q[..., 1] << 5 | q[..., 2] << 10
        for p, val in zip(src[ch], v[ch]):
            struct.pack_into('>H', buf, o + int(p) * 2, int(val))
    patch_icon(buf)
    return bytes(buf)


if __name__ == '__main__':
    from PIL import Image
    d = open(os.path.join(FILES, 'OTHER_CG.MRG'), 'rb').read()
    if len(sys.argv) > 2:
        d = patch(d)
    sh = Image.new('RGB', (4 * 324, 2 * 244))
    for i, s in enumerate(FILE_SECTOR):
        a, src, dup = assemble(d[s * 2048:s * 2048 + (285184 if i == 6 else 286720)])
        print(i, 'holes', int((src[:224] < 0).sum()), 'overlapping pixels', dup)
        sh.paste(Image.fromarray(rgb(a).astype('u1')), (i % 4 * 324, i // 4 * 244))
    sh.save(sys.argv[1])
