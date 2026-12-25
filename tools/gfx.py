"""Graphics archives (DC.MRG, EVDC.MRG, EDDC.MRG, OPDC.MRG): list and render to PNG.

    py -3.11 tools/gfx.py list FILE
    py -3.11 tools/gfx.py sheet FILE OUT.png [start count]   contact sheet (quarter size)
    py -3.11 tools/gfx.py png FILE INDEX OUT.png

DC image: 'DC', u16 BE width, u16 BE height, pixels (Saturn RGB555, bit15 = opaque/MSB,
R = bits 0-4, G = 5-9, B = 10-14). Images start on 2048-byte boundaries.
"""
import struct
import sys

from PIL import Image


def entries(d):
    out = []
    for o in range(0, len(d), 2048):
        if d[o:o + 2] == b'DC':
            w, h = struct.unpack('>HH', d[o + 2:o + 6])
            if 0 < w <= 704 and 0 < h <= 512:
                out.append((o, w, h))
    return out


def raw_image(d, o, w, h):
    px = d[o + 6:o + 6 + w * h * 2]
    im = Image.new('RGB', (w, h))
    data = []
    for i in range(0, len(px) - 1, 2):
        v = (px[i] << 8) | px[i + 1]
        data.append(((v & 31) << 3, ((v >> 5) & 31) << 3, ((v >> 10) & 31) << 3))
    data += [(255, 0, 255)] * (w * h - len(data))
    im.putdata(data)
    return im


def sheet(d, out, start=0, count=48):
    es = entries(d)[start:start + count]
    cols = 8
    tw, th = 160, 120
    sh = Image.new('RGB', (cols * tw, ((len(es) + cols - 1) // cols) * th), (40, 40, 40))
    for i, (o, w, h) in enumerate(es):
        im = raw_image(d, o, w, h)
        im.thumbnail((tw - 2, th - 2))
        sh.paste(im, ((i % cols) * tw, (i // cols) * th))
    sh.save(out)


if __name__ == '__main__':
    c = sys.argv[1]
    d = open(sys.argv[2], 'rb').read()
    if c == 'list':
        for i, (o, w, h) in enumerate(entries(d)):
            print(i, hex(o), w, h)
    elif c == 'sheet':
        a = int(sys.argv[4]) if len(sys.argv) > 4 else 0
        n = int(sys.argv[5]) if len(sys.argv) > 5 else 48
        sheet(d, sys.argv[3], a, n)
    elif c == 'png':
        o, w, h = entries(d)[int(sys.argv[3])]
        raw_image(d, o, w, h).save(sys.argv[4])


# --- PP images (PP.MRG, OTHER_CG.MRG): 'PP', u16 BE w, u16 BE h, 256 x RGB555 palette, 8bpp pixels
TABLE = 0x06026BD4      # kernel directory: name[16], u32 sector, u32 size (OTHER_CG, PP, SCR groups)


def rgb555(v):
    return ((v & 31) << 3, ((v >> 5) & 31) << 3, ((v >> 10) & 31) << 3)


def pp_image(d, o=0):
    assert d[o:o + 2] == b'PP'
    w, h = struct.unpack('>HH', d[o + 2:o + 6])
    pal = [rgb555(struct.unpack('>H', d[o + 6 + i * 2:o + 8 + i * 2])[0]) for i in range(256)]
    px = d[o + 0x206:o + 0x206 + w * h]
    im = Image.new('RGB', (w, h))
    im.putdata([pal[b] for b in px])
    return im


def directory(kernel_path='work/source/files/0KERNEL.BIN'):
    """-> list of groups, each a list of (name, sector, size); a new group starts at sector 0."""
    k = open(kernel_path, 'rb').read()
    o = TABLE - 0x06010000
    groups = []
    while True:
        e = k[o:o + 24]
        name = e[:16].split(b'\0')[0]
        if not name or not name[:1].isalpha():
            break
        sec, size = struct.unpack('>II', e[16:24])
        if sec == 0 or not groups:
            groups.append([])
        groups[-1].append((name.decode(), sec, size))
        o += 24
    return groups
