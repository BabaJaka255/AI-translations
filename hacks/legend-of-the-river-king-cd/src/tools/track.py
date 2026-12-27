"""Expected raw Track 02. Use before dumping so a bad track cannot replace the manifest."""
from hashlib import sha1
from pathlib import Path
import sys

SIZE = 7832160
SHA1 = '660c5950bf93a35a095b53116379b760875d07f3'
PREGAP = 224
RAW = 2352
COPY2 = 1478


def check(raw):
    if not __debug__:
        raise RuntimeError('Build and verify with Python assertions enabled.')
    if len(raw) != SIZE or sha1(raw).hexdigest() != SHA1:
        raise ValueError('Expected a clean Japanese Track 02 BIN (7,832,160 bytes, CRC32 269CFEAF)')


def payload(raw):
    return b''.join(raw[p+16:p+2064] for p in range(PREGAP * RAW, len(raw), RAW))


if __name__ == '__main__':
    check(Path(sys.argv[1]).read_bytes())
