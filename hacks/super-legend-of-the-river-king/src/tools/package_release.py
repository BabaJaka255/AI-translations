"""Package a verified build in KNT2_OUT with just the IPS and player guide."""
from datetime import date
import hashlib
import io
import json
from pathlib import Path
import zipfile
import zlib

from verify_release import paths, verify


def main():
    root = Path(paths.ROOT).parent
    out = Path(paths.OUT)
    info = json.loads((root / 'hack.json').read_text(encoding='utf-8'))
    entry, = info['patches']
    base = info['base']
    version = info['version']
    name = f'KawaNoNushiTsuri2_EN_v{version}.ips'
    release = f'SuperLegendOfTheRiverKing_v{version}.zip'
    guide = (root / 'docs' / 'PLAYER.txt').read_text(encoding='ascii')
    patch = (out / 'knt2_en.ips').read_bytes()
    result = verify(patch, out / 'knt2_en.sfc')
    orig = paths.check_rom()
    assert entry['file'] == 'patches/' + name and entry['format'] == 'ips'
    assert base['size'] == len(orig) and base['header'] is False
    for rom, crc, sha in [(orig, base['crc32'], base['sha1']),
                          (result, entry['result_crc32'], entry['result_sha1'])]:
        assert crc == f'{zlib.crc32(rom):08X}' and sha == hashlib.sha1(rom).hexdigest()
        assert crc in guide and sha in guide and f'{len(rom):,}' in guide
    assert name in guide and f'v{version}' in guide.splitlines()[0]

    members = {name: patch, 'README.txt': guide.replace('\n', '\r\n').encode('ascii')}
    stamp = date.fromisoformat(info['updated']).timetuple()[:3] + (0, 0, 0)
    archive = io.BytesIO()
    with zipfile.ZipFile(archive, 'w') as z:
        for key, data in members.items():
            item = zipfile.ZipInfo(key, stamp)
            item.create_system = 3
            item.external_attr = 0o100644 << 16
            z.writestr(item, data, compress_type=zipfile.ZIP_DEFLATED, compresslevel=9)
    with zipfile.ZipFile(archive) as z:
        assert z.namelist() == list(members) and z.testzip() is None
        for key, data in members.items():
            assert z.read(key) == data
    (out / name).write_bytes(patch)
    (out / release).write_bytes(archive.getvalue())
    print(f'{name} and {release} written to {out}')


if __name__ == '__main__':
    main()
