# Menu labels drawn from window templates (tools/templates.py). Each kanji cell is 2 tiles = 2 letters,
# so an English label has exactly the template's width in tiles (n); '_' cells in the key are blank tiles.
# The menu font packs longer labels into fixed-width strips.
LABELS = {
    '命令': 'Menu',
    'えさ_弁当': 'Bait Food',
    '釣具_びく': 'Gear Creel',
    '道具': 'Items',
    'はい': 'Yes',
    'いいえ': 'No',
    '体力': 'HP',
    'お金': 'Yen',
    '経験': 'EXP',
    '渓流': 'Glen', '上流': 'High', '中流': 'Mid', '下流': 'Low', '河口': 'Bay',
    '川__虫': 'Stream Bug', 'ねりえ': 'Paste Bait', '赤__虫': 'Bloodworm', 'さ__し': 'Maggot', 'みみず': 'Earthworm',
    '針': 'Hook', '寄せえ': 'Chum', 'ぬし針': 'King Hook', 'ぬしえ': 'King Bait',
    '容量': 'Size',
    'びく': 'Creel', '磁__石': 'Compass', 'ぱ__ん': 'Bread', '鍵': 'Key', 'も__ち': 'Rice Cake', '花__火': 'Fireworks',
    'い__も': 'Potato', '斧': 'Axe', '牛__乳': 'Milk', 'ぬし竿': 'King Rod', 'あ__め': 'Candy',
    '竹__竿': 'Bamboo Rod', 'リール竿': 'Reel Rod',
    'ぱん': 'Bread', 'もち': 'Cake', 'いも': 'Potato', '牛乳': 'Milk', 'あめ': 'Candy',
    'めがね': 'Glasses', '磁石': 'Compass', 'たらい': 'Tub', '花火': 'Fireworks', 'リんご': 'Apple',
    # battle menu: glyph slots 56-63 are reloaded in battle with 戦う弁当する逃げ
    '花__が': 'Fight', 'ね__斧': 'Eat', 'ね斧たら': 'Eat', '竹ルら': 'Run',
}
