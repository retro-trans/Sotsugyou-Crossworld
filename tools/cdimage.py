"""Raw MODE1/2352 track handling: sector encode (sync/header/EDC/ECC) and ISO9660 file replacement.

Only the sectors that change are re-encoded; everything else is copied byte for byte.
"""
import struct

SYNC = b'\x00' + b'\xff' * 10 + b'\x00'

# --- EDC (CRC32 poly 0xD8018001, reflected) ---
_EDC = []
for i in range(256):
    e = i
    for _ in range(8):
        e = (e >> 1) ^ (0xD8018001 if e & 1 else 0)
    _EDC.append(e)


def edc(data):
    e = 0
    t = _EDC
    for b in data:
        e = (e >> 8) ^ t[(e ^ b) & 0xFF]
    return e


# --- ECC (RS over GF(2^8), P and Q parity) ---
_F = [0] * 256
_B = [0] * 256
for i in range(256):
    j = (i << 1) ^ (0x11D if i & 0x80 else 0)
    _F[i] = j & 0xFF
    _B[i ^ j & 0xFF] = i


def _ecc_pq(buf, major_count, minor_count, major_mult, minor_inc, out_off):
    size = major_count * minor_count
    for major in range(major_count):
        index = (major >> 1) * major_mult + (major & 1)
        ecc_a = 0
        ecc_b = 0
        for _ in range(minor_count):
            temp = buf[12 + index]
            index += minor_inc
            if index >= size:
                index -= size
            ecc_a ^= temp
            ecc_b ^= temp
            ecc_a = _F[ecc_a]
        ecc_a = _B[_F[ecc_a] ^ ecc_b]
        buf[out_off + major] = ecc_a
        buf[out_off + major + major_count] = ecc_a ^ ecc_b


def bcd(n):
    return ((n // 10) << 4) | (n % 10)


def encode_mode1(lba, user):
    """lba: absolute sector index within the track file (MSF adds 150)."""
    assert len(user) == 2048
    a = lba + 150
    m, s, f = a // (75 * 60), (a // 75) % 60, a % 75
    buf = bytearray(2352)
    buf[0:12] = SYNC
    buf[12:16] = bytes([bcd(m), bcd(s), bcd(f), 1])
    buf[16:2064] = user
    struct.pack_into('<I', buf, 2064, edc(buf[0:2064]))
    # 2068..2075 zero
    _ecc_pq(buf, 86, 24, 2, 86, 2076)    # P
    _ecc_pq(buf, 52, 43, 86, 88, 2076 + 172)  # Q
    return bytes(buf)


class Track:
    """MODE1/2352 track file held in memory with sector-level edits."""

    def __init__(self, path):
        self.raw = bytearray(open(path, 'rb').read())
        assert len(self.raw) % 2352 == 0

    @property
    def sectors(self):
        return len(self.raw) // 2352

    def user(self, lba):
        o = lba * 2352 + 16
        return bytes(self.raw[o:o + 2048])

    def read(self, lba, size):
        out = bytearray()
        n = (size + 2047) // 2048
        for i in range(n):
            out += self.user(lba + i)
        return bytes(out[:size])

    def write_sector(self, lba, user):
        if lba >= self.sectors:
            self.raw += b'\0' * (2352 * (lba + 1 - self.sectors))
        self.raw[lba * 2352:(lba + 1) * 2352] = encode_mode1(lba, user)

    def write(self, lba, data):
        n = (len(data) + 2047) // 2048
        data = data + b'\0' * (n * 2048 - len(data))
        for i in range(n):
            chunk = data[i * 2048:(i + 1) * 2048]
            if lba + i < self.sectors and self.user(lba + i) == chunk:
                continue
            self.write_sector(lba + i, chunk)

    def save(self, path):
        open(path, 'wb').write(self.raw)


# --- ISO9660 directory (root only: this disc has no subdirectories) ---
def root_records(track):
    pvd = track.user(16)
    assert pvd[1:6] == b'CD001'
    root = pvd[156:156 + 34]
    lba = struct.unpack('<I', root[2:6])[0]
    size = struct.unpack('<I', root[10:14])[0]
    recs = []
    data = track.read(lba, size)
    o = 0
    while o < size:
        ln = data[o]
        if ln == 0:
            o = (o // 2048 + 1) * 2048
            continue
        name_len = data[o + 32]
        name = data[o + 33:o + 33 + name_len].decode('ascii', 'replace')
        recs.append({'name': name, 'rec_off': o, 'lba': struct.unpack('<I', data[o + 2:o + 6])[0],
                     'size': struct.unpack('<I', data[o + 10:o + 14])[0]})
        o += ln
    return lba, size, recs


def find_file(track, name):
    for r in root_records(track)[2]:
        if r['name'].split(';')[0].upper() == name.upper():
            return r
    raise KeyError(name)


def set_file(track, name, lba, size):
    dlba, dsize, recs = root_records(track)
    data = bytearray(track.read(dlba, dsize))
    for r in recs:
        if r['name'].split(';')[0].upper() == name.upper():
            o = r['rec_off']
            data[o + 2:o + 10] = struct.pack('<I', lba) + struct.pack('>I', lba)
            data[o + 10:o + 18] = struct.pack('<I', size) + struct.pack('>I', size)
            track.write(dlba, bytes(data))
            return
    raise KeyError(name)


def set_volume_size(track, sectors):
    pvd = bytearray(track.user(16))
    pvd[80:88] = struct.pack('<I', sectors) + struct.pack('>I', sectors)
    track.write_sector(16, bytes(pvd))


def replace_file(track, name, data, log=None):
    """Write file data in place if it fits its sector allocation, else append at track end."""
    r = find_file(track, name)
    old_secs = (r['size'] + 2047) // 2048
    new_secs = (len(data) + 2047) // 2048
    lba = r['lba']
    if new_secs > old_secs:
        lba = track.sectors
        if log:
            log('%s grew %d -> %d sectors: moved to LBA %d' % (name, old_secs, new_secs, lba))
    track.write(lba, data)
    set_file(track, name, lba, len(data))
    if lba + new_secs > struct.unpack('<I', track.user(16)[80:84])[0]:
        set_volume_size(track, track.sectors)
    return lba


if __name__ == '__main__':
    import sys
    t = Track(sys.argv[1])
    # self test: re-encode a few sectors and compare
    for lba in (0, 16, 21, 1000, t.sectors - 1):
        orig = bytes(t.raw[lba * 2352:(lba + 1) * 2352])
        enc = encode_mode1(lba, t.user(lba))
        print(lba, 'match' if orig == enc else 'DIFF')
