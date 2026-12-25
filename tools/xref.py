"""Find references to addresses in an SH-2 binary: literal-pool words and bsr/bra targets.
Usage: python tools/xref.py <file> <load_hex> <addr_hex> [addr_hex ...]
"""
import struct
import sys


def xrefs(data, base, target):
    res = []
    for o in range(0, len(data) - 3, 2):
        if o % 4 == 0 and struct.unpack('>I', data[o:o + 4])[0] == target:
            res.append(('lit', base + o))
        code = struct.unpack('>H', data[o:o + 2])[0]
        if code >> 12 in (0xA, 0xB):
            d = code & 0xFFF
            if d & 0x800:
                d -= 0x1000
            if base + o + 4 + d * 2 == target:
                res.append(('bsr' if code >> 12 == 0xB else 'bra', base + o))
    return res


if __name__ == '__main__':
    data = open(sys.argv[1], 'rb').read()
    base = int(sys.argv[2], 16)
    for a in sys.argv[3:]:
        t = int(a, 16)
        print(hex(t), [(k, hex(v)) for k, v in xrefs(data, base, t)])
