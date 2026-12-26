"""Keep the European effect 10 simulation at its original rate in 1C.

The retail Japanese handler is a stub. The PAL handler both simulates
particles and draws them, with a separate draw-only path for idle frames.
The 900 synchronous initialization passes establish the initial population.
Only subsequent updates represent elapsed gameplay time.
"""
import hashlib
import struct

BASE = 0x1ff000
# Alignment padding in the loadable segment after .text and before VU code.
START = 0x3e92b0
END = 0x3e9300
HANDLER = slice(0x2e1948-BASE, 0x2e21d8-BASE)
DIGEST = '1d5aade44f3ba7dbd54eb526504f949d48e10cd6909e212c9e34b3c73d36c756'


def jump(address):
    return 0x08000000 | (address >> 2)


# With effect age n, round 5n/6 to the nearest integer by computing
# n - floor((n + 2)/6), then add 150 to preserve the phase at age 900.
# A repeated age occurs exactly at n % 6 == 4.
# Only modify this invocation's stack locals. The scheduler's global flag
# and effect age are also read by unrelated code.
CODE = (
    0x2c450384,  # sltiu a1, v0, 900
    0x14a00009,  # bnez a1, wind
    0x24450002,  # addiu a1, v0, 2
    0x24060006,  # addiu a2, zero, 6
    0x00a6001b,  # divu a1, a2
    0x00002812,  # mflo a1
    0x00003010,  # mfhi a2
    0x00451023,  # subu v0, v0, a1
    0x24420096,  # addiu v0, v0, 900 - 750
    0x0006200a,  # movz a0, zero, a2
    0xafa20100,  # local oscillation age
    jump(0x2e1f78),  # wind, retaining the caller's return address
    0xafa400fc,  # local active flag
    # Ground lifetime was decremented after drawing. Freeze it on idle
    # frames as well, then rejoin the retail branch with both loads intact.
    0x10800003, 0xc4410008, jump(0x2e1f10), 0x3c014296,
    jump(0x2e1f34), 0,
)
LINKS = (
    (0x2e19c8, 0x04000000 | jump(START)),  # jal, preserving the delay slot
    (0x2e20c0, 0x8fa201ac),  # wind has a 0xb0 frame, load caller's 0xfc
    (0x2e1f08, jump(START+52)),
    (0x2e1f0c, 0x8fa400fc),
)


def apply(image):
    if hashlib.sha256(image[HANDLER]).hexdigest() != DIGEST:
        raise ValueError('Unexpected European particle handler')
    if len(CODE)*4 > END-START or image[START-BASE:END-BASE] != bytes(END-START):
        raise ValueError('Unexpected executable padding after .text')
    struct.pack_into(f'<{len(CODE)}I', image, START-BASE, *CODE)
    for address, value in LINKS:
        struct.pack_into('<I', image, address-BASE, value)
