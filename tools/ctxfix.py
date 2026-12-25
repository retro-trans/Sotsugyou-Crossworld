"""Context fixes for short replies.

    py -3.11 tools/ctxfix.py

Identical (speaker, Japanese) lines share one translation; that fails for short replies whose English
depends on the line before. work/translation/en/context_fixes.en.json maps row id -> English for those.
Run it after tm.py / review.py apply, before build.py.
"""
import glob
import json
import os

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
EN = os.path.join(ROOT, 'work', 'translation', 'en')


def files():
    for f in sorted(glob.glob(os.path.join(EN, 'msg', '*', '*.json'))):
        if not f.endswith('.en.json'):
            yield f


def main():
    fix = json.load(open(os.path.join(EN, 'context_fixes.en.json'), encoding='utf-8'))
    left, n = set(fix), 0
    for f in files():
        raw = open(f, encoding='utf-8').read()
        d = json.loads(raw)
        ch = 0
        for r in d['rows']:
            if r['id'] in fix:
                left.discard(r['id'])
                if r['en'] != fix[r['id']]:
                    r['en'] = fix[r['id']]
                    ch += 1
        if ch:
            n += ch
            ind = 1 if raw.startswith('{\n "') else 2 if raw.startswith('{\n  "') else None
            with open(f, 'w', encoding='utf-8', newline='\n') as o:
                json.dump(d, o, ensure_ascii=False, indent=ind)
    print('changed', n, '- unknown ids', sorted(left))


if __name__ == '__main__':
    main()
