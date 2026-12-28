"""Step 1 of the glossary: collect every name and term with its Japanese source (writes out/glossary_rows.json).
Then run glossary_build.py to write docs/glossary.{csv,xlsx,html}."""
from pathlib import Path
import json
import sys

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / 'build'))
import paths as P
import text_rules as rules
import user_edits

Z = user_edits.Z_USER
FSH = user_edits.FISHERY_SHORT_USER
MSH = user_edits.MAP_SHORT_USER
EN = user_edits.EN_USER
rom = P.check_rom()
data = rules.sources(rom)
rules.validate(data, EN, Z, user_edits.FD_USER, FSH, MSH)
S, locations, descriptions, fish = data
# --- kana -> Hepburn
H="あいうえおかきくけこさしすせそたちつてとなにぬねのはひふへほまみむめもやゆよらりるれろわをんがぎぐげござじずぜぞだぢづでどばびぶべぼぱぴぷぺぽ"
R="a i u e o ka ki ku ke ko sa shi su se so ta chi tsu te to na ni nu ne no ha hi fu he ho ma mi mu me mo ya yu yo ra ri ru re ro wa o n ga gi gu ge go za ji zu ze zo da ji zu de do ba bi bu be bo pa pi pu pe po".split()
K={h:r for h,r in zip(H,R)}
SM={'ゃ':'ya','ゅ':'yu','ょ':'yo'}; SV={'ぁ':'a','ぃ':'i','ぅ':'u','ぇ':'e','ぉ':'o'}
def kata2hira(s): return ''.join(chr(ord(c)-0x60) if 'ァ'<=c<='ヶ' else c for c in s)
def romaji(s):
    t=kata2hira(s); out=''; i=0
    if any(not(c in K or c in SM or c in SV or c in 'っー・ ') for c in t): return ''
    while i<len(t):
        c=t[i]
        if c=='っ':
            nx=K.get(t[i+1],'') if i+1<len(t) else ''; out+=('t' if nx.startswith('ch') else nx[:1]); i+=1; continue
        if c=='ー':
            M={'a':'ā','i':'ī','u':'ū','e':'ē','o':'ō'}
            if out and out[-1] in M: out=out[:-1]+M[out[-1]]
            i+=1; continue
        if c=='・': out+=' / '; i+=1; continue
        if c==' ': out+=' '; i+=1; continue
        if c in SM:
            b=out[-1:] ; 
            if out.endswith('i'): out=out[:-1]; 
            out+=('' if out.endswith(('sh','ch','j')) else '')+(SM[c] if not out.endswith(('sh','ch','j')) else SM[c][1:]); i+=1; continue
        if c in SV:
            if out.endswith('u') and c in 'ぃぇぉ' and out[-2:-1] in ('f','w','') : out=out[:-1]
            elif out.endswith('i') and c=='ぇ': out=out[:-1]
            elif out.endswith(('e','o','u','a','i')) and c=='ぃ': out=out[:-1]
            out+=SV[c]; i+=1; continue
        out+=K[c]; i+=1
    return out.capitalize()
SCI={'イワナ':'Salvelinus leucomaenis','アメマス':'Salvelinus leucomaenis (sea-run form)','ヤマメ':'Oncorhynchus masou masou (river form)',
'アマゴ':'Oncorhynchus masou ishikawae (river form)','カジカ':'Cottus pollux','ニジマス':'Oncorhynchus mykiss','ヒメマス':'Oncorhynchus nerka (landlocked)',
'ブラウントラウト':'Salmo trutta','カワマス':'Salvelinus fontinalis','ワカサギ':'Hypomesus nipponensis','ブラックバス':'Micropterus salmoides',
'ウグイ':'Pseudaspius hakonensis','コイ':'Cyprinus carpio','ドンコ':'Odontobutis obscura','オイカワ':'Opsariichthys platypus','モツゴ':'Pseudorasbora parva',
'イトモロコ':'Squalidus gracilis','ギギ':'Tachysurus nudiceps','サクラマス':'Oncorhynchus masou masou (sea-run form)','コクレン':'Hypophthalmichthys nobilis',
'ハクレン':'Hypophthalmichthys molitrix','ムギツク':'Pungtungia herzi','ホンモロコ':'Gnathopogon caerulescens','ヤマノカミ':'Trachidermus fasciatus',
'ドジョウ':'Misgurnus anguillicaudatus','タモロコ':'Gnathopogon elongatus','カワムツ':'Candidia temminckii','キンブナ':'Carassius buergeri subsp.',
'マブナ':'Carassius spp. (wild crucian carp)','アカザ':'Liobagrus reinii','メダカ':'Oryzias latipes','ブルーギル':'Lepomis macrochirus',
'オヤニラミ':'Coreoperca kawamebari','ハリヨ':'Gasterosteus aculeatus subsp.','トミヨ':'Pungitius sinensis','ライギョ':'Channa spp.',
'ヘラブナ':'Carassius cuvieri','ナマズ':'Silurus asotus','サヨリ':'Hyporhamphus sajori','ハス':'Opsariichthys uncirostris','ワタカ':'Ischikauia steenackeri',
'カマツカ':'Pseudogobio esocinus','ツチフキ':'Abbottina rivularis','シマドジョウ':'Cobitis biwae','カムルチー':'Channa argus',
'ヒガイ':'Sarcocheilichthys variegatus','ソウギョ':'Ctenopharyngodon idella','アオウオ':'Mylopharyngodon piceus','ニゴイ':'Hemibarbus barbus',
'マルタ':'Pseudaspius brandtii','ハゼ':'Gobiidae (e.g. Acanthogobius flavimanus)','ボラ':'Mugil cephalus','スズキ':'Lateolabrax japonicus',
'アカメ':'Lates japonicus','アユ':'Plecoglossus altivelis','タナゴ':'Acheilognathus melanogaster','ウナギ':'Anguilla japonica',
'オオウナギ':'Anguilla marmorata','アブラハヤ':'Rhynchocypris lagowskii','クロダイ':'Acanthopagrus schlegelii','ヌマガレイ':'Platichthys stellatus',
'クサフグ':'Takifugu alboplumbeus','テナガエビ':'Macrobrachium nipponense','サツキマス':'Oncorhynchus masou ishikawae (sea-run form)',
'イモリ':'Cynops pyrrhogaster','ザリガニ':'Procambarus clarkii','スッポン':'Pelodiscus sinensis'}
FNOTE = {
    'ヤマメ': 'River form of the masu salmon. The game lists the sea-run form separately.',
    'サクラマス': 'Sea-run form of ヤマメ (Masu Trout).',
    'アマゴ': 'River form of サツキマス (Red-Spotted Salmon).',
    'サツキマス': 'Sea-run form of アマゴ (Red-Spotted Trout).',
    'アメマス': 'Sea-run form of イワナ (Char).',
    'ヘラブナ': 'The map uses W.Crucian. The float and paste keep White Crucian.',
    'マブナ': 'General term for wild crucian carp.',
    'ライギョ': 'The game lists Northern Snakehead separately under カムルチー.',
    'ヒメマス': 'Landlocked sockeye salmon.',
    'メゴチ': 'This common name can also refer to flatheads. The small, downturned mouth in the Fishing Note favors Dragonet.',
    'アブラハヤ': 'The map and fishery use Minnow.',
    'テナガエビ': 'The River Prawn has a page in the Fishing Note, like the 65 fish.',
    'アユ': 'The same name appears on decoy bait and in Ayu Hamlet.',
}
READ={'ぬし釣り':'Nushi-tsuri','川のぬし釣り2':'Kawa no Nushi Tsuri 2','釣りノート':'Tsuri nōto','釣り方':'Tsurikata','投げづり':'Nagezuri',
'毛バリ':'Kebari','無し':'Nashi','寄せエサ':'Yose-esa','道具':'Dōgu','体力':'Tairyoku','お金':'Okane','円':'En','経験値':'Keikenchi','命令':'Meirei',
'尾 / 匹':'O / hiki','年齢':'Nenrei','釣果':'Chōka','最長':'Saichō','生活':'Seikatsu','利用':'Riyō','順位':'Jun\'i','名前':'Namae','記録':'Kiroku',
'大会':'Taikai','釣り大会':'Tsuri taikai','絵はがき':'Ehagaki','届いた絵はがき':'Todoita ehagaki','記録を消す':'Kiroku o kesu',
'最初から始める':'Saisho kara hajimeru','東 / 西 / 南 / 北':'Higashi / nishi / minami / kita','宿':'Yado','魚':'Sakana','釣':'Tsuri','様':'Sama','才':'Sai',
'渓流':'Keiryū','山上湖':'Sanjōko','清流':'Seiryū','湖':'Mizuumi','下流':'Karyū','河口':'Kakō','ステレオ / モノラル':'Sutereo / monoraru',
'紅ザシ':'Benizashi','ハチの子':'Hachi no ko','小魚':'Kozakana','貝のむきみ':'Kai no mukimi','おとりアユ':'Otori ayu','袖ヒガイ':'Sode higai',
'目印':'Mejirushi','丸型シモリ':'Marugata shimori','流線シモリ':'Ryūsen shimori','玉ウキ':'Tama uki','棒ウキ':'Bō uki','小判型おもり':'Koban-gata omori',
'ナツメ型おもり':'Natsume-gata omori','日の丸弁当':'Hinomaru bentō','釣った魚':'Tsutta sakana','虫メガネ':'Mushi megane','金アミ':'Kana-ami',
'磁石':'Jishaku','牛乳ビン':'Gyūnyū bin','牛乳':'Gyūnyū','富くじ':'Tomikuji','花火':'Hanabi','昆虫':'Konchū','ソフト・赤ガエル':'Sofuto / aka gaeru','ウェット':'Wetto','トップウォータ':'Toppu wōta','月の輪熊':'Tsukinowaguma','大岩魚':'Ō-iwana','作者':'Sakusha',
'イワナの記録':'Iwana no kiroku','ブラックバス大会':'Burakkubasu taikai','アユ釣りの記録':'Ayu-tsuri no kiroku','ヘラブナ大会':'Herabuna taikai',
'ドジョウの記録':'Dojou no kiroku','スズキ大会':'Suzuki taikai','びく 容量10':'Biku yōryō 10','びく 容量20':'Biku yōryō 20','びく 容量30':'Biku yōryō 30'}
READ.update({'両手投げ竿': 'Ryōte nagezao', '洞窟': 'Dōkutsu', '遊': 'Yū'})
rows = []


def add(cat, jp, en, **kw):
    reading = kw.pop('romaji', None) or READ.get(jp) or romaji(jp)
    if not jp or not en or '<K' in jp or '<B7>' in jp:
        raise ValueError((cat, jp, en))
    rows.append(dict(cat=cat, jp=jp, romaji=reading, en=en, **kw))


def sid(cat, i, note=''):
    add(cat, S[i]['jp'].strip(), EN[i].strip(), note=note, src=f'string {i}')


linked = {}
for i, p in enumerate(fish):
    if p not in locations:
        assert i == 66
        continue
    jp = locations[p][1]
    en = Z[jp]
    use = locations[rules.use_address(rom, i)][1]
    linked.setdefault(use, []).append(en)
    cat = 'Other catch' if i > 65 or jp == 'テナガエビ' else 'Fish'
    add(cat, jp, en, map=MSH.get(en, ''), fishery=FSH.get(en, ''),
        sci=SCI.get(jp, ''), note=FNOTE.get(jp, ''))

CATS = {'bait':'Bait', 'hook':'Hooks', 'float':'Floats & sinkers', 'lure':'Lures', 'rod':'Rods',
        'fly':'Flies', 'food':'Food', 'item':'Items', 'animal':'Creatures', 'use':'Fishing Note: uses'}
for group, jp in dict.fromkeys(locations.values()):
    if group != 'fish':
        note = ''
        if group == 'use':
            note = ' · '.join(linked[jp])
            if jp == '無し':
                note = 'No guide page for ' + ', '.join(linked[jp]) + '.'
        if jp == 'つけない':
            note = 'Skip an optional part at the fly shop. The picture reads NONE.'
        if jp == '金アミ':
            note = 'Scoop insects from debris in the shallows. The mesh is wire.'
        if jp == 'シビ':
            note = 'A hook pattern. The label appears on the tackle menu.'
        if jp == '両手投げ竿':
            note = 'The first character is 両, meaning both.'
        add(CATS[group], jp, Z[jp], note=note)

for i, role in enumerate(('Brother (兄)', 'Sister (妹)', 'Father (父)', 'Mother (母)'), 6):
    sid('Characters', i, note='Default name. ' + role + '.')
add('Characters', 'つり太郎', 'FishTaro', romaji='Tsuri Tarō',
    note='Secret name for the brother. Starts with a stocked tackle box.')
add('Characters', '勝洋', EN[424].rstrip('!'), note='Called by name in the scene at Love Cape.')
add('Characters', '好江', EN[425].rstrip('.'), note='Called by name in the scene at Love Cape.')
seen = set()
for i in range(497, 527):
    jp = S[i]['jp'].strip()
    if (jp, EN[i]) not in seen:
        sid('Characters', i, note='Contest name.' if jp != '三平' else 'Taro’s friend and fishing rival.')
        seen.add((jp, EN[i]))
for i in (533, 536, 530):
    sid('Characters', i, note='Postcard sender.')
for i in range(54, 60):
    sid('Places', i, note='Area name on the map and in the Fishing Note.')
add('Places', '洞窟', 'Cave', note='Status window in passages between areas.')
for i in sorted(rules.postcard_regions.IDS):
    add('Places', ' '.join(S[i]['jp'].split()), EN[i].replace('\n', ', '),
        note='Postcard. The district sits beside the postal code, the locality below.', src=f'string {i}')
add('Terms', '遊', 'YOU', note='Original maker’s mark on the delivered postcard. Both inscriptions are preserved.')
T=[('ぬし','River King','The legendary fish sought by each family member.'),
('ぬし釣り','River King fishing','Used in "Kawa no Nushi Tsuri" (title) and dialogue.'),
('川のぬし釣り2','Super Legend of the River King','Title of this patch.'),
('釣りノート','Fishing Note',''),('釣り方','fishing style',''),('ウキづり','Float fishing','Fishing style (Select switches styles in the gear window).'),
('投げづり','Casting','Fishing style.'),('ルアー','Lure','Fishing style and gear.'),('フライ','Fly','Fishing style. Flies themselves are 毛バリ.'),('毛バリ','fly (artificial)',''),
('サオ','Rod','Gear slot; empty slot shows ROD.'),('ウキ','Float','Gear slot; empty slot shows FLOAT.'),('オモリ','Sinker','Gear slot; empty slot shows SINKER.'),
('ハリ','Hook','Gear slot; empty slot shows HOOK.'),('無し','None','The picture for an optional fly part reads NONE.'),('エサ','bait',''),('寄せエサ','chum',''),('びく','creel','The fish basket; menu label "Creel".'),
('道具','tools / gear',''),('体力','HP','Status window.'),('お金','Yen','Status window. Money is shown in yen.'),('円','yen','Currency counter.'),('経験値','EXP','Status window and battle.'),
('命令','Cmd','Battle command window title.'),('尾 / 匹','(fish counter, dropped)','Counters are omitted in English.'),('年齢','Age','Character select.'),
('釣果','Got','Fishing Note column: fish caught.'),('最長','Best','Fishing Note column: longest catch.'),('生活','Info','Fishing Note column: habitat notes.'),
('利用','Uses','Preparation and other uses in the Fishing Note.'),('順位','Rank','Contest records.'),('名前','Name','Contest records.'),('記録','Best / Records','Contest records.'),
('大会','Contest','The game holds three fishing contests.'),('釣り大会','fishing tournament',''),('絵はがき','postcard',''),('届いた絵はがき','Received postcard',''),
('記録を消す','Erase Data','Title menu.'),('はじめる','Start','Title screen sprite now reads START.'),('最初から始める','New Game','Title menu.'),
('ステレオ / モノラル','Stereo / Mono','Sound option item.'),('メイフライ','Mayfly','Fly category.'),('カディス','Caddis','Fly category.'),('ディプテラ','Diptera','Fly category.'),
('ストーンフライ','Stonefly','Fly category.'),('テレストリアル','Terrestrial','Fly category; menu label "Terrestr.".'),('東 / 西 / 南 / 北','East / West / South / North','Compass.'),
('宿','INN','Town plaque.'),('魚','(fish icon)','Fish-shop plaque, now a picture.'),('釣','(hook icon)','Tackle-shop plaque, now a picture.'),('だんご','Dango / (dango icon)','Food sold at tackle shops. Five towns show a skewer of dango on the banner.'),
('様','(honorific dropped)','Postcard address line.'),('才','(age suffix dropped)','Character select.')]
for jp,en,n in T: add('Terms',jp,en,note=n)
for i in range(282, 288): sid('Terms', i, note='Contest or records board title.')
with open(P.out('glossary_rows.json'), 'w', encoding='utf-8') as f:
    json.dump(rows, f, ensure_ascii=False, indent=0)
print(f'{len(rows)} glossary entries')
