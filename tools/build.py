"""Build the English patched disc image.

    py -3.11 tools/build.py 0.1.0 [--fill-test]

--fill-test: every untranslated dialogue row shows its row id plus filler English
(debug build: tests wrapping and tells which MSG row is on screen).

Steps
 1. font      tools/patch/font_en.png/json -> KANA.FON (same size, in place)
 2. text      work/translation/en/msg/**/*.json rows with "en" -> MSG files
              work/translation/en/menu.json   rows with "en" -> SCR inline strings
              (replaced in place by a 2-byte table code, see vwf.s / vwf_str)
              work/translation/en/kernel.json rows with "en" -> relocated into the blob
 3. blob      tools/patch/vwf.s + width table + menu table + kernel strings,
              written into KANJI.FON at VWF_BASE (level-2 kanji area, same file size)
 4. kernel    hooks + string pointers + SCR.MRG group table (same size, in place)
 5. SCR.MRG   rebuilt groups (recompressed); grows -> appended at the end of track 1
 6. disc      work/output/Sotsugyou Crossworld (English v<ver>) (Track 1).bin + Track 2 + .cue
"""
import glob
import functools
import json
import unicodedata
import os
import re
import shutil
import struct
import sys

sys.path.insert(0, os.path.dirname(__file__))
import cdimage
import gfxpatch
import font as fontmod
import mrg
import prs
import sh2asm
from extract_text import parse_msg, scr_menu_strings

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
SRC = os.path.join(ROOT, 'work', 'source')
FILES = os.path.join(SRC, 'files')
TR = os.path.join(ROOT, 'work', 'translation', 'en')
OUT = os.path.join(ROOT, 'work', 'output')
GLOSS = os.path.join(ROOT, 'work', 'glossary')
ORIG_BIN = os.path.join(ROOT, 'Sotsugyou Crossworld (Japan) (Track 1).bin')
ORIG_T2 = os.path.join(ROOT, 'Sotsugyou Crossworld (Japan) (Track 2).bin')

KBASE = 0x06010000
KANJI_LOAD = 0x00201000
VWF_BASE = 0x00230000
KANJI_END = KANJI_LOAD + 249792
from paging import LINEW, NAMECOL, paginate  # noqa: E402  (dialogue box geometry)
GROUP_TABLE = 0x06027624
NGROUPS = 11

# kernel hook sites (see docs/vwf.md)
SAVE_BUG = 0x06010188       # startup write to backup RAM -> nop
HOOK_FMT = 0x0601675A       # formatter entry -> jump
HOOK_STR = 0x06013DA0       # mixed string drawer entry -> jump
LIT_TW_HW = 0x06016CA8      # typewriter: literal 0x06013BA4
LIT_TW_FW = 0x06016CA4      # typewriter: literal 0x06013CDC

BRACKETS = {'「': ('"', '"'), '（': ('(', ')'), '『': ("'", "'"), '': ('', '')}
NORMALIZE = {'‘': "'", '’': "'", '“': '"', '”': '"', '…': '...',
             '—': '--', '–': '-', 'é': 'e', ' ': ' '}


def log(*a):
    print(*a)


def enc_en(s):
    """English text -> game bytes. ASCII as is, '@' doubled, '~' (stop) and control bytes removed,
    other characters (e.g. ♪ ♥) as Shift-JIS full-width."""
    out = bytearray()
    for ch in s:
        ch = NORMALIZE.get(ch, ch)
        for c in ch:
            o = ord(c)
            if c == '@':
                out += b'@@'
            elif c == '~' or (o < 0x20 and c not in '\x01\n'):
                continue
            elif o < 0x7F:
                out.append(o)
            else:
                try:
                    out += c.encode('cp932')
                except UnicodeEncodeError:
                    # accented Latin letters etc.: fall back to the base ASCII letter
                    base = unicodedata.normalize('NFKD', c).encode('ascii', 'ignore')
                    out += base or b'?'
    return bytes(out)


INLINE_SPK = set()


def load_speakers():
    p = os.path.join(GLOSS, 'speakers.json')
    if not os.path.exists(p):
        return {}
    d = json.load(open(p, encoding='utf-8'))
    for k, v in d.items():
        if isinstance(v, dict) and v.get('inline'):
            INLINE_SPK.add(k)
    return {k: v['en'] if isinstance(v, dict) else v for k, v in d.items()}


def is_inline(r):
    """Rows whose 'speaker'/'tail' split is not a real speaker line: the translation in
    'en' is the whole visible row (the build adds no name or brackets)."""
    return r['spk_jp'].strip() in INLINE_SPK or r['tail'] not in ('', '~')


FILL = ('The quick brown fox jumps over the lazy dog, and then it keeps running '
        'until the line has to wrap at least once.')


@functools.lru_cache(None)
def widths():
    return fontmod.load()[1]


def compose_row(r, speakers):
    """-> bytes of one utterance; long ones get page breaks (0x04) so that no row scrolls away."""
    b = compose_text(r, speakers)
    return paginate(b, widths()) if r.get('en') or FILL_TEST else b


def compose_text(r, speakers):
    voice = r['voice'].encode('ascii')
    if FILL_TEST and not r.get('en'):
        r = dict(r, en='[%s] %s' % (r['id'].replace('.MSG', ''), FILL[:20 + (r['l'] * 37) % 80]))
    if not r.get('en'):
        return voice + (r['spk_jp'] + r['open'] + r['jp'] + r['close'] + r['tail']).encode('cp932')
    if is_inline(r):
        return voice + enc_en(r['en'].strip())
    o, c = BRACKETS[r['open']]
    spk = r.get('spk') or (speakers.get(r['spk_jp'].strip(), '') if r['spk_jp'] else '')
    if r['spk_jp'] and not spk:
        spk = r['spk_jp']  # untranslated name stays Japanese
    b = voice
    if spk:
        b += enc_en(spk) + b'\x01'
    b += enc_en(o) + enc_en(r['en'].strip()) + enc_en(c)
    if r['tail'] == '~' or r['jp'].endswith('~'):       # @Stop(): the scene goes on without a button
        b += b'~'
    return b


def build_msg(orig, rows, speakers):
    strings = [s.encode('cp932') for s in parse_msg(orig)]
    by_s = {}
    for r in rows:
        by_s.setdefault(r['s'], []).append(r)
    for si, rs in by_s.items():
        rs.sort(key=lambda r: r['l'])
        if not FILL_TEST and not any(r.get('en') for r in rs):
            continue
        parts = [compose_row(r, speakers) for r in rs]
        s = b'\n'.join(parts)
        if rs[-1].get('nl'):
            s += b'\n'
        strings[si] = s
    n = len(strings)
    body = bytearray()
    offs = []
    base = 16 + 2 * n
    for s in strings:
        offs.append(base + len(body))
        body += s + b'\0'
    if base + len(body) > 0xFFFF:
        raise ValueError('MSG too large')
    hdr = b'msg\0' + struct.pack('<HH', n, len(body)) + b'\0' * 8
    out = hdr + struct.pack('<%dH' % n, *offs) + body
    return bytes(out)


def menu_code(idx):
    """1..510 -> 2 bytes without zero: 0x02 nn (nn=idx) / 0x03 nn (idx=255+nn)."""
    if idx <= 255:
        return bytes([2, idx])
    return bytes([3, idx - 255])


FILL_TEST = False


def main():
    global FILL_TEST
    FILL_TEST = '--fill-test' in sys.argv
    ver = sys.argv[1] if len(sys.argv) > 1 and not sys.argv[1].startswith('-') else '0.1.0'
    if FILL_TEST:
        ver += '-filltest'
    speakers = load_speakers()
    report = {'version': ver}

    # ---------------- font
    kana, wtab = fontmod.load()
    assert len(kana) == 4096

    # ---------------- SCR.MRG contents
    mrg_raw, files = mrg.read_all(os.path.join(FILES, 'SCR.MRG'))
    kern = bytearray(open(os.path.join(FILES, '0KERNEL.BIN'), 'rb').read())
    gnames = []
    for g in range(NGROUPS):
        o = GROUP_TABLE - KBASE + g * 24
        gnames.append(kern[o:o + 16].split(b'\0')[0].decode('ascii').replace('.DAT', ''))

    # menu strings
    menu = json.load(open(os.path.join(TR, 'menu.json'), encoding='utf-8'))['rows']
    menu_en = {r['jp']: r['en'] for r in menu if r.get('en')}
    menu_list = [None]  # index 0 unused (code bytes must not be 0)
    menu_idx = {}
    for jp in menu_en:
        menu_idx[jp] = len(menu_list)
        menu_list.append(menu_en[jp])
    if len(menu_list) > 511:
        raise ValueError('too many menu strings')

    changed = {}
    n_msg_rows = n_menu = n_menu_skip = 0
    for f in files:
        name = f['name']
        if name.endswith('.MSG'):
            p = os.path.join(TR, 'msg', gnames[f['group']], name.replace('.MSG', '.json'))
            if not os.path.exists(p):
                continue
            rows = json.load(open(p, encoding='utf-8'))['rows']
            k = sum(1 for r in rows if r.get('en')) or (len(rows) if FILL_TEST else 0)
            if k:
                changed[name] = build_msg(f['data'], rows, speakers)
                n_msg_rows += k
        elif name.endswith('.SCR') and menu_en:
            d = bytearray(f['data'])
            hit = False
            for off, b in scr_menu_strings(f['data']):
                try:
                    t = b.decode('cp932')
                except UnicodeDecodeError:
                    continue
                if t not in menu_idx:
                    continue
                d[off:off + 2] = menu_code(menu_idx[t])
                hit = True
                n_menu += 1
            if hit:
                changed[name] = bytes(d)
    report.update(msg_rows=n_msg_rows, menu_strings=len(menu_list) - 1, menu_sites=n_menu,
                  menu_sites_skipped=n_menu_skip, files_changed=len(changed))
    log('text:', report)

    # ---------------- kernel strings (relocated into the blob)
    kstr = []
    kj = os.path.join(TR, 'kernel.json')
    if os.path.exists(kj):
        for r in json.load(open(kj, encoding='utf-8'))['rows']:
            if r.get('en') and r.get('refs'):
                kstr.append(r)

    # ---------------- blob
    src = open(os.path.join(ROOT, 'tools', 'patch', 'vwf.s'), encoding='utf-8').read()
    gen = ['wtab:']
    for i in range(0, 256, 16):
        gen.append('    .byte ' + ', '.join(str(x) for x in wtab[i:i + 16]))
    gen.append('.align 4')
    gen.append('menutab:')
    gen.append('    .long 0')
    for i in range(1, len(menu_list)):
        gen.append('    .long ms_%d' % i)
    for i in range(1, len(menu_list)):
        gen.append('ms_%d: .ascii %r' % (i, enc_en(menu_list[i]) + b'\0'))
    for r in kstr:
        gen.append('ks_%s: .ascii %r' % (r['addr'], enc_en(r['en']) + b'\0'))
    gen.append('.align 4')
    gen.append('vwf_end:')
    asm_text = src + '\n' + '\n'.join(gen) + '\n'
    blob, syms = sh2asm.assemble(asm_text, {'VWF_BASE': VWF_BASE, 'LINEW': LINEW, 'NAMECOL': NAMECOL})
    chunks = sh2asm.flatten(blob)
    assert len(chunks) == 1 and chunks[0][0] == VWF_BASE
    code = chunks[0][1]
    if VWF_BASE + len(code) > KANJI_END:
        raise ValueError('blob too large: %d bytes' % len(code))
    report['blob_bytes'] = len(code)
    kanji = bytearray(open(os.path.join(FILES, 'KANJI.FON'), 'rb').read())
    o = VWF_BASE - KANJI_LOAD
    kanji[o:o + len(code)] = code
    log('blob: %d bytes at %08x (free %d)' % (len(code), VWF_BASE, KANJI_END - VWF_BASE - len(code)))

    # ---------------- kernel patch
    def kput(addr, b):
        kern[addr - KBASE:addr - KBASE + len(b)] = b

    def jump(addr, target):
        # mov.l @(lit,pc),r0 ; jmp @r0 ; nop ; [pad] ; .long target
        lit = ((addr + 4) & ~3) + 4
        disp = (lit - ((addr + 4) & ~3)) // 4
        b = struct.pack('>HHH', 0xD000 | disp, 0x402B, 0x0009)
        kput(addr, b)
        if addr + 6 < lit:
            kput(addr + 6, b'\x00\x09')
        kput(lit, struct.pack('>I', target))

    # original bug: startup does `*(u16 *)0x00180000 &= 0x7E00`, which breaks the format mark of the
    # internal backup RAM; the BIOS then reformats it (all saves lost) at the next boot. Drop the write.
    assert kern[SAVE_BUG - KBASE:SAVE_BUG - KBASE + 2] == b'\x23\x01'      # mov.w r0,@r3
    kput(SAVE_BUG, b'\x00\x09')
    jump(HOOK_FMT, syms['vwf_fmt'])
    jump(HOOK_STR, syms['vwf_str'])
    assert struct.unpack('>I', kern[LIT_TW_HW - KBASE:LIT_TW_HW - KBASE + 4])[0] == 0x06013BA4
    assert struct.unpack('>I', kern[LIT_TW_FW - KBASE:LIT_TW_FW - KBASE + 4])[0] == 0x06013CDC
    kput(LIT_TW_HW, struct.pack('>I', syms['vwf_tw_draw']))
    kput(LIT_TW_FW, struct.pack('>I', syms['vwf_tw_fw']))
    for r in kstr:
        a = syms['ks_' + r['addr']]
        for ref in r['refs']:
            ra = int(ref, 16)
            assert struct.unpack('>I', kern[ra - KBASE:ra - KBASE + 4])[0] == int(r['addr'], 16)
            kput(ra, struct.pack('>I', a))
    report['kernel_strings'] = len(kstr)

    # ---------------- SCR.MRG rebuild
    groups = {}
    for f in files:
        groups.setdefault(f['group'], []).append(f)
    gstarts = mrg.find_groups(mrg_raw)
    new_mrg = bytearray()
    for g in range(len(gstarts)):
        ents = groups[g]
        if any(e['name'] in changed for e in ents):
            packed = []
            for e in ents:
                if e['name'] in changed:
                    packed.append((e['name'], prs.pack_chunk(changed[e['name']])))
                else:
                    packed.append((e['name'], mrg_raw[e['off']:e['off'] + e['size']]))
            gb = mrg.build_group(packed)
            # size field = end of the last entry, 16-aligned (matches all original groups)
            pos = (16 + len(packed) * 16 + 15) & ~15
            for _, b in packed:
                pos = (pos + len(b) + 15) & ~15
            gsize = pos
        else:
            st = gstarts[g]
            en = gstarts[g + 1] if g + 1 < len(gstarts) else len(mrg_raw)
            gb = mrg_raw[st:en]
            to = GROUP_TABLE - KBASE + g * 24
            gsize = struct.unpack('>I', kern[to + 20:to + 24])[0]
        to = GROUP_TABLE - KBASE + g * 24
        kern[to + 16:to + 24] = struct.pack('>II', len(new_mrg) // 2048, gsize)
        new_mrg += gb
    report['scr_mrg_bytes'] = len(new_mrg)

    # ---------------- disc
    os.makedirs(OUT, exist_ok=True)
    stem = 'Sotsugyou Crossworld (English v%s)' % ver
    t1 = os.path.join(OUT, stem + ' (Track 1).bin')
    t2 = os.path.join(OUT, stem + ' (Track 2).bin')
    track = cdimage.Track(ORIG_BIN)
    disc_files = [('KANA.FON', kana), ('KANJI.FON', bytes(kanji)), ('0KERNEL.BIN', bytes(kern)),
                  ('SCR.MRG', bytes(new_mrg))]
    # images with Japanese text (same sizes, patched in place)
    for name, data in sorted(gfxpatch.patched_files().items()):
        assert len(data) == os.path.getsize(os.path.join(FILES, name)), name
        disc_files.append((name, data))
    # disc information files
    for r in json.load(open(os.path.join(TR, 'disc_text.json'), encoding='utf-8'))['rows']:
        b = r['en'].encode('ascii')
        assert len(b) <= 2048, r['id']
        disc_files.append((r['id'], b))
    report['images'] = sorted(gfxpatch.patched_files().keys())
    for name, data in disc_files:
        lba = cdimage.replace_file(track, name, data, log)
        log('  %-12s lba %d size %d' % (name, lba, len(data)))
    track.save(t1)
    if not os.path.exists(t2):
        shutil.copyfile(ORIG_T2, t2)
    cue = open(os.path.join(ROOT, 'Sotsugyou Crossworld (Japan).cue')).read()
    cue = cue.replace('Sotsugyou Crossworld (Japan)', stem)
    open(os.path.join(OUT, stem + '.cue'), 'w').write(cue)
    json.dump(report, open(os.path.join(OUT, stem + '.build.json'), 'w'), indent=1)
    log('wrote', os.path.join(OUT, stem + '.cue'))
    return report


if __name__ == '__main__':
    main()
