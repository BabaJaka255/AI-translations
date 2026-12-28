# Historical draft. Edit user_edits.py or use script_io.py for the current translation.
# JP (as decoded by knt2lib) -> EN for name zones (fish, bait, hook, float, lure, rod, fly, food, item, animal)
Z={
# fish
'イワナ':'Iwana Char','アメマス':'Amemasu','ヤマメ':'Yamame','アマゴ':'Amago','カジカ':'Sculpin','ニジマス':'Rainbow','ヒメマス':'Kokanee',
'ブラウントラウト':'Brown Trout','カワマス':'Brook Trout','ワカサギ':'Pond Smelt','ブラックバス':'Black Bass','ウグイ':'Dace','コイ':'Carp','ドンコ':'Dark Sleeper',
'オイカワ':'Pale Chub','モツゴ':'Topmouth','イトモロコ':'Itomoroko','ギギ':'Gigi Catfish','サクラマス':'Masu Salmon','コクレン':'Bighead Carp','ハクレン':'Silver Carp',
'ムギツク':'Mugitsuku','ホンモロコ':'Honmoroko','ヤマノカミ':'Yamanokami','ドジョウ':'Loach','タモロコ':'Tamoroko','カワムツ':'Dark Chub','キンブナ':'Gold Crucian',
'マブナ':'Crucian Carp','アカザ':'Akaza','メダカ':'Medaka','ブルーギル':'Bluegill','オヤニラミ':'Oyanirami','ハリヨ':'Hariyo','トミヨ':'Tomiyo','ライギョ':'Snakehead',
'ヘラブナ':'Hera Carp','ナマズ':'Catfish','サヨリ':'Halfbeak','ハス':'Hasu','ワタカ':'Wataka','カマツカ':'Kamatsuka','ツチフキ':'Tsuchifuki','シマドジョウ':'Spined Loach',
'カムルチー':'Kamuruchi','ヒガイ':'Higai','ソウギョ':'Grass Carp','アオウオ':'Black Carp','ニゴイ':'Nigoi','メゴチ':'Flathead','マルタ':'Maruta','ハゼ':'Goby','ボラ':'Mullet',
'スズキ':'Sea Bass','アカメ':'Akame','アユ':'Ayu','タナゴ':'Bitterling','ウナギ':'Eel','オオウナギ':'Big Eel','アブラハヤ':'Minnow','クロダイ':'Black Porgy',
'ヌマガレイ':'Flounder','クサフグ':'Puffer Fish','トウギョ':'Paradise','テナガエビ':'River Prawn','サツキマス':'Satsukimasu','イモリ':'Newt','カエル':'Frog',
'ザリガニ':'Crayfish','カメ':'Turtle','スッポン':'Softshell','カニ':'Crab',
# cooking notes
'唐揚げ・塩焼き':'Fried, salt-grilled','バター焼き・でんがく':'Butter-fried, dengaku','塩焼き・ムニエル':'Salt-grilled, meuniere','つくだ煮・みそ汁絶品':'Tsukudani, miso soup',
'塩焼き・まずい':'Grilled; tastes poor','刺身・塩焼き・フライ':'Sashimi, grilled, fried','バター焼き・ブドウ酒煮':'Butter-fried, wine stew','塩焼き・フライ':'Salt-grilled, fried',
'フライ・天ぷら美味':'Fried, tempura; tasty','スポーツ用':'For sport','塩焼き・甘露煮':'Grilled, sweet simmered','コイこく・あらい':'Carp soup, arai',
'唐揚げ・甘煮つけ美味':'Fried, simmered; tasty','白焼き・産卵期まずい':'Grilled; bad spawning','トリの餌・つくだに':'Bird feed, tsukudani','塩焼き・あまからく煮る':'Grilled, sweet-salty',
'煮つけ・天ぷら':'Simmered, tempura','ますすし・ムニエル':'Masu sushi, meuniere','ハクレンよりも美味':'Tastier than silver','清蒸・塩焼き美味':'Steamed, grilled; tasty',
'つけやき・淡白':'Tsukeyaki, paste','美味らしい':'Said to be tasty','みそ汁・柳川美味':'Miso soup, Yanagawa','ホンモロコの代用魚':'Honmoroko substitute','唐揚げ・白焼き':'Fried, plain-grilled',
'煮びたし・甘露煮':'Nibitashi, sweet simmer','食べない':'Not eaten','理科の実験材料':'Science experiments','スポーツ用・ムニエル':'Sport; meuniere','鑑賞用':'For viewing',
'あらい美味':'Arai; tasty','釣り堀・刺身':'Fishing pond, sashimi','みそ煮・蒲焼き':'Miso stew, kabayaki','吸物・酢のもの':'Soup, vinegared dishes','塩焼き・なれずし':'Grilled, narezushi',
'なれずし':'Narezushi','素焼きにして酢醤油':'Grilled, vinegar soy','白焼き美味':'Plain-grilled; tasty','胸びれのつけねの肉が美味':'Tasty meat at fin base','清蒸・塩焼き':'Steamed, grilled',
'あらい・天ぷら':'Arai, tempura','美味、天ぷら':'Tasty; tempura','冬場、あらいにして食べる':'Eat as arai in winter','天ぷら美味':'Tempura; tasty','刺身・カラスミ絶品':'Sashimi, bottarga',
'あらい・塩焼き':'Arai, grilled','卵巣美味':'Tasty roe','塩焼き・素焼きにタデ酢':'Grilled, tade vinegar','すずめ焼きの代用':'Suzumeyaki substitute','蒲焼き・白焼き':'Kabayaki, plain-grilled',
'強壮剤':'Tonic','唐揚げ・天ぷら':'Fried, tempura','塩焼き・あらい':'Grilled, arai','ムニエル・刺身':'Meuniere, sashimi','毒がある':'Poisonous','鬼ガラ焼き・唐揚げ':'Shell-grilled, fried',
'うまい 刺身・天ぷら':'Tasty sashimi, tempura','無し':'None',
# bait
'サシ':'Maggots','紅ザシ':'Red Maggots','昆虫':'Insects','アカムシ':'Bloodworm','ゴカイ':'Lugworm','カワムシ':'Stream Bug','トビケラ':'Caddis','イクラ':'Salmon Roe',
'ドバミミズ':'Nightcrawler','ブドウムシ':'Grape Grub','ハチの子':'Wasp Larvae','ネリエ':'Paste Bait','ヘラネリ':'Hera Paste','コイネリ':'Carp Paste','おかゆネリ':'Rice Paste',
'イモ':'Potato','小魚':'Small Fish','エビ':'Shrimp','貝のむきみ':'Shellfish','おとりアユ':'Decoy Ayu',
# hook
'シビ':'Shibi','ウナギバリ':'Eel Hook','せいごバリ':'Seigo Hook','コイバリ':'Carp Hook','ヘラスレ':'Hera Hook','ハリ':'Hook','袖ヒガイ':'Higai Hook','ハヤ・ヤマベ':'Dace/Yamabe',
'マスバリ':'Trout Hook','ハナカン':'Nose Ring','タナゴバリ':'Tanago Hook','イワナバリ':'Iwana Hook','ヤマメバリ':'Yamame Hook',
# float / sinker
'ヘラウキ':'Hera Float','丸型シモリ':'Round Shimori','流線シモリ':'Slim Shimori','玉ウキ':'Ball Float','棒ウキ':'Stick Float','どんぐりウキ':'Acorn Float','トウガラシウキ':'Chili Float',
'目印':'Marker','小判型おもり':'Oval Sinker','ナツメ型おもり':'Date Sinker',
# lures
'シャローライナー':'Shallow Liner','シンキングバイブ':'Sinking Vibe','トップウォータ':'Topwater','スピナーベイト':'Spinnerbait','ディープ':'Deep','シンキング':'Sinking',
'ソフト・カエル':'Soft Frog','ソフト・赤ガエル':'Soft Red Frog','ソフト・ネズミ':'Soft Mouse','ソフト・ワーム':'Soft Worm','ソフト・クロー':'Soft Craw','ジグ':'Jig','スプーン':'Spoon','スピナー':'Spinner',
# rods
'タナゴ竿10本継2m':'Tanago Rod 10pc 2m','渓流カーボン竿6m':'Stream Carbon Rod 6m','ヤマベ竿6本継3.9m':'Yamabe Rod 6pc 3.9m','清流カーボン竿5.3m':'Creek Carbon Rod 5.3m',
'ヤマメ竿8本継4.5m':'Yamame Rod 8pc 4.5m','マブナ竿9本継3.3m':'Crucian Rod 9pc 3.3m','アユ竿6本継7m':'Ayu Rod 6pc 7m','コイ竿8本継5m':'Carp Rod 8pc 5m','ヘラ竿3本継3m':'Hera Rod 3pc 3m',
'ルアーロッド小':'Lure Rod S','ルアーロッド中':'Lure Rod M','ルアーロッド大':'Lure Rod L','大物用ルアーロッド':'Big-Game Lure Rod','投げ竿小':'Casting Rod S','投げ竿中':'Casting Rod M',
'両手投げ竿':'Shore Casting Rod','フライロッド小':'Fly Rod S','フライロッド中':'Fly Rod M','フライロッド大':'Fly Rod L','アユ竿カーボン10m':'Carbon Ayu Rod 10m','ヘラ竿カーボン6.5m':'Carbon Hera Rod 6.5m',
# flies
'ウェット':'Wet','ドライ':'Dry','ケース':'Case','リーチ':'Leech','アント':'Ant','ビートル':'Beetle','ワーム':'Worm','ホッパー':'Hopper','スパイダー':'Spider','つけない':'None',
# food
'ミカン':'Mandarin','おむすび':'Rice Ball','だんご':'Dumpling','バナナ':'Banana','ブドウ':'Grapes','日の丸弁当':'Hinomaru Bento','ダイコン':'Radish','釣った魚':'Caught Fish','きのこ':'Mushroom',
# items
'タライ':'Washtub','カヌー':'Canoe','虫メガネ':'Magnifier','金アミ':'Gold Net','釣りノート':'Fishing Note','届いた絵はがき':'Received Postcard','絵はがき':'Postcard','寄せエサ':'Chum',
'びく 容量10':'Creel (10)','びく 容量20':'Creel (20)','びく 容量30':'Creel (30)','磁石':'Compass','牛乳ビン':'Milk Bottle','牛乳':'Milk','富くじ':'Lottery Ticket','ロウソク':'Candle',
'ステレオ':'Stereo','モノラル':'Mono','あぶらあげ':'Fried Tofu','花火':'Fireworks','カギ':'Key',
# animals
'ももんが':'Flying Squirrel','やまこうもり':'Mt. Bat','あおだいしょう':'Rat Snake','かもしか':'Serow','むかで':'Centipede','ふくろう':'Owl','おこじょ':'Stoat','いのしし':'Boar',
'やまねこ':'Wildcat','もぐら':'Mole','てん':'Marten','からす':'Crow','やまざる':'Macaque','ひぐま':'Brown Bear','わし':'Eagle','きつね':'Fox','まむし':'Viper','たぬき':'Tanuki',
'のうさぎ':'Hare','いたち':'Weasel','あなぐま':'Badger','どくぐも':'Spider','あかねずみ':'Field Mouse','すずめばち':'Hornet','おおじか':'Deer','しまへび':'Snake','はやぶさ':'Falcon',
'つきのわぐま':'Moon Bear','りす':'Squirrel','さそり':'Scorpion',
'ミミズ':'Earthworm',
}

# --- v0.7 localization pass: English common names (romaji only where no English name exists)
Z.update({
'イワナ':'Char','アメマス':'Sea-run Char','ヤマメ':'Masu Trout','アマゴ':'Redspot Trout','サツキマス':'Redspot Salmon',
'サクラマス':'Masu Salmon','ニジマス':'Rainbow Trout','ヌマガレイ':'Starry Flounder','クサフグ':'Grass Puffer',
'トウギョ':'Paradise Fish','オオウナギ':'Giant Eel','ヘラブナ':'White Crucian','アユ':'Sweetfish','メダカ':'Ricefish',
'オヤニラミ':'Aucha Perch','ハリヨ':'Stickleback','トミヨ':'Ninespine','カムルチー':'Amur Snakehead','ハス':'Three-lips',
'カマツカ':'Pike Gudgeon','ツチフキ':'False Gudgeon','ニゴイ':'Barbel Steed','マルタ':'Pacific Redfin','アカメ':'Japanese Lates',
'ホンモロコ':'Biwa Gudgeon','アカザ':'Torrent Catfish','ヤマノカミ':'Rough Sculpin','ギギ':'Bagrid Catfish','モツゴ':'Stone Moroko',
'スッポン':'Softshell Turtle',
'ホンモロコの代用魚':'Biwa Gudgeon substitute','ハクレンよりも美味':'Better than Silver Carp',
'ヘラネリ':'W.Crucian Paste','おとりアユ':'Decoy Sweetfish','ヘラスレ':'W.Crucian Hook','ハヤ・ヤマベ':'Dace/Chub Hook',
'タナゴバリ':'Bitterling Hook','イワナバリ':'Char Hook','ヤマメバリ':'Masu Hook','ヘラウキ':'W.Crucian Float',
'タナゴ竿10本継2m':'Bitterling Rod 10pc 2m','ヤマベ竿6本継3.9m':'Chub Rod 6pc 3.9m','ヤマメ竿8本継4.5m':'Masu Rod 8pc 4.5m',
'アユ竿6本継7m':'Sweetfish Rod 6pc 7m','ヘラ竿3本継3m':'W.Crucian Rod 3pc 3m','アユ竿カーボン10m':'Sweetfish Carbon 10m',
'ヘラ竿カーボン6.5m':'W.Crucian Carbon 6.5m',
})

Z.update({'せいごバリ':'Seabass Hook'})
