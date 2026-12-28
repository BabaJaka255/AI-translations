"""Write standard IPS for this 2 MiB LoROM, including every byte of the expansion."""
import re


def ips(source, target):
    if not len(source) <= len(target) < 0x454F46:
        raise ValueError("Expected a non-shrinking image smaller than IPS's EOF address")
    out = bytearray(b'PATCH')

    def emit(pos, stop, run=False):
        while pos < stop:
            size = min(65535, stop - pos)
            out.extend(pos.to_bytes(3, 'big'))
            if run:
                out.extend(b'\0\0')
                out.extend(size.to_bytes(2, 'big'))
                out.append(target[pos])
            else:
                out.extend(size.to_bytes(2, 'big'))
                out.extend(target[pos:pos+size])
            pos += size

    def span(start, end):
        # Splitting a literal into literal / run / literal adds 13 header bytes.
        pos = start
        for match in re.finditer(rb'(.)\1{13,}', target[start:end], re.S):
            lo, hi = start + match.start(), start + match.end()
            emit(pos, lo)
            emit(lo, hi, True)
            pos = hi
        emit(pos, end)

    # Merge gaps as small as the five-byte header. Do not assume the patcher's
    # initial fill byte for the extra 512 KiB, even when it is zero.
    start, end = None, 0
    for i, v in enumerate(target):
        if i < len(source) and source[i] == v:
            continue
        if start is None or i - end > 5:
            if start is not None:
                span(start, end)
            start = i
        end = i + 1
    if start is not None:
        span(start, end)
    return bytes(out) + b'EOF'
