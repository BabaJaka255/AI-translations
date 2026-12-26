"""Append Yuri's sight to an English SLPM_650.08. Also usable on the test release."""
import argparse
import sys
from pathlib import Path
import struct
import subprocess
import tempfile

from b7_build_jp import CC, CF, SEG, HEAP_END, addiu, hilo, lui


def extend(elf, cc, module, entry, hooks, options):
    data = bytearray(elf)
    if data[:6] != b'\x7fELF\x01\x01' or struct.unpack_from('<HH', data, 42) != (32, 2):
        raise ValueError('Expected the English build with two ELF program headers')
    ph = struct.unpack_from('<I', data, 28)[0] + 32
    kind, off, va, _, size, mem, flags, _ = struct.unpack_from('<8I', data, ph)
    if (kind, va, off + size, mem, flags) != (1, SEG, len(data), size, 7) or size % 16:
        raise ValueError('Unexpected English segment layout')

    def replace(addr, old, new):
        pos = addr - 0x200000 + 0x1000
        if struct.unpack_from('<I', data, pos)[0] != old:
            raise ValueError(f'Unexpected instruction or pointer at {addr:#x}')
        struct.pack_into('<I', data, pos, new)

    # Link separately so no earlier hooks, data addresses or text pools move.
    start = va + size
    blob, syms = compile_module(cc, module, entry, options, start)
    end = syms['_end']
    if not start <= syms[entry] < start + len(blob) <= end:
        raise ValueError('Invalid extension segment')
    old = struct.unpack_from('<I', data, 0x4ba66c - 0x1ff000)[0]
    heap = max(old, (end + 255) & ~255)
    if old < start or heap > 0x6f2f20:
        raise ValueError('Insufficient heap space for extension')
    for addr, old_word, op, name in hooks:
        if not start <= syms[name] < start + len(blob):
            raise ValueError(f'Invalid target for {name}')
        replace(addr, old_word, op | (syms[name] >> 2))
    replace(0x4ba66c, old, heap)
    for reg, addr, before, after in ((4, 0x20006c, old, heap),
                                     (5, 0x200070, HEAP_END - old, HEAP_END - heap)):
        hi, lo = hilo(before)
        h, l = hilo(after)
        replace(addr, lui(reg, hi), lui(reg, h))
        replace(addr + 8, addiu(reg, reg, lo), addiu(reg, reg, l))
    struct.pack_into('<II', data, ph + 16, end - va, end - va)
    data.extend(blob.ljust(end - start, b'\0'))
    return data


def compile_module(cc, module, entry, options, start):
    src = Path(__file__).resolve().parents[1] / 'code' / 'subtitle' / (module if '.' in module else module + '.c')
    with tempfile.TemporaryDirectory() as tmp:
        def run(tool, *args):
            return subprocess.check_output([cc + tool, *args], cwd=tmp)
        Path(tmp, 'module.ld').write_text(f"""
OUTPUT_ARCH(mips)
ENTRY({entry})
SECTIONS {{
    . = {start:#x};
    .text : {{ *(.text*) }}
    .rodata : {{ *(.rodata*) }}
    .data : {{ *(.data*) *(.sdata*) *(.sbss*) *(.bss*) *(COMMON) }}
    . = ALIGN(16);
    _end = .;
    /DISCARD/ : {{ *(.MIPS.*) *(.comment) *(.pdr) *(.gnu.attributes) *(.reginfo) *(.note*) }}
}}
""")
        run('gcc', '-EL', *options, '-Os', '-c', str(src), '-o', 'module.o')
        run('ld', '-m', 'elf32ltsmipn32', '-T', 'module.ld', '-o', 'module.elf', 'module.o')
        run('objcopy', '-O', 'binary', 'module.elf', 'module.bin')
        syms = {name: int(addr, 16) for addr, _, name in
                (s.split() for s in run('nm', 'module.elf').decode().splitlines() if len(s.split()) == 3)}
        blob = Path(tmp, 'module.bin').read_bytes()
    return blob, syms


def install(elf, cc=CC):
    hooks = [(0x3b4184, 0x08000000 | (0x3b3890 >> 2), 0x08000000, 'yuri_sight')]
    return extend(elf, cc, 'sight', 'yuri_sight', hooks, CF)


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('input', type=Path)
    parser.add_argument('output', type=Path)
    parser.add_argument('--prefix', default=CC, help='Cross tool prefix')
    args = parser.parse_args()
    if args.input.suffix.lower() == '.iso':
        sys.path.insert(0, str(Path(__file__).resolve().parents[1] / 'toolkit'))
        from rhtk.ps2 import Iso, patch_iso
        with Iso(str(args.input)) as iso:
            result = install(iso.read_file('/SLPM_650.08'), args.prefix)
        with tempfile.TemporaryDirectory() as tmp:
            exe = Path(tmp, 'SLPM_650.08')
            exe.write_bytes(result)
            args.output.touch(exist_ok=False)
            patch_iso(str(args.input), str(args.output), {'/SLPM_650.08': str(exe)})
    else:
        result = install(args.input.read_bytes(), args.prefix)
        with args.output.open('xb') as f:
            f.write(result)
