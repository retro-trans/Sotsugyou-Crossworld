"""First step after cloning: copy the game files the tools need out of your own disc image.

    py -3.11 tools/unpack.py    Track 1 in the project folder -> work/source/files + work/source/scr
"""
import hashlib
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import cdimage  # noqa: E402
import mrg  # noqa: E402

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
DISC = os.path.join(ROOT, 'Sotsugyou Crossworld (Japan) (Track 1).bin')
SHA256 = '894194224c2cd01aa42205ead6a5ff4f34823d956b13746f3e16c4274eb8de9b'
WANT = ('0KERNEL.BIN', 'BOXMAP.BIN', 'DC.MRG', 'EDDC.MRG', 'EVDC.MRG', 'KANA.FON', 'KANJI.FON', 'OPDC.MRG',
        'OTHER_CG.MRG', 'PP.MRG', 'SCR.MRG', 'SCW_ABS.TXT', 'SCW_BIB.TXT', 'SCW_CPY.TXT', 'SDDRVS.TSK')


def main():
    if not os.path.exists(DISC):
        sys.exit('put your own disc image here first: ' + DISC)
    h = hashlib.sha256()
    with open(DISC, 'rb') as f:
        for b in iter(lambda: f.read(1 << 22), b''):
            h.update(b)
    if h.hexdigest() != SHA256:
        sys.exit('this is not the supported disc (T-10503G V1.002)\n  expected %s\n  got      %s' % (SHA256, h.hexdigest()))
    files, scr = (os.path.join(ROOT, 'work', 'source', d) for d in ('files', 'scr'))
    os.makedirs(files, exist_ok=True)
    os.makedirs(scr, exist_ok=True)
    track = cdimage.Track(DISC)
    recs = {r['name'].split(';')[0]: r for r in cdimage.root_records(track)[2]}
    for n in WANT:
        open(os.path.join(files, n), 'wb').write(track.read(recs[n]['lba'], recs[n]['size']))
    entries = mrg.read_all(os.path.join(files, 'SCR.MRG'))[1]
    for f in entries:
        open(os.path.join(scr, f['name']), 'wb').write(f['data'])
    print(len(WANT), 'files,', len(entries), 'scripts')


if __name__ == '__main__':
    main()
