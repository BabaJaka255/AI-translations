"""Compare the first two rendered lines of each distinct bank-5 entry against a previous IPS."""
from pathlib import Path
import sys

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / 'build'))
import knt2lib
import paths
from verify_release import read_patch


def main():
    source = paths.check_rom()
    earlier = read_patch(source, Path(paths.REG_IPS).read_bytes())
    current = Path(paths.out('knt2_en.sfc')).read_bytes()
    from sim import make_cpu, run_dialog, render_stage

    checked = set()
    changed = 0
    for i, ptr in enumerate(knt2lib.strings(source)[0]):
        if ptr in checked:
            continue
        checked.add(ptr)
        images = []
        for label, rom in [('baseline', earlier), ('current', current)]:
            try:
                cpu = make_cpu(rom)
                run_dialog(cpu, ptr, 5)
                images.append(render_stage(cpu, rows=2).tobytes())
            except Exception as exc:
                raise RuntimeError(f'{label} simulation failed at ID {i}, $05:{ptr:04X}') from exc
        if images[0] != images[1]:
            changed += 1
            print(f'Diff at ID {i}, $05:{ptr:04X}')
    assert len(checked) == 526
    print(f'{len(checked)} distinct entries simulated. {changed} differ in their first two rendered lines.')


if __name__ == '__main__':
    main()
