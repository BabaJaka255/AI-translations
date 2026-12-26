"""Keep the European DVD's UDF 1.02 bridge in sync with ISO9660.

This handles the verified SLES-50109 layout only. Every regular file has one
short allocation descriptor after 132 bytes of extended attributes.
"""
import binascii
import struct

PARTITION = 276
SECTOR = 2048


def _tag(block, kind, location):
    tag, version, check, _, _, crc, length, pos = struct.unpack_from('<HHBBHHHI', block)
    if (tag, version, pos) != (kind, 2, location) or length > SECTOR-16:
        raise ValueError(f'Unexpected UDF descriptor at {location}')
    if (sum(block[:16])-check) % 256 != check or binascii.crc_hqx(block[16:16+length], 0) != crc:
        raise ValueError(f'Invalid UDF checksum at {location}')


def _store(out, lba, block):
    length = struct.unpack_from('<H', block, 10)[0]
    struct.pack_into('<H', block, 8, binascii.crc_hqx(block[16:16+length], 0))
    block[4] = (sum(block[:16])-block[4]) % 256
    out.seek(lba * SECTOR)
    out.write(block)


def _files(disc):
    entries = {(e.lba, e.size): e.path for e in disc.files()}
    if len(entries) != 155:
        raise ValueError('Unexpected ISO file table')
    for lba in range(308, 463):
        block = bytearray(disc.read(lba, SECTOR))
        _tag(block, 261, lba-PARTITION)
        if block[27] != 5 or struct.unpack_from('<II', block, 168) != (132, 8):
            raise ValueError(f'Unexpected UDF file entry at {lba}')
        size, rel = struct.unpack_from('<II', block, 308)
        if struct.unpack_from('<QQ', block, 56) != (size, (size+2047)//2048):
            raise ValueError(f'Inconsistent UDF length at {lba}')
        key = (rel+PARTITION, size)
        if key not in entries:
            raise ValueError(f'Inconsistent UDF extent at {lba}')
        yield lba, block, entries.pop(key)


def _volume(disc):
    end = disc.volume_sectors-1
    if disc.file_size != (end+1)*SECTOR:
        raise ValueError('Unexpected DVD length')
    for lba, kind, offset in [(34, 5, 192), (50, 5, 192), (64, 9, 84)]:
        block = bytearray(disc.read(lba, SECTOR))
        _tag(block, kind, lba)
        if struct.unpack_from('<I', block, offset)[0] != end-PARTITION:
            raise ValueError('Unexpected UDF partition length')
        yield lba, block, offset
    for lba in (256, end):
        _tag(disc.read(lba, SECTOR), 2, lba)


def update(source, out, layout, rows, sectors):
    for lba, block, path in _files(source):
        if path in layout:
            size = int(rows[path]['out_bytes'])
            struct.pack_into('<QQ', block, 56, size, (size+2047)//2048)
            struct.pack_into('<II', block, 308, size, layout[path]-PARTITION)
            _store(out, lba, block)
    for lba, block, offset in _volume(source):
        struct.pack_into('<I', block, offset, sectors-1-PARTITION)
        _store(out, lba, block)
    anchor = bytearray(source.read(source.volume_sectors-1, SECTOR))
    struct.pack_into('<I', anchor, 12, sectors-1)
    _store(out, sectors-1, anchor)
    if sectors != source.volume_sectors:
        out.seek((source.volume_sectors-1)*SECTOR)
        out.write(bytes(SECTOR))


def verify(source, result):
    list(_volume(result))
    original = {lba: path for lba, _, path in _files(source)}
    actual = {lba: path for lba, _, path in _files(result)}
    if original != actual:
        raise ValueError('UDF and ISO9660 file maps disagree')
