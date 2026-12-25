"""Small two-pass SH-2 assembler (subset) for the translation patches.

Syntax (GNU-like, one statement per line, ';' or '!' comments):
    .org 0x00231000          set location counter (absolute address)
    label:                   define label
    .equ NAME, expr          constant
    .long expr[, ...]        32-bit big-endian
    .word expr[, ...]        16-bit
    .byte expr[, ...]
    .align 2|4
    .ascii "text" / .asciz "text"
    mov.l @(label,pc),r1  or  mov.l label,r1   PC-relative literal load (label must be 4-aligned)
    mov.w label,r1                             PC-relative 16-bit load
    mova label,r0
    bra/bsr/bt/bf/bt/s/bf/s label
Expressions: python-evaluated with labels/constants in scope (e.g. LABEL+4, 0x10<<2).
"""
import re
import struct
import sys

REG = {('r%d' % i): i for i in range(16)}
REG['sp'] = 15


class AsmError(Exception):
    pass


def r(x):
    x = x.strip().lower()
    if x not in REG:
        raise AsmError('bad register %r' % x)
    return REG[x]


class Assembler:
    def __init__(self):
        self.syms = {}
        self.out = {}  # addr -> bytes

    def ev(self, expr, final):
        expr = expr.strip()
        try:
            return int(eval(expr, {'__builtins__': {}}, self.syms))
        except NameError:
            if final:
                raise AsmError('undefined symbol in %r' % expr)
            return 0
        except SyntaxError:
            raise AsmError('bad expression %r' % expr)

    def assemble(self, text):
        lines = []
        for ln, raw in enumerate(text.splitlines(), 1):
            s = strip_comment(raw).strip()
            if s:
                lines.append((ln, s))
        for final in (False, True):
            self.pc = 0
            self.blob = []  # (addr, bytes)
            for ln, s in lines:
                try:
                    self.stmt(s, final)
                except AsmError as e:
                    raise AsmError('line %d: %s: %s' % (ln, s, e))
        return self.blob

    def emit(self, b):
        self.blob.append((self.pc, b))
        self.pc += len(b)

    def w16(self, v):
        self.emit(struct.pack('>H', v & 0xFFFF))

    def stmt(self, s, final):
        m = re.match(r'^([A-Za-z_.][\w.]*):\s*(.*)$', s)
        if m and not s.startswith('.'):
            name = m.group(1)
            if final and self.syms.get(name) != self.pc:
                raise AsmError('label %s moved (%x -> %x)' % (name, self.syms.get(name, -1), self.pc))
            self.syms[name] = self.pc
            s = m.group(2).strip()
            if not s:
                return
        parts = s.split(None, 1)
        op = parts[0].lower()
        args = parts[1] if len(parts) > 1 else ''
        if op.startswith('.'):
            return self.directive(op, args, final)
        self.insn(op, args, final)

    def directive(self, op, args, final):
        if op == '.org':
            self.pc = self.ev(args, True)
        elif op == '.equ':
            n, e = args.split(',', 1)
            self.syms[n.strip()] = self.ev(e, final)
        elif op in ('.long', '.word', '.byte'):
            fmt = {'.long': '>I', '.word': '>H', '.byte': '>B'}[op]
            mask = {'.long': 0xFFFFFFFF, '.word': 0xFFFF, '.byte': 0xFF}[op]
            for a in split_args(args):
                self.emit(struct.pack(fmt, self.ev(a, final) & mask))
        elif op == '.align':
            n = self.ev(args, True)
            while self.pc % n:
                self.emit(b'\x00\x09' if n >= 2 and self.pc % 2 == 0 else b'\x00')
        elif op in ('.ascii', '.asciz'):
            t = eval(args)
            b = t.encode('latin1') if isinstance(t, str) else t
            self.emit(b + (b'\0' if op == '.asciz' else b''))
        elif op == '.space':
            self.emit(b'\0' * self.ev(args, True))
        else:
            raise AsmError('unknown directive ' + op)

    def disp_pc(self, target, scale, final, maxv):
        base = (self.pc + 4) & ~3 if scale == 4 else self.pc + 4
        d = target - base
        if final and (d % scale or d < 0 or d // scale > maxv):
            raise AsmError('pc-relative target out of range (%x from %x)' % (target, self.pc))
        return d // scale

    def branch(self, target, bits, final):
        d = target - (self.pc + 4)
        if final:
            if d % 2:
                raise AsmError('odd branch target')
            lim = 1 << (bits - 1)
            if not -lim <= d // 2 < lim:
                raise AsmError('branch out of range')
        return (d // 2) & ((1 << bits) - 1)

    def insn(self, op, args, final):
        a = split_args(args)
        A = [x.strip().lower() for x in a]
        simple = {'nop': 0x0009, 'rts': 0x000B, 'clrt': 0x0008, 'sett': 0x0018, 'clrmac': 0x0028,
                  'div0u': 0x0019, 'rte': 0x002B}
        if op in simple:
            return self.w16(simple[op])
        one = {'shll': 0x4000, 'shlr': 0x4001, 'rotl': 0x4004, 'rotr': 0x4005, 'shll2': 0x4008,
               'shlr2': 0x4009, 'dt': 0x4010, 'cmp/pz': 0x4011, 'cmp/pl': 0x4015, 'shll8': 0x4018,
               'shlr8': 0x4019, 'shal': 0x4020, 'shar': 0x4021, 'rotcl': 0x4024, 'rotcr': 0x4025,
               'shll16': 0x4028, 'shlr16': 0x4029, 'movt': 0x0029}
        if op in one:
            return self.w16(one[op] | r(A[0]) << 8)
        if op in ('jsr', 'jmp'):
            return self.w16((0x400B if op == 'jsr' else 0x402B) | r(A[0].lstrip('@')) << 8)
        two = {'add': 0x300C, 'sub': 0x3008, 'and': 0x2009, 'or': 0x200B, 'xor': 0x200A, 'tst': 0x2008,
               'cmp/eq': 0x3000, 'cmp/hs': 0x3002, 'cmp/ge': 0x3003, 'cmp/hi': 0x3006, 'cmp/gt': 0x3007,
               'not': 0x6007, 'neg': 0x600B, 'extu.b': 0x600C, 'extu.w': 0x600D, 'exts.b': 0x600E,
               'exts.w': 0x600F, 'swap.b': 0x6008, 'swap.w': 0x6009, 'mulu.w': 0x200E, 'muls.w': 0x200F,
               'mul.l': 0x0007, 'addc': 0x300E, 'subc': 0x300A, 'dmulu.l': 0x3005, 'xtrct': 0x200D}
        imm_ops = {'add': 0x7000, 'and': 0xC900, 'or': 0xCB00, 'xor': 0xCA00, 'tst': 0xC800,
                   'cmp/eq': 0x8800}
        if op in imm_ops and A and A[0].startswith('#'):
            v = self.ev(a[0].strip()[1:], final)
            if op == 'add':
                return self.w16(0x7000 | r(A[1]) << 8 | (v & 0xFF))
            if A[1] != 'r0':
                raise AsmError(op + ' #imm only with r0')
            return self.w16(imm_ops[op] | (v & 0xFF))
        if op in two:
            return self.w16(two[op] | r(A[0]) << 4 | r(A[1]) << 8)
        if op in ('sts.l', 'lds.l'):
            regs = {'mach': 0, 'macl': 1, 'pr': 2}
            if op == 'sts.l':
                return self.w16(0x4002 | regs[A[0]] << 4 | r(A[1].replace('@-', '')) << 8)
            return self.w16(0x4006 | regs[A[1]] << 4 | r(A[0].replace('@', '').replace('+', '')) << 8)
        if op in ('sts', 'lds'):
            regs = {'mach': 0, 'macl': 1, 'pr': 2}
            if op == 'sts':
                return self.w16(0x000A | regs[A[0]] << 4 | r(A[1]) << 8)
            return self.w16(0x400A | regs[A[1]] << 4 | r(A[0]) << 8)
        if op in ('bra', 'bsr'):
            t = self.ev(a[0], final)
            return self.w16((0xA000 if op == 'bra' else 0xB000) | self.branch(t, 12, final))
        if op in ('bt', 'bf', 'bt/s', 'bf/s'):
            t = self.ev(a[0], final)
            base = {'bt': 0x8900, 'bf': 0x8B00, 'bt/s': 0x8D00, 'bf/s': 0x8F00}[op]
            return self.w16(base | self.branch(t, 8, final))
        if op == 'mova':
            t = self.ev(a[0], final)
            return self.w16(0xC700 | self.disp_pc(t, 4, final, 255))
        if op.startswith('mov'):
            return self.mov(op, a, A, final)
        raise AsmError('unknown instruction ' + op)

    def mov(self, op, a, A, final):
        sz = {'mov': None, 'mov.b': 0, 'mov.w': 1, 'mov.l': 2}.get(op)
        if op not in ('mov', 'mov.b', 'mov.w', 'mov.l'):
            raise AsmError('unknown ' + op)
        src, dst = A[0], A[1]
        if op == 'mov':
            if src.startswith('#'):
                v = self.ev(a[0].strip()[1:], final)
                if final and not -128 <= v <= 255:
                    raise AsmError('mov #imm out of range')
                return self.w16(0xE000 | r(dst) << 8 | (v & 0xFF))
            return self.w16(0x6003 | r(src) << 4 | r(dst) << 8)
        # PC-relative literal
        m = re.match(r'^@\((.+),\s*pc\)$', src)
        if (m or not src.startswith('@') and not src.startswith('r')) and dst in REG:
            lab = a[0].strip()
            if m:
                lab = re.match(r'^@\((.+),\s*pc\)$', lab, re.I).group(1)
            t = self.ev(lab, final)
            if sz == 2:
                return self.w16(0xD000 | r(dst) << 8 | self.disp_pc(t, 4, final, 255))
            if sz == 1:
                return self.w16(0x9000 | r(dst) << 8 | self.disp_pc(t, 2, final, 255))
            raise AsmError('mov.b has no pc-relative form')
        # loads
        if src.startswith('@'):
            if src.startswith('@(r0,'):
                rm = r(src[5:-1])
                return self.w16(0x000C | sz | rm << 4 | r(dst) << 8)
            m = re.match(r'^@\((.+),\s*(r\d+|gbr)\)$', src)
            if m:
                d = self.ev(m.group(1), final)
                if m.group(2) == 'gbr':
                    return self.w16(0xC400 | sz << 8 | (d >> sz))
                rm = r(m.group(2))
                if sz == 2:
                    return self.w16(0x5000 | r(dst) << 8 | rm << 4 | (d >> 2) & 15)
                if dst != 'r0':
                    raise AsmError('mov.b/w @(disp,Rm) needs r0 destination')
                return self.w16(0x8400 | sz << 8 | rm << 4 | (d >> sz) & 15)
            if src.endswith('+'):
                return self.w16(0x6004 | sz | r(src[1:-1]) << 4 | r(dst) << 8)
            return self.w16(0x6000 | sz | r(src[1:]) << 4 | r(dst) << 8)
        # stores
        if dst.startswith('@-'):
            return self.w16(0x2004 | sz | r(src) << 4 | r(dst[2:]) << 8)
        if dst.startswith('@(r0,'):
            return self.w16(0x0004 | sz | r(src) << 4 | r(dst[5:-1]) << 8)
        m = re.match(r'^@\((.+),\s*(r\d+|gbr)\)$', dst)
        if m:
            d = self.ev(m.group(1), final)
            if m.group(2) == 'gbr':
                return self.w16(0xC000 | sz << 8 | (d >> sz))
            rn = r(m.group(2))
            if sz == 2:
                return self.w16(0x1000 | rn << 8 | r(src) << 4 | (d >> 2) & 15)
            if src != 'r0':
                raise AsmError('mov.b/w Rm,@(disp,Rn) needs r0 source')
            return self.w16(0x8000 | sz << 8 | rn << 4 | (d >> sz) & 15)
        if dst.startswith('@'):
            return self.w16(0x2000 | sz | r(src) << 4 | r(dst[1:]) << 8)
        raise AsmError('bad mov operands')


def strip_comment(line):
    """Cut a ';' or '!' comment, ignoring those characters inside '...' / "..." literals
    (python-style escapes, as written by repr())."""
    q = None
    i = 0
    while i < len(line):
        ch = line[i]
        if q:
            if ch == '\\':
                i += 2
                continue
            if ch == q:
                q = None
        elif ch in '\'"':
            q = ch
        elif ch in ';!':
            return line[:i]
        i += 1
    return line


def split_args(s):
    out, depth, cur = [], 0, ''
    for ch in s:
        if ch == '(':
            depth += 1
        elif ch == ')':
            depth -= 1
        if ch == ',' and depth == 0:
            out.append(cur)
            cur = ''
        else:
            cur += ch
    if cur.strip():
        out.append(cur)
    return [x.strip() for x in out]


def assemble(text, syms=None):
    a = Assembler()
    if syms:
        a.syms.update(syms)
    blob = a.assemble(text)
    return blob, a.syms


def flatten(blob):
    """-> list of (start, bytes) contiguous chunks."""
    chunks = []
    for addr, b in sorted(blob):
        if chunks and chunks[-1][0] + len(chunks[-1][1]) == addr:
            chunks[-1] = (chunks[-1][0], chunks[-1][1] + b)
        else:
            chunks.append((addr, b))
    return chunks


if __name__ == '__main__':
    blob, syms = assemble(open(sys.argv[1]).read())
    for s, b in flatten(blob):
        print('%08x %d bytes' % (s, len(b)))
