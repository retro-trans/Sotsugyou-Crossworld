"""Translation coverage, validation and in-game preview (no emulator needed).

    py -3.11 tools/textcheck.py                 coverage per group + problems summary
    py -3.11 tools/textcheck.py --list          also list every problem row
    py -3.11 tools/textcheck.py preview ID [ID...]   render rows as the dialogue box shows them
                                                -> work/ui/shots/preview_<id>.png

Checks: Japanese left in "en", forbidden characters (~ @ control bytes), menu strings wider
than MENU_W px, box pages with more than MAX_ROWS rows (tools/paging.py splits long rows into
pages, so there should be none), unbalanced quotes.
"""
import glob
import json
import os
import re
import sys

sys.path.insert(0, os.path.dirname(__file__))
import build
import font
from paging import MAX_ROWS, wrap_pages, wrap_rows

ROOT = build.ROOT
TR = build.TR
MENU_W = 80
MAP_W = 111
JP = re.compile(r'[　-ヿ一-鿿＀-￯]')


def all_rows():
    for p in sorted(glob.glob(os.path.join(TR, 'msg', '*', '*.json'))):
        if p.endswith('.en.json'):
            continue
        d = json.load(open(p, encoding='utf-8'))
        for r in d['rows']:
            yield d['group'], r


def check(listing=False):
    _, wtab = font.load()
    speakers = build.load_speakers()
    cov = {}
    problems = []
    for g, r in all_rows():
        c = cov.setdefault(g, [0, 0])
        c[1] += 1
        en = r.get('en') or ''
        if not en:
            continue
        c[0] += 1
        if JP.search(en):
            problems.append((r['id'], 'japanese in en'))
        if re.search(r'[~@\x00-\x1f]', re.sub(r'^[A-Za-z ]+\x01', '', en)):   # name + 01 = speaker column (SE092A)
            problems.append((r['id'], 'forbidden char'))
        if en.count('"') % 2:
            problems.append((r['id'], 'odd number of double quotes'))
        nrows = max(len(p) for p in wrap_pages(build.compose_row(r, speakers), wtab))
        if nrows > MAX_ROWS:
            problems.append((r['id'], '%d box rows (scrolls)' % nrows))
    menu = json.load(open(os.path.join(TR, 'menu.json'), encoding='utf-8'))['rows']
    for r in menu:
        if r.get('en') and not r['jp'].startswith('「') and font.text_width(r['en'], wtab) > MENU_W:
            problems.append((r['id'], 'menu wider than %d px' % MENU_W))
    tot = [0, 0]
    print('group        translated / rows')
    for g in sorted(cov):
        a, b = cov[g]
        tot[0] += a
        tot[1] += b
        print('%-12s %6d / %6d  %5.1f%%' % (g, a, b, 100.0 * a / b))
    print('%-12s %6d / %6d  %5.1f%%' % ('TOTAL', tot[0], tot[1], 100.0 * tot[0] / tot[1]))
    mt = sum(1 for r in menu if r.get('en'))
    kr = json.load(open(os.path.join(TR, 'kernel.json'), encoding='utf-8'))['rows']
    print('menu %d / %d, kernel %d / %d (referenced)' % (mt, len(menu), sum(1 for r in kr if r.get('en')),
                                                        sum(1 for r in kr if r['refs'])))
    # choice lists in the program: map menu 0x06038240-0x06038330, viewer / settings lists 80 px
    for r in kr:
        refs = [int(x, 16) for x in r['refs']]
        lim = (MENU_W if any(0x06038400 <= x <= 0x0603845C for x in refs)
               else MAP_W if any(0x06038240 <= x <= 0x06038330 for x in refs) else 0)
        if lim and r.get('en') and font.text_width(r['en'], wtab) > lim:
            problems.append((r['id'], 'program menu wider than %d px' % lim))
    for r in kr:
        if r.get('en') and int(r['addr'], 16) >= 0x06029A00:      # save / settings messages
            n = len(wrap_rows(build.enc_en(r['en']), wtab))
            if n > MAX_ROWS:
                problems.append((r['id'], 'program message: %d box rows' % n))
    kinds = {}
    for _, k in problems:
        kinds[re.sub(r'\d+', 'N', k)] = kinds.get(re.sub(r'\d+', 'N', k), 0) + 1
    print('problems:', kinds or 'none')
    if listing:
        for i, k in problems:
            print(' ', i.encode('ascii', 'replace').decode(), k)
    return problems


def preview(ids):
    from PIL import Image
    kana, wtab = font.load()
    speakers = build.load_speakers()
    want = set(ids)
    for g, r in all_rows():
        if r['id'] not in want:
            continue
        rows = wrap_rows(build.compose_row(r, speakers), wtab)
        im = Image.new('RGB', (build.LINEW + 8, 16 * max(3, len(rows)) + 8), (40, 64, 56))
        for ry, row in enumerate(rows):
            for x, seg in row:
                k = 0
                while k < len(seg):
                    c = seg[k]
                    if 0x81 <= c <= 0x9F or 0xE0 <= c <= 0xFC:
                        x += 16
                        k += 2
                        continue
                    for y, bits in enumerate(font.glyph_rows(kana, c)):
                        for xx in range(16):
                            if bits >> (15 - xx) & 1 and x + xx < build.LINEW:
                                im.putpixel((4 + x + xx, 4 + ry * 16 + y), (240, 240, 240))
                    x += wtab[c]
                    k += 1
        if len(rows) > 3:
            for xx in range(build.LINEW + 8):
                im.putpixel((xx, 4 + 48), (200, 60, 60))
        out = os.path.join(ROOT, 'work', 'ui', 'shots', 'preview_%s.png' % re.sub(r'[^\w.]', '_', r['id']))
        im.resize((im.width * 2, im.height * 2), Image.NEAREST).save(out)
        print(out)


if __name__ == '__main__':
    if len(sys.argv) > 1 and sys.argv[1] == 'preview':
        preview(sys.argv[2:])
    else:
        check('--list' in sys.argv)
