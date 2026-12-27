# Legend of the River King · Famicom glossary

The English forms below are the ones used in v1.1. Compare the
[series glossary](../../../docs/river-king/README.md) and its
[English reference tables](../../../docs/river-king/readings.tsv).
All 59 catch and 22 battle names match the shared preferences, ignoring
capitalization. Some names have no licensed English counterpart.

Use title case for menu entries and enemy names. Use sentence case for
ordinary catches in dialogue. **River King** is a title. The game uses
yen, centimetres for catches and metres for line distance.

Menu cells are eight pixels wide. The command grid allows four tiles per
entry, bait and gear allow six, and the shop and food lists allow nine.
A few narrow words span multiple tiles so the menus and dialogue can
use the same vocabulary. See [menu labels](../src/tools/knt_windows.py)
and the [compact font](../src/tools/knt_menu_font.py).

## Terms
| Japanese | Reading | English | Kind | Notes |
|---|---|---|---|---|
| 川のぬし釣り | Kawa no Nushi Tsuri | Legend of the River King | title | English logo by the project lead |
| ぬし | nushi | River King | term | series |
| 体力 | tairyoku | HP | stat | series |
| お金 / 円 | okane / en | Yen | stat | series |
| 経験値 | keikenchi | EXP | stat | series |
| びく | biku | Creel | item | Same word in the command, list heading, shop and dialogue |
| めいれい | meirei | Command | window title | |
| エサ / たべる / つりぐ / びく / はなす / どうぐ | | Bait / Eat / Gear / Creel / Talk / Item | commands | Four tiles per entry |
| きょり / ひきよせる / にがす | | Dist / Reel / Let Go | fishing window | Six tiles per action. Distance in metres. |
| たたかう / たべる / にげる | | Fight / Eat / Run | battle window | |
| はい / いいえ | | Yes / No | | |
| しょくりょう | | Food | window title | the item window has the title "Items" |
| ようりょう | | Creel (capacity) | window title | 0–10 cm, 11–20 cm, 21–30 cm, 31–50 cm, 51 cm and over |
| つりようひん | | Shop | window title | name on one row, price below it |
| さかな (fish buyer) | | Fish | window title | ≤10cm ¥10 … 51cm+ ¥50 |
| 宿 / 釣 / 魚 plaques | | INN / hook picture / fish picture | town graphics | The おちゃ banner reads TEA |

## Areas (status window title, up to 10 letters)
| Japanese | Reading | English | Notes |
|---|---|---|---|
| 渓流 | keiryū | Stream | series |
| 上流 | jōryū | Upstream | new in FC |
| 中流 | chūryū | Midstream | as Nushi Tsuri 64 |
| 下流 | karyū | Plains | Regional name retained from v1.0 |
| 河口 | kakō | Coast | series |

## Bait and tackle
| Japanese | English | Notes |
|---|---|---|
| カワムシ | Stream Bug | Menu and dialogue |
| ねりえ | Paste Bait | |
| アカムシ | Bloodworm | |
| サシ | Maggot | |
| ミミズ | Earthworm | |
| はり | Hooks | Gear row and dialogue |
| よせえ | Chum | Scatter to attract fish |
| ぬしばり | King Hook | Sold at the Coast |
| ぬしえさ | King Bait | Catch a frog to obtain it |
| びく10/20/30/60 | Creel 10 / 20 / 30 / 60 | shop names |
| たけざお | Bamboo Rod | |
| グラスざお | Glass Rod | |
| カーボンざお | Carbon Rod | |
| ぬしざお | King Rod | |
| たまうき | Ball Float | gear window shows "Float:" then "Ball" |
| ぼううき | Stick Float | "Stick" |
| とうがらしうき | Chili Float | "Chili" |

## Food
| Japanese | English | Notes |
|---|---|---|
| パン | Bread | |
| にくまん | Meat Bun | nikuman |
| うどん | Udon | keep the dish name |
| やきいも | Sweet Potato | Full name in both the shop and food list |
| おにぎり | Rice Ball | series |

## Tools
| Japanese | English | Notes |
|---|---|---|
| かぎ | Key | series |
| めがね | Glasses | Given by a villager in the first town |
| じしゃく | Compass | Points toward a hidden switch |
| ちず | Map | |
| タライ | Washtub | series |
| はなび | Fireworks | series |
| ハンマー | Hammer | |
| りんご | Apple | |

## Catch IDs

The list follows [the original order](../src/tools/knt_names.py) so two
similar names can be checked against their catch, escape and release messages.
Keep black bass (10), gold crucian carp (29) and threespine stickleback (35)
consistent with the three village requests. The ninespine stickleback (37)
does not count toward the last request.

The Coast's メゴチ (52) is a judgment call. The size routine at `$F1FD`
and table at `$F563` give 10–19 cm. The small coastal catch and GBC 2's
short form support **dragonet**. The unreleased Sea King localization uses
**Flathead**. A [Tokyo Bay fisheries report](https://www.ifarc.metro.tokyo.lg.jp/topics/tokyobay/20190125-140918.html)
explains the two uses of the Japanese name. The game gives no species description.

| ID | Area | Japanese | In a sentence |
|---:|---|---|---|
| 0 | Stream | イワナ | a char |
| 1 | Stream | ヤマメ | a Masu trout |
| 2 | Stream | カジカ | a sculpin |
| 3 | Stream | ニジマス | a rainbow trout |
| 4 | Stream | アマゴ | a red-spotted trout |
| 5 | Stream | イモリ | a newt |
| 6 | Stream | ヒメマス | a kokanee |
| 7 | Stream | ブラウントラウト | a brown trout |
| 8 | Stream | カワマス | a brook trout |
| 9 | Stream | ワカサギ | a pond smelt |
| 10 | Stream | ブラックバス | a black bass |
| 11 | Stream | ウグイ | a dace |
| 12 | Upstream | カエル | a frog |
| 13 | Upstream | コイ | a carp |
| 14 | Upstream | ドンコ | a dark sleeper |
| 15 | Upstream | オイカワ | a pale chub |
| 16 | Upstream | モツゴ | a topmouth gudgeon |
| 17 | Upstream | モロコ | a gudgeon |
| 18 | Upstream | ギギ | a bagrid catfish |
| 19 | Upstream | サクラマス | a Masu salmon |
| 20 | Upstream | コクレン | a bighead carp |
| 21 | Upstream | ハクレン | a silver carp |
| 22 | Upstream | ムギツク | a striped shiner |
| 23 | Upstream | ホンモロコ | a willow gudgeon |
| 24 | Midstream | ヤマノカミ | a roughskin sculpin |
| 25 | Midstream | ドジョウ | a loach |
| 26 | Midstream | タモロコ | a field gudgeon |
| 27 | Midstream | カワムツ | a dark chub |
| 28 | Midstream | カナヘビ | a grass lizard |
| 29 | Midstream | キンブナ | a gold crucian carp |
| 30 | Midstream | フナ | a crucian carp |
| 31 | Midstream | アカザ | a torrent catfish |
| 32 | Midstream | メダカ | a ricefish |
| 33 | Midstream | ブルーギル | a bluegill |
| 34 | Midstream | オヤニラミ | an Aucha perch |
| 35 | Midstream | ハリヨ | a threespine stickleback |
| 36 | Plains | カメ | a turtle |
| 37 | Plains | トミヨ | a ninespine stickleback |
| 38 | Plains | タイワンドジョウ | a Taiwan snakehead |
| 39 | Plains | ヘラブナ | a white crucian carp |
| 40 | Plains | ナマズ | a catfish |
| 41 | Plains | テナガエビ | a river prawn |
| 42 | Plains | サヨリ | a halfbeak |
| 43 | Plains | ハス | a three-lips |
| 44 | Plains | ワタカ | a lakeweed chub |
| 45 | Plains | カマツカ | a pike gudgeon |
| 46 | Plains | ツチフキ | a false gudgeon |
| 47 | Plains | シマドジョウ | a spined loach |
| 48 | Coast | カムルチー | a northern snakehead |
| 49 | Coast | ヒガイ | a higai |
| 50 | Coast | ソウギョ | a grass carp |
| 51 | Coast | ニゴイ | a barbel steed |
| 52 | Coast | メゴチ | a dragonet |
| 53 | Coast | マルタ | a Pacific redfin |
| 54 | Coast | ハゼ | a goby |
| 55 | Coast | ボラ | a mullet |
| 56 | Coast | スズキ | a sea bass |
| 57 | Coast | ヘビ | a snake |
| 58 | Coast | カワノヌシ | the River King |

## Battle IDs

| ID | Japanese | Enemy |
|---:|---|---|
| 0 | あかねずみ | Field Mouse |
| 1 | のうさぎ | Hare |
| 2 | もぐら | Mole |
| 3 | やまこうもり | Mountain Bat |
| 4 | ふくろう | Owl |
| 5 | てん | Marten |
| 6 | カラス | Crow |
| 7 | きつね | Fox |
| 8 | ももんが | Flying Squirrel |
| 9 | たぬき | Tanuki |
| 10 | いたち | Weasel |
| 11 | わし | Eagle |
| 12 | あおだいしょう | Rat Snake |
| 13 | しまへび | Striped Snake |
| 14 | かもしか | Serow |
| 15 | まむし | Viper |
| 16 | おおじか | Deer |
| 17 | やまざる | Macaque |
| 18 | やまねこ | Wildcat |
| 19 | あなぐま | Badger |
| 20 | いのしし | Boar |
| 21 | つきのわぐま | Moon Bear |
