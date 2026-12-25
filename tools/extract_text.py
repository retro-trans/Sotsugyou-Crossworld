"""Extract every piece of Japanese text into translation JSON files.

Outputs (local only — they contain Japanese, see .gitignore):
  work/translation/en/msg/<GROUP>/<FILE>.json   dialogue rows from SCR.MRG *.MSG
  work/translation/en/menu.json                 inline menu strings in SCR.MRG *.SCR
  work/translation/en/kernel.json               strings in 0KERNEL.BIN

Existing "en"/"note" fields are preserved when re-running (matched by row id + jp text).

Row model for dialogue: one MSG string = several utterances separated by '\\n';
each utterance is one row:  [voice][speaker][open]text[close][tail]
  voice   '@P(X,nnn)' cue (kept by the build, never translated)
  speaker name before 「 『 （ (translated through glossary/speakers.json)
  open/close brackets: 「」 speech, （） Hayato's narration / thoughts, 『』 read-out text
"""
import json
import os
import re
import struct
import sys

sys.path.insert(0, os.path.dirname(__file__))
import mrg

ROOT = os.path.abspath(os.path.join(os.path.dirname(__file__), '..'))
SRC = os.path.join(ROOT, 'work', 'source', 'files')
OUT = os.path.join(ROOT, 'work', 'translation', 'en')
KBASE = 0x06010000

LINE_RX = re.compile(r'^(?P<voice>@P\([A-Z],\d+\))?(?P<spk>[^「『（(@]{1,12}?)(?P<open>[「『（])(?P<text>.*)'
                     r'(?P<close>[」』）])(?P<tail>[^」』）]*)$', re.S)
PAIR = {'「': '」', '『': '』', '（': '）'}


def parse_line(line):
    m = LINE_RX.match(line)
    if m and PAIR[m.group('open')] == m.group('close'):
        return {'voice': m.group('voice') or '', 'spk_jp': m.group('spk'), 'open': m.group('open'),
                'jp': m.group('text'), 'close': m.group('close'), 'tail': m.group('tail')}
    voice = ''
    mv = re.match(r'^(@P\([A-Z],\d+\))', line)
    if mv:
        voice = mv.group(1)
        line = line[len(voice):]
    return {'voice': voice, 'spk_jp': '', 'open': '', 'jp': line, 'close': '', 'tail': ''}


def load_old(path):
    if not os.path.exists(path):
        return {}
    old = json.load(open(path, encoding='utf-8'))
    rows = old['rows'] if isinstance(old, dict) else old
    return {(r['id'], r.get('jp')): r for r in rows}


def merge(row, old):
    o = old.get((row['id'], row.get('jp')))
    if o:
        for k in ('en', 'note', 'status', 'spk'):
            if o.get(k):
                row[k] = o[k]
    return row


def parse_msg(data):
    assert data[:4] == b'msg\0'
    n = struct.unpack('<H', data[4:6])[0]
    offs = struct.unpack('<%dH' % n, data[16:16 + 2 * n])
    out = []
    for o in offs:
        e = data.index(b'\0', o)
        out.append(data[o:e].decode('cp932'))
    return out


def extract_msg(files):
    total = 0
    for f in files:
        if not f['name'].endswith('.MSG'):
            continue
        group = GROUP_NAMES[f['group']]
        path = os.path.join(OUT, 'msg', group, f['name'].replace('.MSG', '.json'))
        old = load_old(path)
        rows = []
        for si, s in enumerate(parse_msg(f['data'])):
            parts = s.split('\n')
            trailing = parts[-1] == ''
            if trailing:
                parts = parts[:-1]
            for li, line in enumerate(parts):
                r = {'id': '%s#%d.%d' % (f['name'], si, li), 's': si, 'l': li}
                r.update(parse_line(line))
                r['spk'] = ''
                r['en'] = ''
                if li == len(parts) - 1:
                    r['last'] = True
                    r['nl'] = trailing
                rows.append(merge(r, old))
        os.makedirs(os.path.dirname(path), exist_ok=True)
        json.dump({'file': f['name'], 'group': group, 'rows': rows}, open(path, 'w', encoding='utf-8'),
                  ensure_ascii=False, indent=1)
        total += len(rows)
    return total


# Shift-JIS text: double-byte chars, ASCII and half-width katakana (A1-DF), at least one
# double-byte char, NUL-terminated
SJ_STR = re.compile(rb'(?:[\x81-\x9f\xe0-\xfc][\x40-\x7e\x80-\xfc]|[\x20-\x7e\xa1-\xdf])*'
                    rb'[\x81-\x9f\xe0-\xfc][\x40-\x7e\x80-\xfc]'
                    rb'(?:[\x81-\x9f\xe0-\xfc][\x40-\x7e\x80-\xfc]|[\x20-\x7e\xa1-\xdf])*\x00')


def scr_site_kind(data, st):
    """'hdr' = menu item (01|00 00 <s16> before the string), 'op09' = inline message
    (opcode 0x09 right before the string), else None."""
    if st >= 4 and data[st - 3] == 0 and data[st - 4] in (0, 1):
        return 'hdr'
    if st >= 1 and data[st - 1] == 9:
        return 'op09'
    return None


def scr_menu_strings(data):
    """Inline SCR strings: menu items ('01 00 <s16>' / '00 00 <s16>' header) and inline
    messages (opcode 0x09), SJIS + NUL. Returns [(offset, bytes)] (offset of first byte)."""
    res = []
    for m in SJ_STR.finditer(data):
        st = m.start()
        if scr_site_kind(data, st):
            res.append((st, m.group()[:-1]))
    return res


def extract_menu(files):
    path = os.path.join(OUT, 'menu.json')
    old = load_old(path)
    byjp = {}
    for f in files:
        if not f['name'].endswith('.SCR'):
            continue
        for off, b in scr_menu_strings(f['data']):
            try:
                t = b.decode('cp932')
            except UnicodeDecodeError:
                continue
            byjp.setdefault(t, []).append('%s:%04x' % (f['name'], off))
    rows = []
    for i, (t, locs) in enumerate(sorted(byjp.items(), key=lambda kv: -len(kv[1]))):
        r = {'id': 'menu:%s' % t, 'jp': t, 'en': '', 'uses': len(locs), 'locs': locs[:8]}
        rows.append(merge(r, old))
    json.dump({'rows': rows}, open(path, 'w', encoding='utf-8'), ensure_ascii=False, indent=1)
    return len(rows), sum(len(v) for v in byjp.values())


def extract_kernel():
    k = open(os.path.join(SRC, '0KERNEL.BIN'), 'rb').read()
    # aligned pointer words -> referencing locations
    refs = {}
    for o in range(0, len(k) - 3, 4):
        v = struct.unpack('>I', k[o:o + 4])[0]
        if KBASE <= v < KBASE + len(k):
            refs.setdefault(v, []).append(KBASE + o)
    path = os.path.join(OUT, 'kernel.json')
    old = load_old(path)
    rows = []
    lo, hi = 0x06020200 - KBASE, 0x06024200 - KBASE
    main_block = list(SJ_STR.finditer(k, lo, hi))
    # Outside the main string block, code and tables also look like Shift-JIS: take only strings
    # whose first byte is the target of an aligned pointer (save-data and settings messages).
    others = [m for a, b in ((0, lo), (hi, len(k))) for m in SJ_STR.finditer(k, a, b)]
    kana = re.compile('[\u3041-\u3096\u30a1-\u30fc]')
    # half-width-only katakana (place names, "Cartridge", save comment): SJ_STR needs a two-byte
    # character, so look these up through their pointers
    half = re.compile(rb'(?=[\x20-\x7e]*[\xa6-\xdf]{3})[\x20-\x7e\xa1-\xdf]+\x00')
    main_block += [m for m in (half.match(k, v - KBASE) for v in sorted(refs) if lo <= v - KBASE < hi) if m]
    for m in main_block + others:
        st = m.start()
        # the regex may start a few bytes before the real string (junk byte that happens to be
        # valid text): snap to a referenced start within the first 4 bytes
        if KBASE + st not in refs:
            for d in range(1, 5):
                if KBASE + st + d in refs:
                    st += d
                    break
        b = k[st:m.end() - 1]
        a = KBASE + st
        if not lo <= st < hi and (a not in refs or len(b) < 8
                                  or len(kana.findall(b.decode('cp932', 'ignore'))) < 3):
            continue
        # the regex may start inside a previous string's tail: trust strings that are referenced,
        # or that start right after a NUL / padding byte
        prev = k[st - 1] if st else 0
        try:
            t = b.decode('cp932')
        except UnicodeDecodeError:
            continue
        r = {'id': 'kernel:%08x' % a, 'addr': '%08x' % a, 'bytes': len(b), 'jp': t, 'en': '',
             'refs': ['%08x' % x for x in refs.get(a, [])], 'prev_byte': prev}
        rows.append(merge(r, old))
    rows.sort(key=lambda r: r['addr'])
    json.dump({'rows': rows}, open(path, 'w', encoding='utf-8'), ensure_ascii=False, indent=1)
    return len(rows)


GROUP_NAMES = []


def main():
    k = open(os.path.join(SRC, '0KERNEL.BIN'), 'rb').read()
    o = 0x06027624 - KBASE
    for _ in range(11):  # SCR.MRG group table has 11 entries
        GROUP_NAMES.append(k[o:o + 16].split(b'\0')[0].decode('ascii').replace('.DAT', ''))
        o += 24
    _, files = mrg.read_all(os.path.join(SRC, 'SCR.MRG'))
    print('dialogue rows', extract_msg(files))
    print('menu strings (distinct, uses)', extract_menu(files))
    print('kernel strings', extract_kernel())


if __name__ == '__main__':
    main()
