"""Second-review packets for flagged dialogue lines.

    py -3.11 tools/review.py make [N]        flagged.txt -> tm/review_K.jp.txt (N packets, default 3)
    py -3.11 tools/review.py check K         validate tm/review_K.en.txt
    py -3.11 tools/review.py apply K...      write changes (to every row with the same line)

Packet lines (tab separated):  mark  id  speaker_en  kind  japanese  current_english
mark '*' = flagged line to review, '.' = context (do not change).
Reviewer output tm/review_K.en.txt:  id <TAB> new english <TAB> short reason
(only lines that change; flagged ids only).
"""
import glob
import json
import os
import re
import sys

sys.path.insert(0, os.path.dirname(__file__))
import build
import tm

TMD = tm.TMD
FLAG = os.path.join(TMD, 'flagged.txt')
CTX = 3


def flagged_ids():
    ids = []
    for line in open(FLAG, encoding='utf-8'):
        if line.startswith('#'):
            continue
        for tok in line.split():
            f, sl = tok.split('#')
            s, l = sl.split('.')
            if '-' in l:
                a, b = l.split('-')
                ls = range(int(a), int(b) + 1)
            else:
                ls = [int(l)]
            for x in ls:
                ids.append('%s.MSG#%s.%d' % (f, s, x))
    return ids


def load():
    data = {}
    for p in tm.msg_files():
        data[p] = json.load(open(p, encoding='utf-8'))
    return data


def make(n=3):
    want = set(flagged_ids())
    speakers = build.load_speakers()
    blocks = []
    found = set()
    for p, d in load().items():
        rows = d['rows']
        idx = [i for i, r in enumerate(rows) if r['id'] in want]
        if not idx:
            continue
        keep = set()
        for i in idx:
            keep.update(range(max(0, i - CTX), min(len(rows), i + CTX + 1)))
        blk = []
        for i in sorted(keep):
            r = rows[i]
            kind = 'INLINE' if build.is_inline(r) else (r['open'] or '-')
            spk = r.get('spk') or speakers.get(r['spk_jp'].strip(), '') or '-'
            mark = '*' if r['id'] in want else '.'
            found.add(r['id']) if mark == '*' else None
            blk.append('%s\t%s\t%s\t%s\t%s\t%s' % (mark, r['id'], spk, kind,
                                                 r['jp'].replace('\t', ' '), r.get('en', '')))
        blocks.append(blk)
    missing = sorted(want - found)
    total = sum(sum(1 for x in b if x[0] == '*') for b in blocks)
    per = total / n
    k, cnt, out = 0, 0, [[] for _ in range(n)]
    for b in blocks:
        out[k] += b + ['']
        cnt += sum(1 for x in b if x[0] == '*')
        if cnt >= per * (k + 1) and k < n - 1:
            k += 1
    for i, o in enumerate(out):
        open(os.path.join(TMD, 'review_%d.jp.txt' % i), 'w', encoding='utf-8').write('\n'.join(o))
    print('%d flagged rows in %d packets; ids not found: %d %s' % (total, n, len(missing), missing[:10]))


def read_out(k):
    res = {}
    for line in open(os.path.join(TMD, 'review_%s.en.txt' % k), encoding='utf-8'):
        f = line.rstrip('\n').split('\t')
        if len(f) >= 2 and f[0].strip():
            res[f[0].strip()] = (f[1].strip(), f[2].strip() if len(f) > 2 else '')
    return res


def check(k):
    pk = [l.split('\t') for l in open(os.path.join(TMD, 'review_%s.jp.txt' % k), encoding='utf-8')
          if l.strip()]
    flagged = {f[1]: f for f in pk if f[0] == '*'}
    out = read_out(k)
    bad = []
    for i, (e, _) in out.items():
        if i not in flagged:
            bad.append((i, 'not a flagged id in this packet'))
        if tm.JP.search(e):
            bad.append((i, 'japanese'))
        if re.search(r'[~@\x00-\x1f]', e):
            bad.append((i, 'forbidden char'))
        k2 = flagged.get(i, [''] * 4)[3]
        if k2 == '「' and e.startswith('"') and e.endswith('"'):
            bad.append((i, 'speech wrapped in quotes'))
        if k2 == '（' and e.startswith('(') and e.endswith(')'):
            bad.append((i, 'thought wrapped in parentheses'))
    print('review %s: %d flagged, %d changed, %d problems' % (k, len(flagged), len(out), len(bad)))
    for b in bad:
        print('  ', *b)
    return not bad


def apply(ks):
    ch = {}
    for k in ks:
        for i, (e, why) in read_out(k).items():
            ch[i] = (e, why)
    data = load()
    by_id = {r['id']: r for d in data.values() for r in d['rows']}
    # explicit ids win; a change also propagates to unlisted rows with the same line,
    # unless reviewers gave that line different versions in different places (branch puns)
    vals = {}
    for i, v in ch.items():
        vals.setdefault(tm.key(by_id[i]), set()).add(v[0])
    keymap = {tm.key(by_id[i]): v for i, v in ch.items() if len(vals[tm.key(by_id[i])]) == 1}
    log = open(os.path.join(TMD, 'review_applied.txt'), 'a', encoding='utf-8')
    n = 0
    for p, d in data.items():
        dirty = False
        for r in d['rows']:
            v = ch.get(r['id']) or keymap.get(tm.key(r))
            if v and r.get('en') != v[0]:
                log.write('%s\t%s\t->\t%s\t(%s)\n' % (r['id'], r.get('en'), v[0], v[1]))
                r['en'] = v[0]
                r['status'] = 'reviewed'
                n += 1
                dirty = True
        if dirty:
            json.dump(d, open(p, 'w', encoding='utf-8'), ensure_ascii=False, indent=1)
    print('changed %d lines -> %d rows' % (len(ch), n))


if __name__ == '__main__':
    c = sys.argv[1]
    if c == 'make':
        make(int(sys.argv[2]) if len(sys.argv) > 2 else 3)
    elif c == 'check':
        sys.exit(0 if check(sys.argv[2]) else 1)
    elif c == 'apply':
        apply(sys.argv[2:])
