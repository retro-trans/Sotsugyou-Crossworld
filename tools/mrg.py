"""SCR.MRG archive reader/writer.

Layout: several groups, each starting on a 2048-byte sector:
  header 16 bytes: 'fp', u16le count, 12x00
  count x 16-byte entries: name[12] (NUL padded), u8 0, u24le stored size (bytes)
  then entry data, each entry 16-byte aligned, starting right after the directory
  (directory itself 16-byte aligned). Each entry is a 'prs' chunk.
Group order / position: groups are padded to 2048 bytes; the kernel locates them by
sector (see docs/formats.md).
"""
import struct
import sys
import os

sys.path.insert(0, os.path.dirname(__file__))
import prs


def find_groups(d):
    gs = []
    for o in range(0, len(d), 2048):
        if d[o:o + 2] == b'fp' and d[o + 4:o + 16] == b'\0' * 12:
            gs.append(o)
    return gs


def read_group(d, g):
    n = struct.unpack('<H', d[g + 2:g + 4])[0]
    ents = []
    pos = g + 16 + n * 16
    pos = (pos + 15) & ~15
    for k in range(n):
        e = d[g + 16 + k * 16:g + 32 + k * 16]
        name = e[:12].split(b'\0')[0].decode('ascii')
        size = e[13] | (e[14] << 8) | (e[15] << 16)
        ents.append({'name': name, 'off': pos, 'size': size})
        pos = (pos + size + 15) & ~15
    return ents, pos


def read_all(path):
    d = open(path, 'rb').read()
    out = []
    for gi, g in enumerate(find_groups(d)):
        ents, end = read_group(d, g)
        for e in ents:
            raw = d[e['off']:e['off'] + e['size']]
            data = prs.unpack_chunk(raw, 0)[0] if raw[:4] == b'prs\0' else raw
            out.append({'group': gi, 'goff': g, 'name': e['name'], 'off': e['off'],
                        'size': e['size'], 'data': data})
    return d, out


def build_group(entries):
    """entries: list of (name, packed_bytes). Returns group bytes padded to 2048."""
    n = len(entries)
    hdr = b'fp' + struct.pack('<H', n) + b'\0' * 12
    dirb = bytearray()
    body = bytearray()
    for name, blob in entries:
        sz = len(blob)
        dirb += name.encode('ascii').ljust(12, b'\0') + bytes([0, sz & 0xFF, (sz >> 8) & 0xFF, sz >> 16])
        body += blob
        body += b'\0' * ((-len(blob)) % 16)
    g = hdr + dirb
    g += b'\0' * ((-len(g)) % 16)
    g += body
    g += b'\0' * ((-len(g)) % 2048)
    return bytes(g)


if __name__ == '__main__':
    src = sys.argv[1]
    dst = sys.argv[2]
    d, files = read_all(src)
    os.makedirs(dst, exist_ok=True)
    for f in files:
        open(os.path.join(dst, f['name']), 'wb').write(f['data'])
    print(len(files), 'files')
