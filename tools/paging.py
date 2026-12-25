"""Word wrap and page breaks of the dialogue box (3 rows of LINEW px).

wrap_pages() simulates vwf_fmt in tools/patch/vwf.s. paginate() puts byte 0x04 (page break:
wait for a button, clear the box, keep the indent) into utterances that need more than
MAX_ROWS rows, so no row scrolls away unread. Breaks go to sentence ends when possible.
"""
import functools

LINEW = 288
NAMECOL = 56
MAX_ROWS = 3
PAGE = 4
ABBR = (b'Mr.', b'Ms.', b'Mrs.', b'Dr.', b'St.', b'No.', b'vs.')


def is_lead(c):
    return 0x81 <= c <= 0x9F or 0xE0 <= c <= 0xFC


def wrap_pages(b, wtab, name_mode=True, indent=0):
    """-> pages; a page is a list of rows; a row is a list of [x, bytearray] segments
    (a new segment starts at every pen jump)."""
    pages = [[[[indent, bytearray()]]]]
    x = indent
    i = 0

    def newrow():
        pages[-1].append([[indent, bytearray()]])

    while i < len(b):
        c = b[i]
        rows = pages[-1]
        if c == 0x40 and b[i + 1:i + 2] != b'@':  # @Command(...) is invisible
            i = b.index(b')', i) + 1
            continue
        if c == 0x40:
            i += 1  # '@@' -> one visible '@'
        if c == PAGE:
            i += 1
            pages.append([[[indent, bytearray()]]])
            x = indent
            continue
        if c == 1:
            i += 1
            if name_mode:
                indent = x = min(max(NAMECOL, (x + 11) & ~7), 120)
                rows[-1].append([x, bytearray()])
            else:
                rows[-1][-1][1] += b' '
                x += wtab[32]
            continue
        if c == 32:
            i += 1
            j, ww = i, 0
            while j < len(b) and b[j] not in (0, 32, 10, 1, PAGE, 0x40, 0x7E):
                ww += wtab[b[j]] if not is_lead(b[j]) else 8
                j += 1
            if x + wtab[32] + ww > LINEW:
                newrow()
                x = indent
            elif x != indent:
                rows[-1][-1][1] += b' '
                x += wtab[32]
            continue
        if is_lead(c):
            ch, w = b[i:i + 2], 16
            i += 2
        else:
            ch, w = bytes([c]), wtab[c]
            i += 1
        if x + w > LINEW:
            newrow()
            x = indent
        rows[-1][-1][1] += ch
        x += w
    return pages


def wrap_rows(b, wtab, name_mode=True):
    return [r for p in wrap_pages(b, wtab, name_mode) for r in p]


def break_cost(word):
    if word.endswith(ABBR):
        return 9
    w = word.rstrip(b'"\')')
    if w.endswith((b'.', b'!', b'?')) or w[-2:] in (b'\x81\x49', b'\x81\x48', b'\x81\xf4', b'\x81\x63'):
        return 0
    if w.endswith((b',', b';', b':', b'--')):
        return 4
    return 8


def paginate(b, wtab):
    pages = wrap_pages(b, wtab)
    if max(len(p) for p in pages) <= MAX_ROWS:
        return b
    k = b.find(b'\x01') + 1
    head, words = b[:k], b[k:].split(b' ')
    indent = wrap_pages(head, wtab)[-1][-1][-1][0] if k else 0
    n = len(words)

    @functools.lru_cache(None)
    def best(i):
        """cheapest split of words[i:] -> (cost, ends)"""
        if i == n:
            return 0, ()
        r = (10 ** 6, (n,))
        for j in range(i + 1, n + 1):
            t = b' '.join(words[i:j])
            rows = len(wrap_rows(head + t, wtab) if i == 0 else wrap_pages(t, wtab, True, indent)[0])
            if rows > MAX_ROWS:
                break
            c, ends = best(j)
            c += 3 + (break_cost(words[j - 1]) if j < n else 0) + (6 if j - i < 3 else 0) + (MAX_ROWS - rows) / 2
            if c < r[0]:
                r = (c, (j,) + ends)
        return r

    out, i = [], 0
    for j in best(0)[1]:
        out.append(b' '.join(words[i:j]))
        i = j
    return head + bytes([PAGE]).join(out)
