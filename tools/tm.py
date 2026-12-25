"""Translation memory: translate each distinct dialogue line once.

    py -3.11 tools/tm.py make [SIZE]     split untranslated distinct lines into batches
                                         work/translation/en/tm/batch_NNN.jp.txt (file order)
    py -3.11 tools/tm.py check NNN       validate batch_NNN.en.txt against its .jp.txt
    py -3.11 tools/tm.py apply [NNN...]  copy batch translations to every row with that line
    py -3.11 tools/tm.py status          batches made / translated / applied

A line's key is (speaker, bracket, text, tail). The batch file lists one line per key, keyed by
the id of its first occurrence, with up to 2 rows of preceding context.
jp.txt columns: id <TAB> speaker_jp <TAB> speaker_en <TAB> kind <TAB> text
kind: 「 speech, （ thoughts, 『 read-out, - narration (no brackets added),
      INLINE (whole visible line, no name or brackets added), CTX (context only, do not translate)
en.txt lines: id <TAB> english   (one per non-CTX line)
"""
import glob
import json
import os
import re
import sys

sys.path.insert(0, os.path.dirname(__file__))
import build

ROOT = build.ROOT
TMD = os.path.join(build.TR, 'tm')
JP = re.compile(r'[　-ヿ一-鿿＀-￯]')


def msg_files():
    return [p for p in sorted(glob.glob(os.path.join(build.TR, 'msg', '*', '*.json')))
            if not p.endswith('.en.json')]


def key(r):
    return (r['spk_jp'], r['open'], r['jp'], r['tail'])


def visible(r):
    if build.is_inline(r):
        return r['spk_jp'] + r['open'] + r['jp'] + r['close'] + r['tail']
    return r['jp']


def make(size=800):
    speakers = build.load_speakers()
    os.makedirs(TMD, exist_ok=True)
    seen = set()
    # keys already translated somewhere are reused, not re-sent
    done = {}
    allrows = []
    for p in msg_files():
        rows = json.load(open(p, encoding='utf-8'))['rows']
        allrows.append(rows)
        for r in rows:
            if r.get('en'):
                done.setdefault(key(r), r['en'])
    batches = [[]]
    for rows in allrows:
        for i, r in enumerate(rows):
            k = key(r)
            if r.get('en') or k in done or k in seen:
                continue
            seen.add(k)
            if len(batches[-1]) >= size and r['l'] == 0:
                batches.append([])
            b = batches[-1]
            ctx = [x for x in rows[max(0, i - 2):i]]
            for c in ctx:
                if not any(e[0] == c['id'] for e in b):
                    b.append((c['id'], c, 'CTX'))
            b.append((r['id'], r, None))
    n = 0
    for bi, b in enumerate(batches):
        if not b:
            continue
        path = os.path.join(TMD, 'batch_%03d.jp.txt' % bi)
        with open(path, 'w', encoding='utf-8') as f:
            for rid, r, tag in b:
                kind = tag or ('INLINE' if build.is_inline(r) else (r['open'] or '-'))
                spk = r['spk_jp'].strip()
                f.write('%s\t%s\t%s\t%s\t%s\n' % (rid, spk or '-', speakers.get(spk, '') or '-', kind,
                                                  visible(r).replace('\t', ' ')))
                if tag is None:
                    n += 1
    print('%d lines in %d batches -> %s' % (n, len(batches), TMD))


def read_jp(nnn):
    out = []
    for line in open(os.path.join(TMD, 'batch_%s.jp.txt' % nnn), encoding='utf-8'):
        f = line.rstrip('\n').split('\t')
        out.append(f)
    return out


def read_en(nnn):
    tr = {}
    p = os.path.join(TMD, 'batch_%s.en.txt' % nnn)
    for line in open(p, encoding='utf-8'):
        line = line.rstrip('\n')
        if '\t' in line:
            i, e = line.split('\t', 1)
            tr[i.strip()] = e.strip()
    return tr


def check(nnn):
    jp = [f for f in read_jp(nnn) if f[3] != 'CTX']
    tr = read_en(nnn)
    ids = {f[0] for f in jp}
    missing = [f[0] for f in jp if not tr.get(f[0])]
    extra = [i for i in tr if i not in ids]
    bad = []
    for i, e in tr.items():
        if JP.search(e):
            bad.append((i, 'japanese'))
        if re.search(r'[~@\x00-\x1f]', e):
            bad.append((i, 'forbidden char ~ @ or control'))
    kinds = {f[0]: f[3] for f in jp}
    for i, e in tr.items():
        k = kinds.get(i)
        if k == '「' and e.startswith('"') and e.endswith('"'):
            bad.append((i, 'speech row wrapped in quotes (build adds them)'))
        if k == '（' and e.startswith('(') and e.endswith(')'):
            bad.append((i, 'thought row wrapped in parentheses (build adds them)'))
    print('batch %s: %d lines, %d translated, %d missing, %d unknown ids, %d problems'
          % (nnn, len(jp), len(ids) - len(missing), len(missing), len(extra), len(bad)))
    for i in missing[:20]:
        print('  missing', i)
    for i in extra[:20]:
        print('  unknown id', i)
    for i, k in bad[:40]:
        print('  ', i, k)
    return not missing and not extra and not bad


def apply(nnns):
    tr = {}
    for nnn in nnns:
        jp = read_jp(nnn)
        en = read_en(nnn)
        for f in jp:
            if f[3] != 'CTX' and en.get(f[0]):
                tr[f[0]] = en[f[0]]
    # id -> key
    rows_by_id = {}
    files = msg_files()
    data = {}
    for p in files:
        d = json.load(open(p, encoding='utf-8'))
        data[p] = d
        for r in d['rows']:
            rows_by_id[r['id']] = r
    kt = {}
    for i, e in tr.items():
        kt[key(rows_by_id[i])] = e
    n = 0
    for p, d in data.items():
        ch = False
        for r in d['rows']:
            e = kt.get(key(r))
            if e and not r.get('en'):
                r['en'] = e
                r['status'] = 'edited'
                n += 1
                ch = True
        if ch:
            json.dump(d, open(p, 'w', encoding='utf-8'), ensure_ascii=False, indent=1)
    print('applied %d keys to %d rows' % (len(kt), n))
    with open(os.path.join(TMD, 'applied.txt'), 'a', encoding='utf-8') as f:
        for nnn in nnns:
            f.write(nnn + '\n')


def status():
    jps = sorted(glob.glob(os.path.join(TMD, 'batch_*.jp.txt')))
    ap = set()
    if os.path.exists(os.path.join(TMD, 'applied.txt')):
        ap = set(open(os.path.join(TMD, 'applied.txt')).read().split())
    for p in jps:
        nnn = os.path.basename(p)[6:9]
        en = os.path.exists(p.replace('.jp.txt', '.en.txt'))
        print(nnn, 'translated' if en else '-', 'applied' if nnn in ap else '')


if __name__ == '__main__':
    cmd = sys.argv[1]
    if cmd == 'make':
        make(int(sys.argv[2]) if len(sys.argv) > 2 else 800)
    elif cmd == 'check':
        sys.exit(0 if check(sys.argv[2]) else 1)
    elif cmd == 'apply':
        nn = sys.argv[2:] or [os.path.basename(p)[6:9] for p in
                              sorted(glob.glob(os.path.join(TMD, 'batch_*.en.txt')))]
        apply(nn)
    elif cmd == 'status':
        status()
