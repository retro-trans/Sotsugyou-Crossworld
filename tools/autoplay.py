"""Debug only: play the game unattended in the project emulator and log what is shown.

    py -3.11 tools/autoplay.py "<disc.cue>" OUTDIR [seconds] [seed] [heroine A-L] [day | finale | ending | Sxnnn] [affection]

With a heroine letter the map screen is skipped (RAM patch) and each trip goes to the place where
DAYnn.SCH has her next unseen scene, her affection is
set to 16 in RAM from 14 August (SM000 ends the game on the 18th if nobody reaches 10), the
balloon progress to 20 from 20 August (SM091 ends it on the 25th otherwise), and the
first entry is taken in the final choice at SM064 (Reiko, if met; letter A is Kiyomi). A day (6-25) moves the
calendar there, in RAM, as soon as free roam starts on 5 August.

'finale' (A-G) moves the calendar to each gate in turn and lets the game's scripts choose the scenes:
15 August (invitation, Sx089), 18 August (date, Sx085), 25 August (race, SM063 to SM064). It sets her
affection (default 16), the balloon progress, flag 186 for B and flag 150 for F, then picks her in SM064.
'ending' (A-L) replaces the next script opcode with a jump to SM064 and picks her there.
A scene name (SC091) jumps to that scene the same way.

Presses C through dialogue, picks menu / map entries (least used first, then random) and writes
OUTDIR/log.jsonl: every formatted text, every choice, every stall. Checks that no box page has
more than 3 rows. Screenshots: one every 60 s, second pages of split lines (first 8), stalls, and each new interpreter state. Raise MainSpeedFactor in the emulator profile (Ymir.toml) to run it faster.
Interpreter state word 0x060512B0: 0 idle, 1 effect/scene change, 2 text, 4 menu, 9 jingle, others see
docs/formats.md. Menu entries: count 0x060511CE, 12-byte records at 0x060511D0.
"""
import json
import os
import random
import re
import sys
import time
from collections import Counter

sys.path.insert(0, os.path.dirname(__file__))
import emu

BUF, TW, KIND = 0x0604EB88, 0x0604E8B0, 0x060512B0
STATE = 0x0605259A          # script variables (halfwords), date at +0x40
FLAGS = 0x0605263A          # story flags, one byte each
PC = 0x060512AC             # address of the next script opcode while the interpreter waits
# SM064 list order: heroine letter -> (variables that must be non-zero, flags that must be set)
FINAL = [('H', (), ()), ('A', (1,), ()), ('C', (3,), ()), ('I', (8,), ()), ('B', (2,), ()), ('J', (), (158,)),
         ('K', (), (11,)), ('L', (), (160,)), ('D', (4,), ()), ('E', (5,), ()), ('F', (6,), (300,)), ('G', (7,), ())]


MAP, MAPLOC = 0x0601A984, 0x0601A990      # map screen (returns the location); mailbox inside its body


def schedule(day):
    """-> {(hour, location): (character, scene)}"""
    f = os.path.join(emu.ROOT, 'work', 'source', 'scr', 'DAY%02d.SCH' % day)
    if not os.path.exists(f):
        return {}
    d = open(f, 'rb').read()
    return {((c + 6) % 24, loc): (d[i + 1], d[i]) for loc in range(50) for c in range(24)
            for i in [2 * (loc * 24 + c)] if d[i + 1] != 0xFF}


def pages(b):
    return [re.sub(rb'@\w+\([^)]*\)', b'', p) for p in b.split(b'@CLS()')]


def listed(p, f):
    return all(p.read(STATE + 2 * v, 2) != b'\0\0' for v in f[1]) and all(p.read(FLAGS + n, 1) != b'\0' for n in f[2])


def ready(p, who, love):
    """Affection and the story flags a route needs, in RAM."""
    p.write(STATE, b'\0\x14')                          # balloon progress
    if who < 7:
        p.write(STATE + 2 * (who + 1), love.to_bytes(2, 'big'))
    else:
        p.write(STATE + 2 * (31 - (who - 7)), love.to_bytes(2, 'big'))    # H-L: SM095-SM099 test variables 31-27
    for n in {1: (186,), 5: (150, 300), 9: (158,), 10: (11,), 11: (160,)}.get(who, ()):
        p.write(FLAGS + n, b'\1')
    if who == 8:
        p.write(STATE + 16, b'\0\1')


def main():
    disc, out = sys.argv[1], sys.argv[2]
    secs = float(sys.argv[3]) if len(sys.argv) > 3 else 600
    rnd = random.Random(int(sys.argv[4]) if len(sys.argv) > 4 else 1)
    who = 'ABCDEFGHIJKLM'.index(sys.argv[5]) if len(sys.argv) > 5 else None
    mode = sys.argv[6] if len(sys.argv) > 6 else ''
    jump = int(mode) if mode.isdigit() else None
    love = int(sys.argv[7]) if len(sys.argv) > 7 else 16
    stage = 0
    os.makedirs(out, exist_ok=True)
    log = open(os.path.join(out, 'log.jsonl'), 'w', encoding='utf-8')
    for attempt in range(4):
        emu.start(disc)
        time.sleep(6)
        p = emu.Proc()
        if p.locate()[0] and emu.to_title_menu(p, tries=50, gap=.6):
            break
        print('no title menu, starting again', flush=True)
    else:
        raise SystemExit('no title menu')
    t0 = time.time()
    used, kinds, last, moved, shots = Counter(), set(), None, time.time(), 0
    lasttext, nextshot, stalls = None, 0, 0

    def w(**k):
        k['t'] = round(time.time() - t0, 1)
        log.write(json.dumps(k, ensure_ascii=False) + '\n')
        log.flush()

    def shot(name):
        nonlocal shots
        shots += 1
        f = '%04d_%s.png' % (shots, name)
        try:
            emu.snap(os.path.join(out, f))
        except RuntimeError:
            return None
        return f

    if who is not None:                     # mov.l lit,r1 / mov.w @r1,r0 / rts / nop / lit
        p.write(MAPLOC, b'\0\x0e')
        p.write(MAP, bytes.fromhex('d101 6011 000b 0009'.replace(' ', '')) + MAPLOC.to_bytes(4, 'big'))
    met, brk, goal = set(), 0, None
    while time.time() - t0 < secs:
        kind = p.u32(KIND)
        buf = p.read(BUF, 0x2000).split(b'\0')[0]
        pos = p.u32(TW + 12)
        var = p.read(STATE, 0x58)
        menu = p.read(0x060511CE, 2 + 12 * 12)
        v16 = lambda o: int.from_bytes(var[o:o + 2], 'big', signed=True)
        if (v16(0x52), v16(0x54)) not in met:
            met.add((v16(0x52), v16(0x54)))
            w(ev='scene', scene='S%s%03d' % ('ABCDEFGHIJKLM'[v16(0x52) % 13], v16(0x54)), date=var[0x40:0x50].hex())
        if who is not None:
            day, hour = v16(0x42), v16(0x44)
            opts = sorted(((h - hour) % 24, h, l) for (h, l), c in schedule(day).items()
                          if c[0] == who and c not in met and (h - 6) % 24 >= (hour - 6) % 24)
            loc = opts[0][2] if opts else 14
            if mode in ('finale', 'ending'):
                opts, loc = [], 15
            if loc != goal:
                goal = loc
                p.write(MAPLOC, loc.to_bytes(2, 'big'))
                w(ev='goal', loc=loc, wait=opts[0][0] if opts else None)
            if not mode in ('finale', 'ending') and day >= 14 and int.from_bytes(p.read(STATE + 2 * (who + 1), 2), 'big') < 16:
                p.write(STATE + 2 * (who + 1), b'\0\x10')   # affection: < 10 on 18 August is a game over
                w(ev='boost', day=day)
            if not mode in ('finale', 'ending') and day >= 20 and int.from_bytes(p.read(STATE, 2), 'big') < 20:
                p.write(STATE, b'\0\x14')                    # balloon progress: SM091 needs 20 on 25 August
                w(ev='boost', day=day, var=0)
        if brk < 8 and kind == 2 and re.search(rb'[^"\')]@WaitPad\(\)@CLS\(\)\x17', p.read(BUF, max(0, min(0x1000, pos - BUF)))[-150:]):
            brk += 1
            w(ev='pagebreak', shot=shot('page2'))
        if buf != lasttext:
            lasttext = buf
            pg = pages(buf)
            bad = [i for i, x in enumerate(pg) if x.strip(b'\n').count(b'\n') > 2]
            if buf.startswith(b'Bonus Messages') and time.time() - t0 > 60:
                w(ev='bonus', shot=shot('bonus'))   # the staff roll is over
                break
            if buf.startswith(b'Save data checked') and time.time() - t0 > 120:
                w(ev='title')           # back at the title: the game was finished
                break
            w(ev='text', kind=kind, text=buf.decode('cp932', 'replace'), bad=bad, date=var[0x40:0x50].hex())
        now = (kind, buf, pos, var, menu, p.read(0x0604E61C, 1))
        if now != last:
            if kind != 9 and time.time() - moved > 8:
                w(ev='pause', secs=round(time.time() - moved, 1), kind=kind, pos=pos - BUF, near=buf[max(0, pos - BUF - 60):pos - BUF + 20].decode('cp932', 'replace'))
            last, moved, stalls = now, time.time(), 0
        if kind not in kinds:
            kinds.add(kind)
            w(ev='kind', kind=kind, shot=shot('kind%d' % kind))
        if time.time() - t0 > nextshot:
            nextshot += 60
            w(ev='tick', shot=shot('tick'), kind=kind, date=var[0x40:0x50].hex())
        if time.time() - moved > (60 if kind == 9 else 25):     # 9 = waiting for a jingle to end
            stalls += 1
            moved = time.time()
            w(ev='stall', n=stalls, kind=kind, shot=shot('stall'))
            if stalls >= 8 or (mode == 'ending' and love < 14 and stage and kind == 0):   # these go back to the opening
                break
            emu.pad(p, ['START', 'B', 'DOWN', 'C'][stalls % 4], .05, .3)
        if (mode == 'ending' or mode[:1] == 'S') and stage == 0 and kind == 2 and time.time() - t0 > 5:
            ready(p, who, love)
            at = p.u32(PC)
            if 0x00240000 <= at < 0x00250000:
                to = b'\x40\x0c' if mode == 'ending' else bytes([int(mode[2:5]), 'ABCDEFGHIJKLM'.index(mode[1])])
                p.write(at, b'\x2a' + to)
                stage = 1
                w(ev='force', at=hex(at))
        if kind in (0, 1, 2, 9):
            emu.pad(p, 'C', .04, .06)
            continue
        if jump and kind == 4 and v16(0x48) == 15 and v16(0x52) >= 12 and time.time() - t0 > 40:
            p.write(STATE + 0x42, jump.to_bytes(2, 'big'))
            w(ev='jump', day=jump)
            jump = None
            continue
        if mode == 'finale' and kind == 4 and v16(0x52) == 12 and v16(0x54) not in (61, 62, 63, 64, 65, 66, 90, 91) \
                and time.time() - t0 > 20:
            c = who
            go = {0: v16(0x48) == 15, 1: who == 5 or (c, 89) in met, 2: (12, 65) in met}.get(stage)
            if go:
                ready(p, who, love)
                day = (15, 18, 25)[stage]
                p.write(STATE + 0x42, day.to_bytes(2, 'big') + (b'\0\x0a' if stage == 0 else b'\0\0') + b'\0\0')
                stage += 1
                w(ev='jump', day=day)
                emu.pad(p, 'C', .04, .25)
                continue
        # a choice: remember how often each cursor step was used in this exact menu
        key = (kind, menu[:2 + 12 * min(12, max(0, menu[1]))].hex(), var[0x44:0x48].hex() if kind != 4 else '')
        n = 5
        steps = min(range(n), key=lambda i: (used[key, i], rnd.random()))
        if who is not None and kind == 4 and v16(0x48) != goal and v16(0x52) >= 12 and rnd.random() < .6:
            steps = rnd.choice((1, 3, 4))   # free roam in the wrong place: 'Move' / 'Elsewhere' are last
        used[key, steps] += 1
        if kind == 4:                       # the cursor keeps its last place and does not wrap: start from the top
            for _ in range(12):
                if p.read(0x0604E61C, 1)[0] <= 1:
                    break
                emu.pad(p, 'UP', .03, .06)
        for _ in range(steps):
            emu.pad(p, 'DOWN', .03, .06)
        cur = p.read(0x0604E61C, 1)[0]
        if who is not None and kind == 4 and ((v16(0x52), v16(0x54)) == (12, 64) or v16(0x54) == 89):
            want = 1                        # Sx089 'It's open' / 'Accept' is the first entry; so is Reiko in SM064
            if v16(0x54) == 64 and mode in ('finale', 'ending'):
                want = 1 + sum(listed(p, x) for x in FINAL[:[f[0] for f in FINAL].index('ABCDEFGHIJKL'[who])])
            for _ in range(24):
                if cur == want:
                    break
                emu.pad(p, 'UP' if cur > want else 'DOWN', .03, .06)
                cur = p.read(0x0604E61C, 1)[0]
        elif kind == 4 and v16(0x48) == 15 and cur == 5:
            emu.pad(p, 'UP', .03, .06)      # Hayato's room: the 5th entry is System (save, load, quit game)
            cur = p.read(0x0604E61C, 1)[0]
            if cur == 5:
                continue
        emu.pad(p, 'C', .04, .25)
        w(ev='choice', kind=kind, steps=steps, cur=cur, count=menu[1])
    w(ev='end', shot=shot('end'))


if __name__ == '__main__':
    main()
