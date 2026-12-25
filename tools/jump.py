"""Debug only: run a kernel routine from the title menu in the running emulator (RAM patch, never in a build).

    py -3.11 tools/jump.py ADDR [r4] [r5] [seconds] [outdir]

Start the game, leave it on the title screen, then run this. The title menu calls the save check
through the pointer at 0x06017BB0; it is redirected to a stub that loads r4/r5 and jumps to ADDR.
Useful: 0601AF3E staff roll (r4 = heroine 0-11, r5 = 0 / 1 picks the end card),
        0601AE00 settings screen, 06016E7E message box (r4 = string address, r5 = 1 wait).
"""
import os
import struct
import sys
import time

sys.path.insert(0, os.path.dirname(__file__))
import emu

HOOK, HOOK_ORIG = 0x06017BB0, 0x06019374
STUB = 0x0023C800          # unused tail of the English text blob area


def go(p, addr, r4=0, r5=0):
    code = struct.pack('>HHHHHH', 0xD402, 0xD503, 0xD003, 0x402B, 0x0009, 0x0009)
    p.write(STUB, code + struct.pack('>III', r4, r5, addr))
    assert p.read(STUB, 12) == code
    p.write(HOOK, struct.pack('>I', STUB))
    emu.pad(p, 'START')


def main():
    a = sys.argv[1:]
    p = emu.Proc()
    p.locate()
    r4 = int(a[1], 0) if len(a) > 1 else 0
    r5 = int(a[2], 0) if len(a) > 2 else 0
    secs = float(a[3]) if len(a) > 3 else 60
    out = a[4] if len(a) > 4 else os.path.join(emu.ROOT, 'work', 'ui', 'shots', 'jump')
    os.makedirs(out, exist_ok=True)
    assert p.read(HOOK, 4) in (struct.pack('>I', HOOK_ORIG), struct.pack('>I', STUB))
    go(p, int(a[0], 16), r4, r5)
    t0 = time.time()
    n = 0
    while time.time() - t0 < secs:
        time.sleep(2.0)
        emu.snap(os.path.join(out, 's%03d.png' % n))
        n += 1
    p.write(HOOK, struct.pack('>I', HOOK_ORIG))
    print(n, 'shots in', out)


if __name__ == '__main__':
    main()
