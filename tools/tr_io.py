"""Translation slice I/O for agents and humans.

    py -3.11 tools/tr_io.py dump FILE[,FILE...] OUT.txt      rows -> tab text (id, speaker, bracket, jp)
    py -3.11 tools/tr_io.py apply IN.txt [status]            'id<TAB>en' lines -> rows (status default draft)

FILE is an MSG json stem such as SM060 (found under work/translation/en/msg/*/).
In the dump, inline rows (whole visible line is translated, no name/brackets added
by the build) are marked INLINE.
"""
import glob
import json
import os
import sys

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
MSG = os.path.join(ROOT, 'work', 'translation', 'en', 'msg')
sys.path.insert(0, os.path.dirname(__file__))


def path_of(stem):
    ps = glob.glob(os.path.join(MSG, '*', stem + '.json'))
    if len(ps) != 1:
        raise KeyError(stem)
    return ps[0]


def dump(stems, out):
    import build
    build.load_speakers()
    with open(out, 'w', encoding='utf-8') as f:
        for st in stems:
            for r in json.load(open(path_of(st), encoding='utf-8'))['rows']:
                kind = 'INLINE' if build.is_inline(r) else (r['open'] or '-')
                jp = r['jp'] if kind != 'INLINE' else r['spk_jp'] + r['open'] + r['jp'] + r['close'] + r['tail']
                f.write('%s\t%s\t%s\t%s\t%s\n' % (r['id'], r['spk_jp'] or '-', kind, jp, r.get('en', '')))


def apply(src, status='draft'):
    tr = {}
    for line in open(src, encoding='utf-8'):
        line = line.rstrip('\n')
        if '\t' in line:
            i, e = line.split('\t', 1)
            tr[i.strip()] = e.strip()
    by_file = {}
    for i in tr:
        by_file.setdefault(i.split('.MSG#')[0], []).append(i)
    n = 0
    for st in by_file:
        p = path_of(st)
        d = json.load(open(p, encoding='utf-8'))
        for r in d['rows']:
            if r['id'] in tr:
                r['en'] = tr[r['id']]
                r['status'] = status
                n += 1
        json.dump(d, open(p, 'w', encoding='utf-8'), ensure_ascii=False, indent=1)
    missing = len(tr) - n
    print('applied %d rows%s' % (n, ', %d ids not found' % missing if missing else ''))


if __name__ == '__main__':
    if sys.argv[1] == 'dump':
        dump(sys.argv[2].split(','), sys.argv[3])
    else:
        apply(sys.argv[2], *(sys.argv[3:4]))
