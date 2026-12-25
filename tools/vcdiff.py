"""Minimal VCDIFF (RFC 3284) patches, the format xdelta3 reads and writes.

    py -3.11 tools/vcdiff.py encode SOURCE TARGET PATCH   (block-compare at equal offsets)
    py -3.11 tools/vcdiff.py decode SOURCE PATCH OUT

The encoder compares SOURCE and TARGET in BLOCK-sized pieces at the same offset (our builds
change files in place, plus data appended at the end), and emits COPY (from the source window)
for equal blocks and ADD for the rest. Only the default code table, no secondary compression,
VCD_ADLER32 checksums per window, windows of WIN bytes (below xdelta3's 16 MiB hard limit).
Apply with xdelta3:  xdelta3 -d -s SOURCE PATCH OUT
"""
import sys
import zlib

WIN = 8 << 20
BLOCK = 2352
MAGIC = b'\xd6\xc3\xc4\x00'
VCD_SOURCE, VCD_ADLER32 = 0x01, 0x04
ADD0, COPY0 = 1, 19      # default code table: ADD size 0, COPY mode 0 (VCD_SELF) size 0


def varint(n):
    out = [n & 0x7f]
    n >>= 7
    while n:
        out.append(0x80 | (n & 0x7f))
        n >>= 7
    return bytes(reversed(out))


def read_varint(b, p):
    n = 0
    while True:
        c = b[p]
        p += 1
        n = (n << 7) | (c & 0x7f)
        if not c & 0x80:
            return n, p


def encode(src, tgt):
    out = bytearray(MAGIC + b'\x00')
    for wo in range(0, len(tgt), WIN):
        t = tgt[wo:wo + WIN]
        s = src[wo:wo + len(t)] if wo < len(src) else b''
        data, inst, addr = bytearray(), bytearray(), bytearray()
        ops = []                       # (kind, start, length) in window coordinates
        for bo in range(0, len(t), BLOCK):
            kind = 'C' if t[bo:bo + BLOCK] == s[bo:bo + BLOCK] and bo + BLOCK <= len(s) else 'A'
            ln = min(BLOCK, len(t) - bo)
            if ops and ops[-1][0] == kind and ops[-1][1] + ops[-1][2] == bo:
                ops[-1] = (kind, ops[-1][1], ops[-1][2] + ln)
            else:
                ops.append((kind, bo, ln))
        for kind, st, ln in ops:
            if kind == 'C':
                inst += bytes([COPY0]) + varint(ln)
                addr += varint(st)     # VCD_SELF: absolute address in source segment
            else:
                inst += bytes([ADD0]) + varint(ln)
                data += t[st:st + ln]
        body = (varint(len(t)) + b'\x00' + varint(len(data)) + varint(len(inst)) + varint(len(addr))
                + (zlib.adler32(t) & 0xffffffff).to_bytes(4, 'big') + data + inst + addr)
        if s:
            out += bytes([VCD_SOURCE | VCD_ADLER32]) + varint(len(s)) + varint(wo)
        else:
            out += bytes([VCD_ADLER32])
        out += varint(len(body)) + body
    return bytes(out)


def decode(src, patch):
    assert patch[:4] == MAGIC and patch[4] == 0, 'unsupported header'
    p = 5
    out = bytearray()
    while p < len(patch):
        ind = patch[p]
        p += 1
        s = b''
        if ind & VCD_SOURCE:
            sl, p = read_varint(patch, p)
            sp, p = read_varint(patch, p)
            s = src[sp:sp + sl]
        blen, p = read_varint(patch, p)
        q = p
        p += blen
        tl, q = read_varint(patch, q)
        q += 1                                   # delta indicator
        dl, q = read_varint(patch, q)
        il, q = read_varint(patch, q)
        al, q = read_varint(patch, q)
        ck = patch[q:q + 4] if ind & VCD_ADLER32 else None
        q += 4 if ck else 0
        data, inst, addr = patch[q:q + dl], patch[q + dl:q + dl + il], patch[q + dl + il:q + dl + il + al]
        t = bytearray()
        di = ii = ai = 0
        while ii < len(inst):
            op = inst[ii]
            ii += 1
            n, ii = read_varint(inst, ii)
            if op == ADD0:
                t += data[di:di + n]
                di += n
            elif op == COPY0:
                a, ai = read_varint(addr, ai)
                t += s[a:a + n]
            else:
                raise ValueError('opcode %d not supported by this decoder' % op)
        assert len(t) == tl
        if ck:
            assert (zlib.adler32(t) & 0xffffffff).to_bytes(4, 'big') == ck, 'checksum mismatch'
        out += t
    return bytes(out)


if __name__ == '__main__':
    cmd = sys.argv[1]
    if cmd == 'encode':
        src = open(sys.argv[2], 'rb').read()
        tgt = open(sys.argv[3], 'rb').read()
        pat = encode(src, tgt)
        assert decode(src, pat) == tgt, 'round trip failed'
        open(sys.argv[4], 'wb').write(pat)
        print('patch %d bytes (verified)' % len(pat))
    elif cmd == 'decode':
        src = open(sys.argv[2], 'rb').read()
        open(sys.argv[4], 'wb').write(decode(src, open(sys.argv[3], 'rb').read()))
