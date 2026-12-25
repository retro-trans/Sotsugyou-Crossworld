"""Disassemble SCR bytecode (interpreter 0x06019960): py -3.11 tools/scrdis.py SM064 [...]

Follows jumps from offset 0 and from every menu entry; data in between is not shown.
Conditions: r5 op r6 codes are passed to 0x060196F0 as they are.
"""
import os
import struct
import sys

ROOT = os.path.abspath(os.path.join(os.path.dirname(__file__), '..'))
KERNEL = os.path.join(ROOT, 'work', 'source', 'files', '0KERNEL.BIN')
_k = open(KERNEL, 'rb').read()
NARGS = [_k[0x1A0F0 + 2 * i] for i in range(47)]
NAMES = {0: 'if_flag1', 1: 'if_flag2', 2: 'if_var', 3: 'if_tmp', 4: 'set_flag1', 5: 'set_flag2', 6: 'var', 7: 'tmp',
         8: 'goto', 9: 'menu', 10: 'del_item', 11: 'use_menu', 12: 'add_menu', 13: 'cut_menu', 14: 'RETURN', 15: 'if_time',
         16: 'bg', 17: 'set_time', 18: 'if_day', 19: 'day+=', 20: 'day=', 21: 'call', 22: 'ret', 24: 'if_open',
         25: 'text_inline', 26: 'chara_off', 27: 'chara', 34: 'msg', 35: 'music', 42: 'SCENE', 43: 'save', 46: 'event_cg'}
JUMP = {0: 2, 1: 2, 2: 3, 3: 3, 8: 0, 15: 3, 18: 2, 21: 0, 24: 2, 12: 0}   # op -> index of the jump argument
STOP = {8, 14, 22, 42}


def dis(d):
    out, todo, seen = {}, [0], set()
    for i in range(len(d) - 5):                    # menu entries: 01|00 00 <s16> text
        pass
    while todo:
        pc = todo.pop()
        while 0 <= pc < len(d) and pc not in seen:
            seen.add(pc)
            op = d[pc]
            if op >= 47:
                out[pc] = ('??', [op], None)
                break
            n = NARGS[op]
            a = list(struct.unpack('<%dh' % n, d[pc + 1:pc + 1 + 2 * n])) if pc + 1 + 2 * n <= len(d) else []
            nx = pc + 1 + 2 * n
            tgt = None
            if op in JUMP and len(a) > JUMP[op]:
                tgt = nx + a[JUMP[op]]
                todo.append(tgt)
            out[pc] = (NAMES.get(op, 'op%02d' % op), a, tgt)
            if op == 11 and a:                     # menu table: s16 count, u8, then entries
                m = nx + a[0]
                out[pc] = ('use_menu', a, m)
                cnt = struct.unpack('<h', d[m:m + 2])[0] if m + 2 <= len(d) else 0
                q = m + 3
                for _ in range(max(0, min(cnt, 16))):
                    if q + 4 > len(d):
                        break
                    rel = struct.unpack('<h', d[q + 2:q + 4])[0]
                    e = d.find(b'\0', q + 4)
                    todo.append(q + 2 + rel)
                    todo.append(q + 4 + rel)
                    q = e + 1
            if op in STOP:
                break
            if op == 25:
                nx = d.find(b'\0', nx) + 1
            pc = nx
    return out


if __name__ == '__main__':
    for name in sys.argv[1:]:
        d = open(os.path.join(ROOT, 'work', 'source', 'scr', name + '.SCR'), 'rb').read()
        print('==', name, len(d))
        for pc, (n, a, t) in sorted(dis(d).items()):
            print('%04x %-12s %s%s' % (pc, n, a, '  -> %04x' % t if t is not None else ''))
