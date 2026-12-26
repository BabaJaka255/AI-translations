"""Build, upgrade or verify the European 60 Hz version of 7 Blades."""
import argparse
import hashlib
from pathlib import Path
import struct
import sys

ROOT = Path(__file__).resolve().parent
sys.path.insert(0, str(ROOT/'tools'))
import b7_pal60_disc as disc

RC3N_SHA256 = 'a4c2e1aa9fd5430d1b2e8519073048ae814561c7c0f1f479359e03bc474b1f0a'
RC4_SHA256 = 'e54c418ca0a5b40cad8363909f2ef4cc234d424c303dc2f50a70396d7f77bae0'
RC5_SHA256 = 'a72fc80c0a2faa1f8778d1b7902c2f85e724c0889a6d23b90bd21724c2918c66'
RC6_ELF_SHA256 = '29158840f0fd820f2fce8ff8f5f64c0991a249b590b78bcd890820917f5ffab4'


def sha256(path):
    digest = hashlib.sha256()
    with path.open('rb') as f:
        for chunk in iter(lambda: f.read(4 << 20), b''):
            digest.update(chunk)
    return digest.hexdigest()


def upgrade(source, output):
    if output.exists():
        raise FileExistsError('Choose a new output filename. Already exists: ' + str(output))
    digest = sha256(source)
    if digest not in (RC3N_SHA256, RC4_SHA256, RC5_SHA256):
        raise ValueError('Upgrade requires RC3N, RC4 or RC5. Use build with both original discs for any other input.')
    with disc.base.Iso(str(source)) as iso:
        boot = next(e for e in iso.files() if e.path == disc.base.BOOT)
        image = bytearray(iso.read_file(boot))
    if digest == RC3N_SHA256:
        disc.base.feedback.apply(image)
    branch = 0x303908 - disc.goku.BASE
    if digest != RC5_SHA256:
        if struct.unpack_from('<I', image, branch)[0] != 0x1060003f:
            raise ValueError('Unexpected Street 1 branch')
        struct.pack_into('<I', image, branch, 0x1060003e)
    if struct.unpack_from('<40I', image, 0x3038a0 - disc.goku.BASE) != tuple(disc.goku._schedule()):
        raise ValueError('Unexpected Street 1 schedule')
    disc.packets.publish_after_writeback(image)
    if hashlib.sha256(image).hexdigest() != RC6_ELF_SHA256:
        raise ValueError('Unexpected upgraded executable')
    with source.open('rb') as src, output.open('xb') as dst:
        for chunk in iter(lambda: src.read(4 << 20), b''):
            dst.write(chunk)
        dst.seek(boot.lba * 2048)
        dst.write(image)


def verify(output):
    actual = sha256(output)
    expected = (ROOT/'SHA256.txt').read_text().split()[0].lower()
    if actual != expected:
        raise ValueError('Output differs from tested build. SHA-256 ' + actual)
    print('Verified output SHA-256', expected)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    sub = parser.add_subparsers(dest='operation', required=True)
    build = sub.add_parser('build', help='Create a new 60 Hz disc image')
    build.add_argument('europe', type=Path)
    build.add_argument('japan', type=Path)
    build.add_argument('output', type=Path)
    update = sub.add_parser('upgrade', help='Create a separate RC6 image from verified RC3N, RC4 or RC5')
    update.add_argument('source', type=Path)
    update.add_argument('output', type=Path)
    sub.add_parser('verify', help='Verify a completed image').add_argument('output', type=Path)
    args = parser.parse_args()
    if args.operation == 'build':
        print('Checking both source discs, rebuilding 94 movies and verifying the disc. This can take several minutes.', flush=True)
        disc.build(args.europe, args.japan, ROOT/'audit.csv', args.output)
    elif args.operation == 'upgrade':
        print('Checking RC3N, RC4 or RC5 and writing a separate RC6 image.', flush=True)
        upgrade(args.source, args.output)
    verify(args.output)


if __name__ == '__main__':
    try:
        main()
    except (OSError, ValueError) as error:
        raise SystemExit(str(error))
