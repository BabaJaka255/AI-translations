"""Compare the nine updated stage packs with the previous Japanese build and PAL."""
import argparse
from b7_reflections import MOVIES, Iso, bp, br, config


def verify(before, europe, result):
    with Iso(before) as source, Iso(europe) as pal, Iso(result) as output:
        if source.read_file('/SLPM_650.08') != output.read_file('/SLPM_650.08'):
            raise ValueError('Executable changed')
        for name in MOVIES:
            path = '/MOVIE/' + name + '.PSS'
            a, b = source.read_file(path), output.read_file(path)
            if br.remux(a, b'') != br.remux(b, b''):
                raise ValueError(f'Non-level bytes changed in {path}')
            x, y = br.extract(a), br.extract(b)
            if config(y)[3] != config(br.extract(pal.read_file(path)))[3]:
                raise ValueError(f'PAL config mismatch in {path}')
            entries = bp.ncb_list(x)
            if len(entries) != len(bp.ncb_list(y)):
                raise ValueError(path)
            for (n, o, size), (m, offset, length) in zip(entries, bp.ncb_list(y)):
                if (n, o) != (m, offset):
                    raise ValueError(f'Moved member {n} in {path}')
                if n != 'config.txt' and x[o:o+size] != y[offset:offset+length]:
                    raise ValueError(f'Changed member {n} in {path}')
            print(path, flush=True)


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    for arg in ('previous_iso', 'europe_iso', 'result_iso'):
        parser.add_argument(arg)
    args = parser.parse_args()
    verify(args.previous_iso, args.europe_iso, args.result_iso)
