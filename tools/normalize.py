"""Apply glossary term fixes (work/glossary/normalize.json) to every translated dialogue row,
menu string and program string.

    py -3.11 tools/normalize.py [--dry]     report (and apply) regex replacements
"""
import glob
import json
import os
import re
import sys

sys.path.insert(0, os.path.dirname(__file__))
import build

RULES = os.path.join(build.ROOT, 'work', 'glossary', 'normalize.json')


def main(dry):
    rules = [(re.compile(a), b) for a, b in json.load(open(RULES, encoding='utf-8'))['rules']]
    hits = {a.pattern: 0 for a, _ in rules}
    files = [p for p in sorted(glob.glob(os.path.join(build.TR, 'msg', '*', '*.json')))
             if not p.endswith('.en.json')]
    files += [os.path.join(build.TR, n) for n in ('menu.json', 'kernel.json')]
    for p in files:
        d = json.load(open(p, encoding='utf-8'))
        ch = False
        for r in d['rows']:
            e = r.get('en')
            if not e:
                continue
            n = e
            for a, b in rules:
                n, k = a.subn(b, n)
                hits[a.pattern] += k
            if n != e:
                r['en'] = n
                ch = True
        if ch and not dry:
            json.dump(d, open(p, 'w', encoding='utf-8'), ensure_ascii=False, indent=1)
    for k, v in hits.items():
        print('%5d  %s' % (v, k))


if __name__ == '__main__':
    main('--dry' in sys.argv)
