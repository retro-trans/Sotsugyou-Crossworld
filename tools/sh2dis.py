"""Minimal SH-2 (Saturn) disassembler.

Usage: python tools/sh2dis.py <file> <load_addr_hex> <start_hex> <end_hex>
Addresses are CPU addresses (file offset = addr - load).
"""
import struct
import sys


def dis1(code, pc, mem=None):
    """Return text for the 16-bit opcode at pc. mem(addr,size) optional for literal pool."""
    n = (code >> 8) & 15
    m = (code >> 4) & 15
    i8 = code & 0xff
    d4 = code & 15
    s8 = i8 - 256 if i8 & 0x80 else i8
    top = code >> 12
    R = lambda x: 'r%d' % x

    def lit(sz):
        if sz == 2:
            a = pc + 4 + i8 * 2
        else:
            a = ((pc + 4) & ~3) + i8 * 4
        v = mem(a, sz) if mem else None
        return a, v

    fixed = {
        0x0009: 'nop', 0x000b: 'rts', 0x0008: 'clrt', 0x0018: 'sett', 0x0028: 'clrmac',
        0x0019: 'div0u', 0x002b: 'rte', 0x001b: 'sleep',
    }
    if code in fixed:
        return fixed[code]
    if top == 0:
        lo = code & 15
        lo8 = code & 0xff
        if lo == 2:
            return 'stc %s,%s' % (['sr', 'gbr', 'vbr', '?'][m & 3], R(n))
        if lo == 3:
            return {0: 'bsrf %s' % R(n), 2: 'braf %s' % R(n)}.get(m, '.word 0x%04x' % code)
        if lo == 4: return 'mov.b %s,@(r0,%s)' % (R(m), R(n))
        if lo == 5: return 'mov.w %s,@(r0,%s)' % (R(m), R(n))
        if lo == 6: return 'mov.l %s,@(r0,%s)' % (R(m), R(n))
        if lo == 7: return 'mul.l %s,%s' % (R(m), R(n))
        if lo == 0xc: return 'mov.b @(r0,%s),%s' % (R(m), R(n))
        if lo == 0xd: return 'mov.w @(r0,%s),%s' % (R(m), R(n))
        if lo == 0xe: return 'mov.l @(r0,%s),%s' % (R(m), R(n))
        if lo == 0xf: return 'mac.l @%s+,@%s+' % (R(m), R(n))
        if lo8 == 0x29: return 'movt %s' % R(n)
        if lo == 0xa:
            return 'sts %s,%s' % (['mach', 'macl', 'pr', '?'][m & 3], R(n))
        return '.word 0x%04x' % code
    if top == 1:
        return 'mov.l %s,@(%d,%s)' % (R(m), d4 * 4, R(n))
    if top == 2:
        ops = ['mov.b %s,@%s', 'mov.w %s,@%s', 'mov.l %s,@%s', '?', 'mov.b %s,@-%s', 'mov.w %s,@-%s',
               'mov.l %s,@-%s', 'div0s %s,%s', 'tst %s,%s', 'and %s,%s', 'xor %s,%s', 'or %s,%s',
               'cmp/str %s,%s', 'xtrct %s,%s', 'mulu.w %s,%s', 'muls.w %s,%s']
        return ops[d4] % (R(m), R(n))
    if top == 3:
        ops = ['cmp/eq', '?', 'cmp/hs', 'cmp/ge', 'div1', 'dmulu.l', 'cmp/hi', 'cmp/gt', 'sub', '?',
               'subc', 'subv', 'add', 'dmuls.l', 'addc', 'addv']
        return '%s %s,%s' % (ops[d4], R(m), R(n))
    if top == 4:
        lo8 = code & 0xff
        t = {0x00: 'shll', 0x01: 'shlr', 0x04: 'rotl', 0x05: 'rotr', 0x08: 'shll2', 0x09: 'shlr2',
             0x10: 'dt', 0x11: 'cmp/pz', 0x15: 'cmp/pl', 0x18: 'shll8', 0x19: 'shlr8', 0x20: 'shal',
             0x21: 'shar', 0x24: 'rotcl', 0x25: 'rotcr', 0x28: 'shll16', 0x29: 'shlr16',
             0x0b: 'jsr @', 0x2b: 'jmp @', 0x1b: 'tas.b @'}
        if lo8 in t:
            s = t[lo8]
            return (s + R(n)) if s.endswith('@') else '%s %s' % (s, R(n))
        if lo8 in (0x0e, 0x1e, 0x2e):
            return 'ldc %s,%s' % (R(n), ['sr', 'gbr', 'vbr'][lo8 >> 4])
        if lo8 in (0x07, 0x17, 0x27):
            return 'ldc.l @%s+,%s' % (R(n), ['sr', 'gbr', 'vbr'][lo8 >> 4])
        if lo8 in (0x03, 0x13, 0x23):
            return 'stc.l %s,@-%s' % (['sr', 'gbr', 'vbr'][lo8 >> 4], R(n))
        if lo8 in (0x0a, 0x1a, 0x2a):
            return 'lds %s,%s' % (R(n), ['mach', 'macl', 'pr'][lo8 >> 4])
        if lo8 in (0x06, 0x16, 0x26):
            return 'lds.l @%s+,%s' % (R(n), ['mach', 'macl', 'pr'][lo8 >> 4])
        if lo8 in (0x02, 0x12, 0x22):
            return 'sts.l %s,@-%s' % (['mach', 'macl', 'pr'][lo8 >> 4], R(n))
        if d4 == 0xf:
            return 'mac.w @%s+,@%s+' % (R(m), R(n))
        return '.word 0x%04x' % code
    if top == 5:
        return 'mov.l @(%d,%s),%s' % (d4 * 4, R(m), R(n))
    if top == 6:
        ops = ['mov.b @%s,%s', 'mov.w @%s,%s', 'mov.l @%s,%s', 'mov %s,%s', 'mov.b @%s+,%s',
               'mov.w @%s+,%s', 'mov.l @%s+,%s', 'not %s,%s', 'swap.b %s,%s', 'swap.w %s,%s',
               'negc %s,%s', 'neg %s,%s', 'extu.b %s,%s', 'extu.w %s,%s', 'exts.b %s,%s',
               'exts.w %s,%s']
        return ops[d4] % (R(m), R(n))
    if top == 7:
        return 'add #%d,%s' % (s8, R(n))
    if top == 8:
        sub = (code >> 8) & 15
        if sub == 0: return 'mov.b r0,@(%d,%s)' % (d4, R(m))
        if sub == 1: return 'mov.w r0,@(%d,%s)' % (d4 * 2, R(m))
        if sub == 4: return 'mov.b @(%d,%s),r0' % (d4, R(m))
        if sub == 5: return 'mov.w @(%d,%s),r0' % (d4 * 2, R(m))
        if sub == 8: return 'cmp/eq #%d,r0' % s8
        tgt = pc + 4 + s8 * 2
        if sub == 9: return 'bt 0x%08x' % tgt
        if sub == 0xb: return 'bf 0x%08x' % tgt
        if sub == 0xd: return 'bt/s 0x%08x' % tgt
        if sub == 0xf: return 'bf/s 0x%08x' % tgt
        return '.word 0x%04x' % code
    if top == 9:
        a, v = lit(2)
        return 'mov.w @(0x%08x),%s  ; =0x%s' % (a, R(n), '%04x' % v if v is not None else '?')
    if top in (0xa, 0xb):
        d12 = code & 0xfff
        if d12 & 0x800: d12 -= 0x1000
        return '%s 0x%08x' % ('bra' if top == 0xa else 'bsr', pc + 4 + d12 * 2)
    if top == 0xc:
        sub = (code >> 8) & 15
        names = {0: 'mov.b r0,@(%d,gbr)' % i8, 1: 'mov.w r0,@(%d,gbr)' % (i8 * 2),
                 2: 'mov.l r0,@(%d,gbr)' % (i8 * 4), 3: 'trapa #%d' % i8,
                 4: 'mov.b @(%d,gbr),r0' % i8, 5: 'mov.w @(%d,gbr),r0' % (i8 * 2),
                 6: 'mov.l @(%d,gbr),r0' % (i8 * 4),
                 7: 'mova @(0x%08x),r0' % (((pc + 4) & ~3) + i8 * 4),
                 8: 'tst #0x%x,r0' % i8, 9: 'and #0x%x,r0' % i8, 0xa: 'xor #0x%x,r0' % i8,
                 0xb: 'or #0x%x,r0' % i8, 0xc: 'tst.b #0x%x,@(r0,gbr)' % i8,
                 0xd: 'and.b #0x%x,@(r0,gbr)' % i8, 0xe: 'xor.b #0x%x,@(r0,gbr)' % i8,
                 0xf: 'or.b #0x%x,@(r0,gbr)' % i8}
        return names[sub]
    if top == 0xd:
        a, v = lit(4)
        return 'mov.l @(0x%08x),%s  ; =0x%s' % (a, R(n), '%08x' % v if v is not None else '?')
    if top == 0xe:
        return 'mov #%d,%s' % (s8, R(n))
    return '.word 0x%04x' % code


class Image:
    def __init__(self, data, base):
        self.data = data
        self.base = base

    def rd(self, a, sz):
        o = a - self.base
        if o < 0 or o + sz > len(self.data):
            return None
        return int.from_bytes(self.data[o:o + sz], 'big')

    def dis(self, start, end):
        lines = []
        for pc in range(start, end, 2):
            c = self.rd(pc, 2)
            if c is None:
                break
            lines.append('%08x: %04x  %s' % (pc, c, dis1(c, pc, self.rd)))
        return lines


if __name__ == '__main__':
    f, base, s, e = sys.argv[1], int(sys.argv[2], 16), int(sys.argv[3], 16), int(sys.argv[4], 16)
    img = Image(open(f, 'rb').read(), base)
    print('\n'.join(img.dis(s, e)))
