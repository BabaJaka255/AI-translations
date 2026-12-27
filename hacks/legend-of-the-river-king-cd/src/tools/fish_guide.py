"""Fish guide (図鑑) overlay: sector 82, bank $80 at $8000.

Every string is reached through a 7-byte stub `ldx #hi / ldy #lo / jmp $8d75` (202 stubs at
$87EF-$8D74), so the whole string pool ($8D80-$95EF) is rebuilt and the stubs re-pointed.
Overflow goes to the unused tail of the bank ($9D4E-$9FFF).
"""
import sys, os
sys.path.insert(0, os.path.dirname(__file__))
import kslib

SECTOR = 82
STUBS = 0x87EF
POOL = [(0x8D80, 0x95F0), (0x9D4E, 0xA000)]
W = 22                      # detail window: 11 cells
USE_W = 16

# Area headers use the same area names as the menus
AREAS = {'渓流': 'Glen', '上流': 'High', '中流': 'Mid', '下流': 'Low', '河口': 'Bay'}
# Shared River King glossary. The 45 cm fish in this guide is a flathead.
FISH = {
    'イワナ': 'Char', 'ヤマメ': 'Masu Trout', 'カジカ': 'Sculpin', 'ニジマス': 'Rainbow Trout',
    'アマゴ': 'Red-Spotted Trout', 'ヒメマス': 'Kokanee', 'ブラウントラウト': 'Brown Trout',
    'カワマス': 'Brook Trout', 'ワカサギ': 'Pond Smelt', 'ブラックバス': 'Black Bass', 'ウグイ': 'Dace',
    'コイ': 'Carp', 'ドンコ': 'Dark Sleeper', 'オイカワ': 'Pale Chub', 'モツゴ': 'Topmouth Gudgeon',
    'イトモロコ': 'Slender Gudgeon', 'ギギ': 'Bagrid Catfish', 'サクラマス': 'Masu Salmon',
    'コクレン': 'Bighead Carp', 'ハクレン': 'Silver Carp', 'ムギツク': 'Striped Shiner',
    'ホンモロコ': 'Willow Gudgeon', 'ヤマノカミ': 'Roughskin Sculpin', 'ドジョウ': 'Loach',
    'タモロコ': 'Field Gudgeon', 'カワムツ': 'Dark Chub', 'キンブナ': 'Gold Crucian Carp',
    'フナ': 'Crucian Carp', 'アカザ': 'Torrent Catfish', 'メダカ': 'Ricefish', 'ブルーギル': 'Bluegill',
    'オヤニラミ': 'Aucha Perch', 'ハリヨ': 'Threespine Stickleback', 'トミヨ': 'Ninespine Stickleback',
    'タイワンドジョウ': 'Taiwan Snakehead', 'ヘラブナ': 'White Crucian Carp', 'ナマズ': 'Catfish',
    'サヨリ': 'Halfbeak', 'ハス': 'Three-lips', 'ワタカ': 'Lakeweed Chub', 'カマツカ': 'Pike Gudgeon',
    'ツチフキ': 'False Gudgeon', 'シマドジョウ': 'Spined Loach', 'カムルチー': 'Northern Snakehead',
    'ヒガイ': 'Higai', 'ソウギョ': 'Grass Carp', 'ニゴイ': 'Barbel Steed', 'メゴチ': 'Flathead',
    'マルタ': 'Pacific Redfin', 'ハゼ': 'Goby', 'ボラ': 'Mullet', 'スズキ': 'Sea Bass',
}
# Notes start in column 10. Keep the last tile clear of the frame.
USES = {
    '塩焼き': 'Salt-grilled', '美味': 'Tasty', '鑑賞用': 'Ornamental', 'みそ汁絶品': 'Great miso soup',
    'まずい': 'Tastes bad', '刺身': 'Sashimi', 'バター焼き': 'Butter-fried', 'フライ': 'Breaded & fried',
    'スポーツ用': 'For sport', '味噌田楽': 'Miso dengaku', 'コイこく': 'Carp soup', '甘煮つけ': 'Sweet stew',
    '白焼き': 'Plain-grilled', 'つくだに': 'Tsukudani', '煮つけ': 'Simmered', 'つけやき': 'Tsukeyaki',
    'みそ汁': 'Miso soup', 'からあげ': 'Fried', '煮びたし': 'Nibitashi', '食べない': 'Not eaten',
    'あらい': 'Arai', '蒲焼き': 'Kabayaki', '吸物': 'Soup', 'なれずし': 'Narezushi',
    '産卵期美味': 'Best at spawning', '天ぷら': 'Tempura', 'カラスミ': 'Bottarga', '夏のあらい': 'Summer arai',
    '極めて美味': 'Delicious!', 'くんせい': 'Smoked', 'すし': 'Sushi', '甘露煮': 'Candied',
    '酢のもの': 'Vinegared',
}
LABELS = {
    '長　さ　　　　Ｃｍ': 'Length' + ' ' * 12 + 'cm',   # number in cells 7-8
    '釣　果　　　　　匹': 'Caught'.ljust(20),      # count in cells 7-9
    '利　用': 'Use', '戻る': 'Back', '続く': 'Next', '終り': 'End',
}

def translate(jp, index=None):
    """Japanese pool string -> English text, or None to keep the original bytes."""
    if index is not None and 69 <= index <= 120:
        # The unspaced Brown Trout and Taiwan Snakehead titles also need centring.
        en = FISH[jp.replace('　', '')]
        assert len(en) <= W, en
        return en.center(W).rstrip()
    if jp in LABELS: return LABELS[jp]
    if jp in USES: assert len(USES[jp]) <= USE_W, jp; return USES[jp]
    if jp in FISH: return FISH[jp]
    if jp.startswith('（') and jp[1:3] in AREAS:          # （渓流の魚１）
        return '%s (%s/2)' % (AREAS[jp[1:3]], chr(ord(jp[5]) - 0xFEE0))
    name = jp.replace('　', '')
    if name in FISH:                                       # spaced title on the detail page
        en = FISH[name]; assert len(en) <= W, en
        return (' ' * ((W - len(en)) // 2) + en).rstrip()
    return None                                            # full-width numbers, variables

def enc(text):
    b = text.encode('ascii')
    if len(b) % 2: b += b' '
    return b + b'\0\0'

# Each page has six 512-byte column-major block maps, even if some
# slots are unused. The original frame is 10 blocks wide (18 inner tiles).
# Move just the left and right edges and extend the existing fill on that
# picture. Different pictures use different block numbers.
PAGE_SIZES = (6, 5, 6, 5, 6, 5, 5, 5, 5, 4)
MAP_SECTOR = 694


def widen_frames(t):
    for page, count in enumerate(PAGE_SIZES):
        for entry in range(count):
            sec = MAP_SECTOR + 32 * page + entry // 4
            offset = (entry % 4) * 512
            blocks = t.read(sec, offset, 512)
            left, fill, right = (blocks[32 * x + 8:32 * x + 14] for x in (3, 4, 12))
            assert left != fill != right
            assert all(blocks[32 * x + 8:32 * x + 14] == fill for x in range(4, 12))
            for x, column in ((2, left), (3, fill), (12, fill), (13, right)):
                t.write(sec, offset + 32 * x + 8, column)


def layout(bank):
    """Guard each instruction before changing its BAT column or sprite X."""
    def change(addr, old, new, opcode=0xA9):
        p = addr - 0x8000
        assert bank[p:p+2] == bytes((opcode, old)), hex(addr)
        bank[p+1] = new

    # Shift each list row three tiles left. Keep Back, Next and End in
    # their old columns, including when re-entering the list from a detail.
    for addr, x in zip(range(0x87B0, 0x87E6, 9), (10, 202, 138, 74, 10, 202)):
        change(addr, x, x - 3)
    for addr in (0x8263, 0x83C1, 0x84B5):
        change(addr, 0x60, 0x48)
    for addr in (0x828C, 0x82C7):
        change(addr, 0x80, 0x98, 0x69)

    # The inner columns are 5..26. The old name origin was 8, so even
    # a name which fitted the old box on paper could overwrite its border.
    change(0x970F, 0x48, 0x45)
    for addr, x in ((0x96EE, 0xC7), (0x96F9, 0x47), (0x9704, 0xC7)):
        change(addr, x, x - 1)
    for addr, x in ((0x9D05, 0xCF), (0x9D0E, 0xD1), (0x9D17, 0xD3),
                    (0x9D32, 0x51), (0x9D3B, 0x53), (0x9D44, 0x55)):
        change(addr, x, x + 3)
    change(0x9D20, 0xCF, 0xCA)
    change(0x9D29, 0x4F, 0x4A)



def rebuild(t, chars=None):
    """t: build_patch.Track. Returns bytes used per pool region."""
    bank = bytearray(b''.join(t.read(SECTOR + i) for i in range(4)))
    widen_frames(t)
    layout(bank)
    def at(a): return a - 0x8000
    stubs = []; p = STUBS
    while bank[at(p)] == 0xA2 and bank[at(p) + 2] == 0xA0 and bank[at(p) + 4:at(p) + 7] == b'\x4c\x75\x8d':
        stubs.append((p, bank[at(p) + 1] << 8 | bank[at(p) + 3])); p += 7
    assert len(stubs) == 202, len(stubs)
    blobs = {}
    for index, (_, a) in enumerate(stubs):
        jp, n = kslib.parse(bytes(bank), at(a))
        en = translate(jp, index)
        if chars is not None and en is not None: chars.update(en.encode('ascii'))
        blobs[a] = enc(en) if en is not None else bytes(bank[at(a):at(a) + n])
    for lo, hi in POOL: bank[at(lo):at(hi)] = bytes(hi - lo)
    placed = {}; regions = [list(r) for r in POOL]
    for p, a in stubs:
        b = blobs[a]
        if b not in placed:
            for r in regions:
                if r[0] + len(b) <= r[1]: placed[b] = r[0]; bank[at(r[0]):at(r[0]) + len(b)] = b; r[0] += len(b); break
            else: raise ValueError('fish guide strings do not fit')
        q = placed[b]; bank[at(p) + 1] = q >> 8; bank[at(p) + 3] = q & 0xFF
    t.write(SECTOR, 0, bytes(bank))
    return [r[0] - lo for r, (lo, hi) in zip(regions, POOL)], [hi - lo for lo, hi in POOL]
