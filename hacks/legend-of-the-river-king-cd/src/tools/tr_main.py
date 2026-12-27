# English script, keyed by the Japanese text as dumped (out/script.json).
# Dialogue windows are 24 letters wide (12 kanji cells, 2 letters per cell), 2 lines per page.
# '\n' forces a new line. Control codes: {A0} {B0} {B1} {B2} {B3} {V0}..{V6} {NUM} {ZERO} (one encoded cell each, variable print widths).
# Shared River King glossary: ぬし = the River King, 寄せえ = chum, びく = creel,
# たらい = tub, ぬしえさ = King bait, ぬし針 = King hook, ぬし竿 = King rod, 体力 = HP, 経験値 = EXP,
# 磁石 = compass, めがね = glasses, 洞穴 = cave, 京子 = Kyoko (the hero's little sister).
# Baits: 川虫 = stream bug, ねりえ = paste bait, 赤虫 = bloodworm, さし = maggot, みみず = earthworm.
# Items (menu names): めがね glasses, 磁石 compass, 花火 fireworks, 斧 axe, 鍵 key, たらい tub, ぱん bread,
# もち cake, いも potato, 牛乳 milk, あめ candy, りんご apple.

DIALOGUE = {
# --- intro (main program) ---
"山奥の　せせらぎから　　端を発した流れは　渓谷を下り　しだいに川幅を　　増していく。　　　　　　やがて　ゆるやかになった流れは　数多くの沼や　　湿地帯の間を通って　　　蛇行しながら流れ下る。":
"A mountain stream winds through a gorge, growing wider as it flows past ponds and marshes.",
"一方　川の中では数多くの種類の魚が　元気よく　　泳ぎ回っていた。　　　　なかでも　ぬしと呼ばれている魚は　強すぎて　まだ誰も　釣りあげる事が出来なかった。":
"Many fish live here, but the River King is so strong that no one has ever caught it.",
"そして　村では毎日　平穏な日々が　続いていた。　ところが　ある日のこと　釣り好きの　少年の妹が　突然　高熱を出して倒れてしまいました・・・。":
"The village was quiet. Then a young angler's little sister fell ill with a high fever...",
# old copy of the intro (unused program, sector 4)
"一方　川の中では数多くの種類の魚が　元気よく　　泳ぎ回っていた。　　　　なかでも　ぬしと呼ばれている魚は　強くてまだ誰も釣る事が出来なかった。":
"Many fish live here, but the River King is so strong that no one has ever caught it.",
"ところが　ある日　少年の妹が　急に高熱を出して　寝込んでしまいました。　釣り好きの少年は　　　　心配で　心配で　　　　　たまりませんでした。":
"Then one day a boy's little sister fell ill with a high fever. The boy, who loved to fish, was worried sick.",

# --- field messages ---
"今は　釣りをしていない。": "You aren't fishing now.",
"何も　見つからない。": "Found nothing.",
"針が無いので　エサを　　つけられない。": "You need a hook first.",
"ハリが無いので　エサを　つけられない。": "You need a hook first.",
"ハリがないので　エサを　つけられない。": "You need a hook first.",
"たらいを　水に浮かべた。": "You launched the tub.",
"川虫を　[A0:A0]匹見つけた。": "Stream bugs found: {A0}",
"ねりえを　[A0:A0]コ見つけた。": "Paste bait found: {A0}",
"赤虫を　[A0:A0]匹見つけた。": "Bloodworms found: {A0}",
"さしを　[A0:A0]匹見つけた。": "Maggots found: {A0}",
"みみずを　[A0:A0]匹見つけた。": "Earthworms found: {A0}",
"寄せえを　まかなくても　釣れる。": "No need for chum here.",
"ハリをつけた。": "Hook attached.",
"ハリはついている。": "Hook already on.",
"ハリは　残っていない。": "No hooks left.",
"寄せえを　まいた。　　　魚が　集まって来た。": "You scattered chum.\nThe fish are coming!",
"寄せえは　残っていない。": "No chum left.",
"ここでは　使えない。": "Can't use that here.",
"今は　使えない。": "Not right now.",
"たらいは　今使っている。": "You're in the tub now.",
"磁石の針が　右を指した。": "The needle points right.",
"磁石の針が　左を指した。": "The needle points left.",
"磁石の針が　上を指した。": "The needle points up.",
"磁石の針が　下を指した。": "The needle points down.",
"針が　動かなくなった。": "The needle won't move.",
"エサを　ぬしえさにした。": "Switched to King bait.",
"リール竿が　入っていた。": "Inside was a reel rod!",
"ぬしえさは　ついている。": "King bait is already on.",
"ぬしえさは　ない。": "No King bait.",
"何も　入っていなかった。": "There was nothing in it.",
"何も　入っていない。": "It's empty.",
"りんごが　入っていた。": "Inside was an apple!",
"タヌキが　驚いて　姿を　見せた。": "The tanuki jumped out!",
"斧で　扉を壊した。": "Gate chopped down!",
"俺の大好きな　りんごを　ありがとう　ブーブー。　流れの速い　うずの中に　きっといると思う　ブー。":
"My favorite! Thanks for\nthe apple! Oink, oink!\nTry the whirlpool in\nthe rapids. Oink!",
"ぬしばりを　つけた。": "Tied on a King hook.",
"ぬしばりは　ついている。": "King hook is already on.",
"ぬしばりは残っていない。": "No King hooks left.",
"[B1:B1]が　現れた！": "{B1} appears!",
"食べ物は　残っていない。": "You have no food left.",
"道具はまだ持っていない。": "You've got no items yet.",
"どうする？": "Action?",
"宝箱に　ぶつかった。": "Bumped into a chest!",
"いらっしゃいませ！": "Welcome!",
"どれに　しましょうか？": "What would you like?",
"この度は　ありがとう　　ございました。": "Thank you very much!",
"うーん　うーん。": "Ugh... ugh...",
"お泊まりには　お金を　　[B0:B0]０円　いただきますが　よろしいですか？":
"A night costs {B0}{ZERO} yen.\nWould you like to stay?",
"よくやったね！　　　　　おめでとう。": "Well done!\nCongrats!",
"お金が　足らないけれど": "You're short of money.",
"体力は　最大体力まで　　回復してらっしゃいます。": "You're already at\nfull HP.",
"この井戸の中に　カジカを入れとったが　いなくなってしもうてのう！　　　　お願いじゃが　釣ってきてもらえんじゃろうか？":
"I kept a sculpin in this well, but it's gone! Would you be a dear and catch me another one?",
"おおっ！　カジカじゃな。よく　やったぞ。　　　　いい事を　教えてやろう。洞穴の中に入ったら　磁石の指す方向へ進みなされ。":
"A sculpin! Well done!\nHere's a tip for you.\nIn caves, follow the\nneedle on your compass.",
"あんたのおかげで　毎日　カジカの姿を見られるよ。": "Thanks to you I can see\nmy sculpin every day.",
"村の中や　家の中を　　　めがねかけて　探し回ればエサなんか　いくらでも　めっかるぞ。":
"Use your glasses around\ntown and inside houses.\nYou'll find bait\neverywhere!",
"あんたの妹さんの　病気が一日も早く　良くなりますように　こうして　毎日　祈っているんじゃよ。　　ところで　わしのめがねを差しあげよう。":
"Every day I pray for\nyour sister to get well.\nHere, I'd like you to\nhave my glasses.",
"魚が　釣れなくなったら　宿に　泊まってみてね。　また　すぐに釣れだすよ。":
"If the fish stop biting,\nstay at the inn. They'll\nbite again soon.",
"あー忙しか　忙しか。　　魚が　釣れない時には　　寄せえを　まかなきゃあ　ダメじゃろうが！　　　　それから　魚の集まる　　ポイントを　見つけろよ。エサも　よく選ぶんだぞ。":
"Busy, busy! No bites?\nTry scattering chum!\nFind a spot where the\nfish gather, and pick\nyour bait with care.",
"確かに　記憶しました。": "Saved successfully.",
"記憶に失敗しました。": "Save failed.",
"京子が　急に熱を出して。ごらんのとおりだよ。　　うちの村の　やぶ医者は　どこに　いるのかしらね？早く見つけて来て頂だい。":
"Kyoko's burning up!\nWhere's that quack of a\nvillage doctor? Hurry!\nGo find him!",
"何を　ぼんやりしてるの！早く探さないと大変だよ。": "Don't just stand there!\nGo find him, quick!",
"ご苦労だったね。": "Thank you, dear.",
"ウキが　ピクピク動いてもエサが合ってないと　魚は絶対に食べないからね。":
"The float may bob, but\nfish won't bite if you\nuse the wrong bait.",
"私が　この村の医者だが。何っ！　京子ちゃんが口をパクパクして倒れたんか？ウーン・・・。　そうだっこの病気を直すには今すぐ川のぬしを　釣って来て　食べさせてやらねばっ。":
"I'm the village doctor.\nWhat? Kyoko collapsed,\ngasping for air?\nHmm... I've got it!\nCatch the River King and\nfeed it to her, quick!",
"洞穴は　村への近道だからじょうずに　利用してね。": "Use the caves as\nshortcuts to villages!",
"洞穴に入ったら　めがねをかけてみろや。　ええことあるぞー。": "Try wearing your glasses in a cave. You'll see!",
"ほらみてみな　おばばでもこんなに　釣れるがや。": "Look! Even an old gal\nlike me caught lots!",
"カラスに　魚を盗られないように　注意してね。": "Don't let the crows\nsteal your fish!",
"じゃまするなっ！": "Out of my way!",
"ナムアミダブツ！": "Namu Amida Butsu",
"散らかさないでーっ！": "Don't make a mess!",
"りっぱな　リール竿を　　お持ちですなあ。": "Now that's a fine\nreel rod!",
"宝箱を見つけてないんか？立派な竿が　入っとるぞ。": "Found the treasure yet?\nIt holds a fine rod.",
"立派な　ぬし竿ですなあ。": "That's a fine King rod!",
"何っ！　大きな魚を探しているって？　そりゃあ　　ハクレンや　コクレンが　でかいね。":
"After big fish? Try\nsilver carp or bighead\ncarp. Both get huge!",
"川のぬしを釣りたけりゃあ河口の村で　ぬしばりを　手に入れるんだなっ。":
"After the River King?\nGet a King hook in the\nvillage by the bay.",
"ほら　ほらっ　ムギツクが入れぐいだぞっ！": "Striped shiners are\nbiting like mad!",
"カエルは　ぬしのエサに　なるからたくさん釣れよ。": "Frogs make King bait!\nCatch lots of them!",
"たらい作りの　じいとは　わしのことじゃ！　　　　じつは　メダカの魚拓を　作りたいが　釣って来て　もらえんじゃろうか？":
"I'm the old tub maker!\nI'd love to make an ink\nprint of a ricefish.\nCould you catch me one?",
"おうっ！　やりおったな。わしにも釣れんかった魚をとうとう　釣りあげたか！わしが　たんねんに作ったたらいじゃが持っていけ。":
"You did it! Even I\ncouldn't catch one!\nTake this tub. I made it\nwith my own two hands.",
"たらいに　乗っているか！": "Riding in a tub, eh!",
"ハリヨを　釣ったことが　あるかい？　釣って来たら名人と　言ってやるぜっ！":
"Bring me a threespine stickleback and I'll call you a master!",
"やったじゃないかっ！　　わしの畑でとれた芋だけど持っていっていいよ。":
"Well done! Have some\npotatoes from my field.",
"いよっ！ハリヨ釣り名人。": "Hey, threespine master!",
"最近は　わたしの姿も　　少なくなりました。": "There are fewer of us\nthese days.",
"背の高い　草の中に入ると釣りが　出来ませんぜっ。": "You can't fish in\nthe tall grass.",
"あんた　カエルがぬしえさになるちゅうことを　まだ知らんのか？　もっと　　釣らなきゃあ！　":
"Don't you know frogs\nmake good King bait?\nGo catch some more!",
"ほうっ。カエルをいっぱい釣ったじゃないかっ！": "Oho! Just look at all\nthose frogs!",
"洞穴の前に　変な木を　　見ませんでした？　時々　タヌキが　化けてるから　せんこう花火で　驚かして見たら　おもしろいよっ。":
"That odd tree by the\ncave might be a tanuki\nin disguise. Set off\nsome fireworks and see!",
"ハリヨは　もっと上の方で見かけたけどなあ！": "I saw threespines\nfarther upstream!",
"たらいを　こぐ時にゃ用心せいよ。　体力をいっぱい使うからなっ。":
"Careful! Paddling a tub\nuses a lot of HP.",
"ポンポコリンのポンッ！": "Pom-pokorin-pom!",
"ぼちぼち　休もうかなっ。": "Time for a rest, maybe.",
"草むしりしてるんです。": "I'm pulling weeds.",
"あーん　腰が痛いよーっ。": "Oww, my aching back!",
"田植えを手伝って下さい。": "Help me plant the rice!",
"カメ釣り名人とは俺様よ。カメの経験値は　とびきり高いからな。　ウッヒヒ！":
"I'm the turtle master! Turtles give heaps of EXP. Hee hee!",
"ずっと下の方で行き止まりになると思うけどその時は斧で　扉をこわしてね。":
"There's a dead end far downstream. Use an axe to break the gate.",
"牛のむれの中に　ブタを　見なかったかい？　　　　そのブタが　川のぬしの　居場所を知っているらしいんだが・・。":
"Seen a pig among the\ncows? They say he knows\nwhere the River King\nis hiding...",
"ブヒーッ　ブヒーッ。　　何だっ！　手ぶらかっ。　俺の好物を　持ってこい。":
"Oink! Oink! You came empty-handed? Bring me my favorite food!",
"この扉は　斧でこわれる。": "An axe can break this.",
"気持ちがいーよーっ。": "Feels so good!",
"ポチには話しかけないで。今　腹をすかしているの。": "Don't talk to Pochi.\nHe's hungry right now.",
"ウーッ　ワンッ！": "Grrr! Woof!",
"ごちそうさんでしたっ！": "That was delicious!",
"ゴロ　ゴロ　ニャーン。": "Purr purr... meow.",
"あんたの竿じゃあ　ぬしに逃げられちゃうねぇ。　　釣り具屋さんで　売ってるよ。":
"You need a better rod\nto land the River King.\nTry the tackle shop.",
"いい竿　持ってるねぇ！": "That's a nice rod!",
"頑張れよーっ！": "Go for it!",
"チクショー！　１ｍもあるソウギョに逃げられたっ。": "A meter-long grass carp\ngot away! Darn it!",
"わたしの　かわいい子ブタさん。　どこに行って　　しまったの？　とっても　りんごが　好きだったの。":
"Where did my little\npiggy go? He loved\napples so much...",
"村にいる　犬と猫は　僕が飼っているんです。": "The dog and cat in the\nvillage are mine.",
"ここでは　釣れない。": "Can't fish here.",
"寄せえを　まかないと　　釣れない。": "You need chum here.",
"全部で[V3:C3]円になるけど売ってくれるかい？": "{V3} yen. Deal?",
"ありがとうございました。": "Thank you very much!",
"お金が　足らないけれど。": "You're short of money.",
"それは　残念ですね。": "That's too bad.",
"このびくは　今持っているじゃないですか！": "You already have\nthat creel!",
"このびくは　今持っているのよりも　小さいですよ。": "That creel is smaller\nthan yours.",
"これ以上　持つことは　　出来ません。": "You can't carry more.",
"磁石は持っているはずだ！": "You have a compass!",
"鍵は持っているはずだ！": "You've got a key!",
"花火は持っているはずだ！": "You have fireworks!",
"斧は持っているはずだ！": "You've got an axe!",
"釣れているじゃないか！びくの中の　魚一匹につき大きさ別に　お金を払うと":
"Nice catch! I pay for\neach fish in your creel\nbased on its size.",
"釣れているじゃないか！びくの中の　魚ー匹につき大きさ別に　お金を払うと":
"Nice catch! I pay for\neach fish in your creel\nbased on its size.",
"魚が　びくに入っていないようですけれど！": "Your creel is empty!",
"それは　残念だなあ！": "Too bad!",
"針はそれ以上持てません。": "Can't carry more hooks.",
"寄せえは　それ以上　　　持てません。": "No room for more chum.",
"ぬし針は　それ以上　　　持てません。": "No room for King hooks.",
"ぬし竿は　持っている。": "You have the King rod.",
"お金がないのか！　　　　しょうがねえなあ！": "No money, huh?\nOh, all right!",
"１本だけだぞ！　　　　　大事に使えよ。": "Only one! Take good\ncare of it.",
"びくの中に　魚が残って　いると　パスワードを　　お伝えできません。":
"Empty your creel before\nI give you a password.",
"ほかに　ございませんか？": "Anything else?",
"びくが　いっぱいに　　　なっている。": "Your creel is full.",
"エサが　ついていない。": "You need bait.",
"ハリが　ついていない。": "You need a hook.",
"かわされて　しまった。": "It dodged!",
"エサを　ミミズにした。": "Using earthworms.",
"エサを　サシにした。": "Using maggots.",
"エサを　アカムシにした。": "Using bloodworms.",
"エサを　ねりえにした。": "Using paste bait.",
"エサを　カワムシにした。": "Using stream bugs.",
"これ以上　食べきれない。": "You can't eat any more.",
"ミミズは　ない。": "No earthworms.",
"サシは　ない。": "No maggots.",
"アカムシは　ない。": "No bloodworms.",
"ねりえは　ない。": "No paste bait.",
"カワムシは　ない。": "No stream bugs.",
"　　力一杯ぶんなぐった！": "You hit it hard!",
"　　力ー杯ぶんなぐった！": "You hit it hard!",
"体力が　[V0:C0]回復した。": "{V0} HP restored.",
"　　必死に　逃げた！": "You ran for it!",
"[B1:B1]の反撃！": "{B1} counters!",
"[B1:B1]の攻撃！": "{B1} lunges!",
"[B1:B1]を　倒した。": "{B1} is beaten.",
"体力が　全部　回復した。": "HP fully restored.",
"[B1:B1]に　捕まった。": "{B1} has you!",
"[B1:B1]は　追って来なかった。": "{B1} stayed put.",
"[B1:B1]に　やられてしまった。": "{B1} beat you...",
"ミミズは　ついている。": "Earthworms already on.",
"サシは　ついている。": "Maggots already on.",
"アカムシは　ついている。": "Bloodworms already on.",
"ねりえは　ついている。": "Paste bait already on.",
"カワムシは　ついている。": "Stream bugs already on.",
"寄せえを１つ持っていた。": "It was carrying chum.",
"はりを１本　持っていた。": "It was carrying a hook.",
"ぱんを　食べた。": "Ate some bread.",
"もちを　食べた。": "Ate a rice cake.",
"いもを　食べた。": "Ate a potato.",
"牛乳を　飲んだ。": "Drank some milk.",
"あめを　食べた。": "Ate some candy.",
"最大体力まで　　　　　　あと　[V5:C5]です。": "{V5} HP below max.",
"魚を　１匹　盗まれた。": "A fish was stolen!",
"[V1:C1]ポイントの　ダメージを受けた。": "{V1} damage taken.",
"[V2:C2]ポイントの　ダメージを与えた。": "You dealt {V2} damage.",
"新しい力が　身についた。": "You grew stronger!",
"最大体力が　一つふえて　[B2:B2]になった。": "Max HP rose by one!\nNow {B2} HP.",
"経験値　[B3:B3]　獲得。": "{B3} EXP gained.",
"力を　使い果たした。": "You're worn out.",
"ハリが　取れてしまった。": "The hook came off.",
"ハリが盗られてしまった。": "It stole your hook!",
"魚が　いなくなった。": "The fish are gone.",
"びくが　いっぱいに　　　なってしまった。": "Your creel is now full.",
"大きさは　[NUM:F0]Ｃｍ。": "Landed! {NUM} cm.",
"やったーっ！　ついに　　川のぬしを　釣り上げた。大きさは　２ｍ。　　　　さあ！　すぐに家へ帰って病気で寝ている妹にぬしを食べさせてあげて下さい。":
"You did it! You landed\nthe River King!\nIt's two meters long!\nHurry home and feed it\nto your little sister\nso she can get well!",
"どうぞ　ごゆっくり。": "Enjoy your stay.",
# fish caught / lost: the fish name is printed before these
"０１２３４５６７８９に　逃げられた。": None,   # digit table + "...got away"; handled in FIXED
"を　釣りあげた。": " landed!",
"を　逃がした。": " escaped.",
# --- ending ---
"川のぬしから　作った薬を妹に　飲ませてあげた。　": "Kyoko drank the medicine\nmade from the King.",
"すると　すぐに妹は元気になり　立ち上がりました。": "At once, she felt better\nand sprang out of bed!",
"　　　バンザーイ。　　　": "        Hooray!",
"村人の間から　よろこびの歓声がわき上がりました。　　　　　　　　　　　　": "The whole village\nerupted in cheers!",
"　　　　おわり　　　　　": "        THE END",
}

# Strings placed by offset (copy 1 data offset: (slot bytes incl. terminator, text)).
# Backup memory messages (sector 34): two fixed 22-character lines per message
for _jp, _en in (('データがありません。　', 'No saved game found.'),
                 ('　' * 11, ''),
                 ('データが正常に読み　　', 'The saved data could'),
                 ('込めませんでした。　　', 'not be loaded.'),
                 ('全体を初期化して　　　', 'Please format the'),
                 ('下さい。　　　　　　　', 'backup memory.'),
                 ('バックアップメモリーが', 'Not enough free space'),
                 ('足りません。　　　　　', 'in backup memory.')):
    DIALOGUE[_jp] = _en.ljust(22)

FIXED = {
    0x036DB9: (26, ""),            # separately called blank line before and after THE END
    0x01F852: (18, " got away."),   # after the digit table ０-９ at $C83E: "[fish] got away."
    0x0035A0: (18, " got away."),   # same, unused old program
}

# Animals for {B1} (resident table: offsets at $C886, names at $C89F). Odd-length names get a leading space
# so the cell after the name always starts with the message's own space. The engine now measures each suffix before choosing a line.
ANIMALS = ["Field Mouse", "Hare", "Mole", "Mountain Bat", "Owl", "Marten", "Crow", "Fox", "Flying Squirrel", "Tanuki", "Weasel",
           "Eagle", "Rat Snake", "Striped Snake", "Serow", "Viper", "Deer", "Macaque", "Wildcat", "Badger", "Boar",
           "Brown Bear", "Scorpion", "Moon Bear", "Venomous Spider"]
