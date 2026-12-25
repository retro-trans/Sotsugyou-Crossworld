"""Look for Japanese text that is still live on a built disc (independent of the extracted lists).

    py -3.11 tools/discaudit.py "work/output/<build> (Track 1).bin"

  kernel   every aligned pointer in 0KERNEL.BIN whose target is text with kana/kanji,
           full-width or half-width (untranslated originals nobody points to are ignored)
  scripts  every MSG string, and every SCR string whose start was not replaced by an English code
  files    small text files on the disc
Images and voice are not covered. Exit code 1 if anything is found.
"""
import os
import re
import struct
import sys
import tempfile

sys.path.insert(0, os.path.dirname(__file__))
import cdimage
import mrg

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
KBASE = 0x06010000
STR_LO, STR_HI = 0x06020200, 0x06024200      # main string block (half-width-only text lives here)
JP = re.compile('[\u3041-\u3096\u30a1-\u30fa\u4e00-\u9fff]')
KANA = re.compile('[\u3041-\u3096\u30a1-\u30fc]')
HALF = re.compile('[\uff66-\uff9f]{3}')
DBL = re.compile(rb'(?:[\x81-\x9f\xe0-\xea][\x40-\x7e\x80-\xfc]){2,}')


def kernel(k):
    out = {}
    for o in range(0, len(k) - 3, 4):
        v = struct.unpack_from('>I', k, o)[0]
        if not KBASE <= v < KBASE + len(k):
            continue
        s = k[v - KBASE:k.find(b'\0', v - KBASE)]
        try:
            t = s.decode('cp932')
        except UnicodeDecodeError:
            continue
        if len(s) < 2 or len(s) > 400 or re.search('[\x00-\x09\x0b-\x1f]', t):
            continue
        main = STR_LO <= v < STR_HI
        if (main and (JP.search(t) or HALF.search(t))) or (len(s) >= 8 and len(KANA.findall(t)) >= 3):
            out.setdefault(v, (t, []))[1].append(KBASE + o)
    return [('kernel %08x' % v, t) for v, (t, _) in sorted(out.items())]


def scripts(new, old):
    out = []
    for n, o in zip(new, old):
        assert n['name'] == o['name']
        a, b = n['data'], o['data']
        if n['name'].endswith('.MSG'):
            for m in DBL.finditer(a):
                t = m.group().decode('cp932', 'ignore')
                if JP.search(t):
                    out.append((n['name'], t))
            continue
        dead = set()
        i = 0
        while i < len(a):
            if a[i] != b[i] and i not in dead:
                st = i if a[i] in (2, 3) else i - 1
                dead.update(range(st, b.find(b'\0', st)))
            i += 1
        for m in DBL.finditer(b):
            t = m.group().decode('cp932', 'ignore')
            if m.start() not in dead and t and len(JP.findall(t)) == len(t):
                out.append(('%s:%04x' % (n['name'], m.start()), t))
    return out


def main(path):
    t = cdimage.Track(path)
    recs = {r['name'].split(';')[0]: r for r in cdimage.root_records(t)[2]}
    found = kernel(t.read(recs['0KERNEL.BIN']['lba'], recs['0KERNEL.BIN']['size']))
    tmp = os.path.join(tempfile.gettempdir(), 'discaudit_scr.mrg')
    open(tmp, 'wb').write(t.read(recs['SCR.MRG']['lba'], recs['SCR.MRG']['size']))
    new = mrg.read_all(tmp)[1]
    os.remove(tmp)
    found += scripts(new, mrg.read_all(os.path.join(ROOT, 'work', 'source', 'files', 'SCR.MRG'))[1])
    for n, r in recs.items():
        if n.endswith('.TXT'):
            s = t.read(r['lba'], r['size']).decode('cp932', 'replace')
            if JP.search(s):
                found.append((n, s))
    for where, s in found:
        print(where.encode('ascii', 'replace').decode(), s.encode('unicode_escape').decode()[:120])
    print('live Japanese strings: %d' % len(found))
    return found


if __name__ == '__main__':
    sys.exit(1 if main(sys.argv[1]) else 0)
