"""Keep gameplay feedback, depth queries and combat overlays in 512x448."""
import hashlib
import struct

BASE = 0x1ff000
STAGE = (1, 2, 0, 512, 448, 0x3f800000, 2, 0, 56, 112)

# In the two tight loops and packed coordinate calculations, unchanged
# neighboring instructions matter as much as the individual edits.
REGIONS = (
    (0x20afdc, 0x20b0c8,
     '1917d123dc5b4c95295981998e335d09c9a1205fc58ae8ae85e35daf8735797c'),
    (0x21876c, 0x218858,
     '53038220374d192bde93d9ab5c71e3254a445ece730cc553c5a0867c3807ff6b'),
    (0x2da144, 0x2da194,
     'bd3989f8ebc78ab2a1220958d4a3a80027c9dd8a723625d3c4660e179302019a'),
    (0x2e2438, 0x2e24e4,
     '5f815ee1a9c6762e5123f9c2de3865e0e0e160c9d5cea69d9eda341a17ea8c0c'),
    (0x2f40b8, 0x2f4100,
     '5356c1ecfc06a0f8f9f4bfcdb0b6f3831e06899390c551e1672aa32ef97c024e'),
    (0x3bc718, 0x3bca68,
     '2e9fc85cc511f1baeb282c8ddda46d884b5fa433edb7b4aa7b668196f1255688'),
)

# EE address, original instruction, replacement instruction.
EDITS = (
    # The 6B zoom uses the ordinary PAL sprite transform. Its destination is
    # already corrected there. Only the V interval changes, to 24..424.
    (0x209a28, 0x3c0401b0, 0x3c040180),
    (0x209a38, 0x3c021e40, 0x3c021a80),

    # 6F and A3 use two copies of the distortion grid. Both axes shared a
    # 511 cap. Load 447 into the unused AT before each four-vertex loop,
    # subtract the GS Y origin in pixels, and clamp V independently of U.
    # Neither loop uses AT elsewhere or calls another routine before MOVZ.
    (0x20afec, 0x00000000, 0x240101bf),
    (0x20b058, 0x2463f900, 0x2463f8e0),
    (0x20b078, 0x28c30201, 0x28c301c0),
    (0x20b07c, 0x0183300a, 0x0023300a),
    (0x21877c, 0x00000000, 0x240101bf),
    (0x2187e8, 0x2463f900, 0x2463f8e0),
    (0x218808, 0x28a30201, 0x28a301c0),
    (0x21880c, 0x0183280a, 0x0023280a),

    # A1 samples the last texel and uses a one-pixel destination bias.
    (0x2d374c, 0x3c021ff0, 0x3c021bf0),
    (0x2d3754, 0x3c036ff0, 0x3c0371f0),
    (0x2d375c, 0x34058ff0, 0x34058df0),

    # 68 (giant sword) packs equal X/Y insets in a0. Form the opposite UV
    # corner as (448 << 20 | 512 << 4) - a0. The inset is smaller than
    # 512, so the U subtraction cannot borrow from V. Preserve opacity,
    # the branch delay slots and the horizontal GS extent 7000..9000.
    (0x2da14c, 0x24050200, 0x3c051c00),
    (0x2da15c, 0x3c067000, 0x3c067200),
    (0x2da164, 0x00b22823, 0x34a52000),
    (0x2da16c, 0x00052900, 0x00000000),
    (0x2da174, 0x00051c38, 0x00000000),
    (0x2da17c, 0x00a32825, 0x00a42823),
    (0x2da180, 0x34079000, 0x34078e00),

    # 6D and 6C inset both edges by 16 and 8 respectively.
    (0x2dacc8, 0x3c051f00, 0x3c051b00),
    (0x2dacd0, 0x3c067000, 0x3c067200),
    (0x2dacd8, 0x34079000, 0x34078e00),
    (0x2db010, 0x3c051f80, 0x3c051b80),
    (0x2db018, 0x3c067000, 0x3c067200),
    (0x2db020, 0x34079000, 0x34078e00),

    # 69 scales around the center, then switches to a fixed rectangle.
    # Keep the European 448-pixel-wide art. Change both vertical paths.
    (0x2dba80, 0x3c014400, 0x3c0143e0),
    (0x2dbaac, 0x2603fe00, 0x2603fe40),
    (0x2dbae8, 0x26107000, 0x26107200),
    (0x2dbb04, 0x24637000, 0x24637200),
    (0x2dbc50, 0x26420900, 0x264208e0),
    (0x2dbc74, 0x24847000, 0x24847200),

    # 7A repeats two horizontally adjacent, 448-high star layers.
    (0x2dbe38, 0x246208c0, 0x246208e0),
    (0x2dbe4c, 0x24637000, 0x24637200),
    (0x2dbe94, 0x246208c0, 0x246208e0),
    (0x2dbea8, 0x24637000, 0x24637200),

    # 79 and C5 use different UV endpoints but the same biased screen.
    (0x2dc0b4, 0x3c052000, 0x3c051c00),
    (0x2dc0bc, 0x3c066ff0, 0x3c0671f0),
    (0x2dc0c4, 0x34078ff0, 0x34078df0),
    (0x2dcc74, 0x3c046ff0, 0x3c0471f0),
    (0x2dcc80, 0x3c051ff0, 0x3c051bf0),
    (0x2dcc88, 0x34038ff0, 0x34038df0),

    # Item/status effects 8C..96. The translated label extends below the
    # calligraphy. Lift the entire group 32 rows, including its moving
    # copies, so the animation and the settled sprite meet at the same Y.
    (0x2df584, 0x246508d4, 0x246508b4),
    (0x2df58c, 0x24630894, 0x24630874),
    (0x2df5e8, 0x246401e4, 0x246401c4),
    (0x2df5f4, 0x246308d4, 0x246308b4),
    (0x2df9a0, 0x244200b4, 0x24420094),

    # D9 lens flare. The visibility query reads a 4x4 depth block aligned
    # down to four pixels. Center at 224 and clamp to 447, so even the
    # last block (444..447) lies in the cleared depth surface.
    (0x2e04c4, 0x24630100, 0x246300e0),
    (0x2e0528, 0x28420200, 0x284201c0),
    (0x2e053c, 0x240701ff, 0x240701bf),

    # 7D has two blend paths. Set v1=0x6ff in either path and use s2 and
    # s3 directly for RGB and alpha. This frees two instructions to offset
    # the Y components of the expanding rectangle by +32 and -32 rows.
    # The original expansion, alpha and 512-pixel X extent are unchanged.
    (0x2e2470, 0x0240302d, 0x240306ff),
    (0x2e247c, 0x0240302d, 0x240306ff),
    (0x2e2480, 0x240306ff, 0x00123a38),
    (0x2e2488, 0x0260102d, 0x00131638),
    (0x2e248c, 0x00063a38, 0x00122438),
    (0x2e2490, 0x00021638, 0x00711823),
    (0x2e2494, 0x00062438, 0x02423025),
    (0x2e2498, 0x00711823, 0x00052900),
    (0x2e249c, 0x00052900, 0x00872025),
    (0x2e24a0, 0x00c23025, 0x00031900),
    (0x2e24a4, 0x00031900, 0x24a2fe00),
    (0x2e24a8, 0x00872025, 0x24670200),
    (0x2e24ac, 0x00051438, 0x00021438),
    (0x2e24b0, 0x00033c38, 0x00073c38),
    (0x2e24c0, 0x3c021ff0, 0x3c021bf0),

    # B9 maps projected points to ST. Its original 640-wide U origin
    # is not the European viewport. Keep the intended V displacement,
    # limit U and V to actual texel centers in 12.4 coordinates.
    (0x2ebb0c, 0x24849400, 0x24849000),
    (0x2ebb20, 0x28822801, 0x28821ff1),
    (0x2ebb2c, 0x28822801, 0x28821ff1),
    (0x2ebb30, 0x24092800, 0x24091ff0),
    (0x2ebb38, 0x28a31c01, 0x28a31bf1),
    (0x2ebb3c, 0x24021c00, 0x24021bf0),

    # TEX0 for slot 3FE. Frame pages are 8192 bytes and texture blocks
    # are 256. The second 512x448 CT16 frame starts at 56 * 32 = 0x700.
    # Keep the texture pitch, format and logical dimensions unchanged.
    (0x2f40cc, 0x34420800, 0x34420700),

    # The defeat counter uses raw GS coordinates. Its digits used to begin
    # at -16 rows (-32 at full expansion). Move the group down 48, putting
    # the ordinary top at 32 and the largest at 16. Leave a gap before the
    # radar by drawing the label at X 348..412. For the six possible digits
    # use X = 392 - (29/32)*width, keeping the right edge at most 412.
    # Changing only position preserves the original count and milestone logic.
    (0x3bc734, 0x3c013f00, 0x3c013f68),
    (0x3bc8f0, 0x3c047240, 0x3c047540),
    (0x3bc8f4, 0x34848680, 0x348485c0),
    (0x3bc908, 0x3c057420, 0x3c057720),
    (0x3bc90c, 0x34a58a80, 0x34a589c0),
    (0x3bc944, 0x3c0143b1, 0x3c0143c4),
    (0x3bc950, 0x26100700, 0x26100730),
    (0x3bc954, 0x24420718, 0x24420748),
)

# These are vertical instructions only. The Japanese disc uses 640-wide
# frames, so its horizontal setup and framebuffer pages are unsuitable.
REFERENCE = (
    (0x20949c, 0x3c040180), (0x2094d8, 0x3c021a80),
    (0x20aae0, 0x2463f8e0), (0x2188d0, 0x2463f8e0),
    (0x2e2ce8, 0x3c051b00), (0x2e3030, 0x3c051b80),
    (0x2e3c30, 0x3c0143e0), (0x2e3fe8, 0x246208e0),
    (0x2e4228, 0x3c051c00), (0x2e4e10, 0x3c051bf0),
    (0x2e9504, 0x3c041bf0),
)


def verify_reference(japan):
    for pc, expected in REFERENCE:
        if struct.unpack_from('<I', japan, pc - BASE)[0] != expected:
            raise ValueError(f'Unexpected Japanese effect at {pc:#x}')


def apply(image):
    """Apply to a converted European executable, also used to upgrade RC3N."""
    if struct.unpack_from('<10I', image, 0x49e3f8 - BASE) != STAGE:
        raise ValueError('Expected the 512x448 NTSC gameplay surface')
    for first, end, digest in REGIONS:
        if hashlib.sha256(image[first - BASE:end - BASE]).hexdigest() != digest:
            raise ValueError(f'Unexpected European drawing routine at {first:#x}')
    for pc, original, _ in EDITS:
        if struct.unpack_from('<I', image, pc - BASE)[0] != original:
            raise ValueError(f'Unexpected European drawing instruction at {pc:#x}')
    for pc, _, replacement in EDITS:
        struct.pack_into('<I', image, pc - BASE, replacement)
