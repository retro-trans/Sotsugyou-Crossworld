"""SCR.MRG "prs" LZ codec (reimplemented from 0KERNEL.BIN routine at 0x06014CF6).

Chunk = 16-byte header: 'prs\\0', u32le uncompressed size, u32le compressed size, 4x00,
then the stream.
Stream: 16-bit LE flag words, consumed MSB first. The next flag word is fetched
*immediately after* the 16th bit is taken, i.e. before the 16th item's data.
  bit 1 -> literal byte
  bit 0 -> b0, b1: offset = ((b1 & 0x0F) << 8) | b0  (1..4095 back from output pos)
           length = b1 >> 4; if 0: length = next byte + 15; length += 2
Decoding stops when the uncompressed size is reached.
"""
import struct


def decompress(src, usize):
    out = bytearray()
    i = 0
    flags = src[i] | (src[i + 1] << 8); i += 2
    cnt = 16
    while len(out) < usize:
        bit = flags & 0x8000
        flags = (flags << 1) & 0xFFFF
        cnt -= 1
        if cnt == 0:
            cnt = 16
            flags = src[i] | (src[i + 1] << 8); i += 2
        if bit:
            out.append(src[i]); i += 1
        else:
            b0 = src[i]; b1 = src[i + 1]; i += 2
            ln = b1 >> 4
            if ln == 0:
                ln = src[i] + 15; i += 1
            ln += 2
            off = ((b1 & 0x0F) << 8) | b0
            p = len(out) - off
            for k in range(ln):
                out.append(out[p + k])
    return bytes(out[:usize]), i


def compress(data):
    """Greedy LZ encoder producing a stream the game's decoder accepts."""
    n = len(data)
    items = []  # (True, byte) or (False, off, len)
    pos = 0
    # simple hash chain over 3-byte prefixes
    head = {}
    prev = [-1] * n
    def insert(p):
        if p + 2 < n:
            key = data[p:p + 3]
            prev[p] = head.get(key, -1)
            head[key] = p
    MAXLEN = 255 + 15 + 2
    while pos < n:
        best_len = 0; best_off = 0
        if pos + 2 < n:
            cand = head.get(data[pos:pos + 3], -1)
            tries = 0
            while cand >= 0 and pos - cand <= 0xFFF and tries < 256:
                l = 0
                mx = min(MAXLEN, n - pos)
                while l < mx and data[cand + l] == data[pos + l]:
                    l += 1
                if l > best_len:
                    best_len = l; best_off = pos - cand
                    if l == mx:
                        break
                cand = prev[cand]; tries += 1
        if best_len >= 3:
            items.append((False, best_off, best_len))
            for k in range(best_len):
                insert(pos + k)
            pos += best_len
        else:
            items.append((True, data[pos]))
            insert(pos)
            pos += 1
    # serialise with the "early reload" flag rule
    out = bytearray()
    groups = [items[k:k + 16] for k in range(0, len(items), 16)]
    if not groups:
        groups = [[]]

    def flagword(g):
        f = 0
        for k, it in enumerate(g):
            if it[0]:
                f |= 0x8000 >> k
        return f

    def itembytes(it):
        if it[0]:
            return bytes([it[1]])
        off, ln = it[1], it[2]
        L = ln - 2
        if 1 <= L <= 15:
            return bytes([off & 0xFF, (L << 4) | (off >> 8)])
        return bytes([off & 0xFF, off >> 8, L - 15])

    out += struct.pack('<H', flagword(groups[0]))
    for gi, g in enumerate(groups):
        for k, it in enumerate(g):
            if k == 15:
                nxt = groups[gi + 1] if gi + 1 < len(groups) else []
                out += struct.pack('<H', flagword(nxt))
            out += itembytes(it)
    return bytes(out)


def pack_chunk(data):
    comp = compress(data)
    return b'prs\0' + struct.pack('<II', len(data), len(comp)) + b'\0' * 4 + comp


def unpack_chunk(buf, pos):
    assert buf[pos:pos + 4] == b'prs\0'
    u, c = struct.unpack('<II', buf[pos + 4:pos + 12])
    data, used = decompress(buf[pos + 16:pos + 16 + c], u)
    return data, u, c, used
