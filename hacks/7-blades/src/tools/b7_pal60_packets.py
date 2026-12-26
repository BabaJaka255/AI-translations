"""Keep movie caption packet construction separate from GIF DMA playback."""
import hashlib
import struct

BASE = 0x1ff000
BLOCK = slice(0x2f3db8 - BASE, 0x2f3ee8 - BASE)
EXPECTED = '806b76d3cbb53785fe6401f4fd7fcfa31c858d626792fbc7a95ee45ee60566ad'
ALTERNATING = 'd1db0f4c19afd25cffc2ee5d1048442a30ded222fd5a6c41455e9ef6c296bd1c'


def _check_flush(image):
    if struct.unpack_from('<4I', image, 0x3dfde0-BASE) != (
            0x24030064, 0x0000000c, 0x03e00008, 0):
        raise ValueError('Unexpected FlushCache wrapper')


def publish_after_writeback(image):
    """Finish FlushCache(0) before the VBlank handler can select the packet."""
    if hashlib.sha256(image[BLOCK]).hexdigest() != ALTERNATING:
        raise ValueError('Unexpected alternating movie subtitle packet routine')
    _check_flush(image)
    # At 0x38ca50 the display interrupt reads the cached pointer and can
    # start GIF DMA immediately. Keep the old packet visible until the new
    # chain (including its END tag) has been written back. The FlushCache
    # wrapper preserves s0. The null-allocation exit still goes to 0x2f3ed8.
    offset = 0x2f3ecc - BASE
    publish, flush, arg = struct.unpack_from('<3I', image, offset)
    struct.pack_into('<3I', image, offset, flush, arg, publish)


def apply(image):
    if hashlib.sha256(image[BLOCK]).hexdigest() != EXPECTED:
        raise ValueError('Unexpected movie subtitle packet routine')
    # Reject incompatible code before the first write to the caller's buffer.
    _check_flush(image)
    # v0 = last published packet, a1 = start of the existing 64 KiB allocation.
    # Retail beq/move s0,v0 always reuses the upper half after initialization.
    # Select the lower half on first use or when the upper half is published.
    # Otherwise fall through to the original +0x8000 calculation.
    struct.pack_into('<II', image, 0x2f3dd0 - BASE,
                     0x14450003, 0x00a0802d)  # bne v0,a1,0x2f3de0 / daddu s0,a1,zero
    publish_after_writeback(image)
