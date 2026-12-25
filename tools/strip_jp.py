"""Write Japanese-free copies of the translation files for git (see AGENTS.md).

    py -3.11 tools/strip_jp.py            work/translation/en/**/X.json -> X.en.json
    py -3.11 tools/strip_jp.py restore    merge X.en.json translations back into X.json
                                          (after a fresh tools/extract_text.py)

Dialogue rows are keyed by their id (file#string.line, no Japanese in it). Menu and kernel
rows have Japanese ids, so the copies key them by a hash of the Japanese text instead.
Kept fields: id/h, en, spk (English speaker override), note, status.
"""
import glob
import hashlib
import json
import os
import shutil
import sys

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
TR = os.path.join(ROOT, 'work', 'translation', 'en')
KEEP = ('en', 'spk', 'note', 'status')


def jhash(t):
    return hashlib.sha1(t.encode('utf-8')).hexdigest()[:12]


def has_jp(s):
    return any(ord(c) > 0x2E7F for c in s)


def key_of(r):
    if has_jp(r['id']):
        return {'h': jhash(r['jp'])}
    return {'id': r['id']}


def strip_file(path):
    d = json.load(open(path, encoding='utf-8'))
    rows = d['rows'] if isinstance(d, dict) else d
    out = []
    for r in rows:
        o = key_of(r)
        for k in KEEP:
            if r.get(k):
                o[k] = r[k]
        if len(o) > 1:
            out.append(o)
    meta = {k: v for k, v in d.items() if k != 'rows' and isinstance(v, str) and not has_jp(v)} \
        if isinstance(d, dict) else {}
    meta['rows'] = out
    dst = path[:-5] + '.en.json'
    json.dump(meta, open(dst, 'w', encoding='utf-8'), ensure_ascii=False, indent=1)
    return len(out)


def restore_file(path):
    src = path[:-5] + '.en.json'
    if not os.path.exists(src):
        return 0
    tr = json.load(open(src, encoding='utf-8'))['rows']
    by = {(t.get('id') or t.get('h')): t for t in tr}
    d = json.load(open(path, encoding='utf-8'))
    n = 0
    for r in d['rows']:
        k = key_of(r)
        t = by.get(k.get('id') or k.get('h'))
        if t:
            for f in KEEP:
                if t.get(f):
                    r[f] = t[f]
            n += 1
    json.dump(d, open(path, 'w', encoding='utf-8'), ensure_ascii=False, indent=1)
    return n


def files():
    return [p for p in glob.glob(os.path.join(TR, '**', '*.json'), recursive=True)
            if not p.endswith('.en.json')
            and os.sep + 'tm' + os.sep not in p    # tm/ holds batch text files and agent scratch
            and os.sep + 'gfx' + os.sep not in p]  # gfx/ is English-only image text


if __name__ == '__main__':
    if len(sys.argv) > 1 and sys.argv[1] == 'restore':     # not made by extract_text.py: English only
        shutil.copyfile(os.path.join(TR, 'disc_text.en.json'), os.path.join(TR, 'disc_text.json'))
    fn = restore_file if len(sys.argv) > 1 and sys.argv[1] == 'restore' else strip_file
    total = sum(fn(p) for p in files())
    print('%s: %d rows' % (fn.__name__, total))
