"""Structural check of every script on a built disc against the original disc.

    py -3.11 tools/integrity.py "work/output/<build> (Track 1).bin"

  SCR  same size; bytes differ only inside inline Japanese strings (bytecode untouched)
  SCH  identical
  MSG  same number of strings, same number of utterances and `~` stops in each, same voice cues in
       the same order, balanced @commands, every box page <= 3 rows, formatted text fits the
       8 KB buffer, decompressed file fits the load area
Exit code 1 if anything is wrong.
"""
import os
import re
import sys
import tempfile

sys.path.insert(0, os.path.dirname(__file__))
import build
import cdimage
import mrg
import paging
from extract_text import parse_msg, scr_menu_strings

ROOT = build.ROOT
CMD = re.compile(r'@(?!@)\w+\([^)]*\)')


def strings(d):
    n = int.from_bytes(d[4:6], 'little')
    off = [int.from_bytes(d[16 + 2 * i:18 + 2 * i], 'little') for i in range(n)]
    return [d[o:d.index(b'\0', o)] for o in off]


def main(path):
    t = cdimage.Track(path)
    recs = cdimage.find_file(t, 'SCR.MRG')
    lba, size = (recs['lba'], recs['size']) if isinstance(recs, dict) else recs[:2]
    with tempfile.TemporaryDirectory() as tmp:
        f = os.path.join(tmp, 'SCR.MRG')
        open(f, 'wb').write(t.read(lba, size))
        new = mrg.read_all(f)[1]
    old = mrg.read_all(os.path.join(ROOT, 'work', 'source', 'files', 'SCR.MRG'))[1]
    w = build.widths()
    bad, count, pages, longest, big = [], {}, 0, 0, 0
    assert [x['name'] for x in new] == [x['name'] for x in old]
    for n, o in zip(new, old):
        a, b, name = n['data'], o['data'], n['name']
        ext = name[-3:]
        count[ext] = count.get(ext, 0) + 1
        if ext != 'MSG':
            ok = set()
            if ext == 'SCR':
                for st, s in scr_menu_strings(b):
                    ok.update(range(st, st + len(s)))
            if len(a) != len(b):
                bad.append((name, 'size'))
            d = [i for i, (x, y) in enumerate(zip(a, b)) if x != y and i not in ok]
            if d:
                bad.append((name, 'bytes changed outside text at %04x' % d[0]))
            continue
        big = max(big, len(a))
        sa, sb = strings(a), strings(b)
        if len(sa) != len(sb):
            bad.append((name, 'string count'))
            continue
        for i, (x, y) in enumerate(zip(sa, sb)):
            where = '%s#%d' % (name, i)
            if x.count(b'\n') != y.count(b'\n') or x.endswith(b'\n') != y.endswith(b'\n'):
                bad.append((where, 'utterances %d / %d' % (x.count(b'\n'), y.count(b'\n'))))
            tx, ty = x.decode('cp932'), y.decode('cp932')      # '~' and '@' are also SJIS trail bytes
            if tx.count('~') != ty.count('~'):
                bad.append((where, 'stops'))
            if CMD.findall(tx) != CMD.findall(ty):
                bad.append((where, 'voice cues differ'))
            fmt = 0
            for u in x.split(b'\n'):
                pg = paging.wrap_pages(u, w)
                pages += len(pg)
                if max(len(p) for p in pg) > paging.MAX_ROWS:
                    bad.append((where, 'more than 3 rows'))
                fmt += len(u) + 2 * sum(len(p) for p in pg) + 17 * len(pg)
            longest = max(longest, fmt)
            if fmt > 8000:
                bad.append((where, 'formatted text too long: %d' % fmt))
        if len(a) > 0x20000:
            bad.append((name, 'file too large'))
    print('checked', count, '- box pages', pages, '- longest formatted text', longest, '- largest MSG', big)
    print('problems:', len(bad))
    for x in bad[:60]:
        print(' ', *x)
    return 1 if bad else 0


if __name__ == '__main__':
    sys.exit(main(sys.argv[1]))
