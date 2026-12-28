# Where the English comes from

[Glossary](README.md) · [Game readings](readings.tsv) · [Manual terms](booklet.tsv) · [Project comparison](AUDIT.md)

## Reference editions

The four primary comparisons below were made from local copies. Publisher links establish which titles the editions represent. The terms and offsets in this project come from the game data. CRC32 identifies the uncompressed file and is written in hexadecimal.

| Code | English edition and CRC32 | Japanese counterpart and CRC32 | Paired labels | Extra English excerpts |
|---|---|---|---:|---:|
| R1 | [Legend of the River King](https://www.nintendo.com/en-gb/Games/Game-Boy-Color/Legend-of-the-River-King--722422.html), US GBC `7E821F47` | Kawa no Nushi Tsuri 3, GB `147E82AE` | 115 | 16 |
| R2 | [Legend of the River King 2](https://www.nintendo.com/en-gb/Games/Game-Boy-Color/Legend-of-the-River-King-2-927149.html), US GBC `840FD525` | Kawa no Nushi Tsuri 4, GBC rumble version `F0B09DDB` | 446 | 11 |
| SEA | [Legend of the Sea King](https://www.esrb.org/ratings/3851/legend-of-the-sea-king/), US GB prototype `A45EF889` | Umi no Nushi Tsuri 2, GB `19FF5B3E` | 207 | 0 |
| DS | [River King Mystic Valley](https://www.natsume.com/current_game/index_archive.html), US DS `5313BB9C` | [川のぬし釣り こもれびの谷せせらぎの詩](https://www.marv.jp/titles/cs/483/), DS `455FAA66` | 106 | 0 |

The English *Sea King* localization [did not receive a retail release](https://kotaku.com/new-nintendo-leak-includes-several-unreleased-game-boy-1845017212). Its entries are useful evidence of a translator's choices. They do not establish final retail terminology. This is the GB sequel to *Umi no Nushi Tsuri*. It is a separate game from both the SFC and PlayStation projects.

The first game's US GB `A6E685DC`, Australian GB `51627213` and European color-compatible `87EF9530` copies reproduce all 115 selected R1 table labels. The European sequel `F24D010A` matches all 446 selected R2 table labels. These comparisons cover English labels only. They make no claim about whole-script parity.

**The six extra names in R1.** US GBC offsets `73B01–73B31` contain Blowfish, B.S.Brm, Sea Bass, Goby, S.Flnder and Halfbeak. In the checked Japanese original and three comparison editions the four gear labels immediately follow the first 40 catches. The extra strings have no matched Japanese slots here. They are excluded from the paired names, and their presence alone cannot establish whether they can all be caught.

## What was verified

- **GB and GBC** — [verify_sources.py](verify_sources.py) reads the selected Japanese and English tables independently, using the game-specific character maps and the `F0` terminator. Slot numbers start at zero and retain gaps for spacers. Brackets and padding are removed from name fields. Each address refers to the start of its string. The parallel order provides a slot match. A localization can still name the wrong thing.
- **Advance Collection** — [current.py](current.py) anchors each list on an original string ID. The 115 Kawa 3 and 446 Kawa 4 Japanese labels match the corresponding handheld tables exactly after removing their presentation codes. The source tests also compare the checked-in exports with the Japanese dumps and the English translation dictionaries.
- **DS** — The 106 consecutive 56-byte records start at `131A1C` in the Japanese copy and `127788` in the US one. Every pair matches on ID at `+52`, referenced image filename at `+4` and all bytes outside the two pointer fields. The name comes from the pointer at `+48`. Pointers are resolved through the ARM9 file and load addresses. The two offset columns identify the **record starts**. White forms, size variants and named catches keep their own IDs.
- **Messages** — For the 27 short English readings, only the English excerpt is checked by address. The Japanese key supplies editorial context and `jp_hex` is empty. A message slot is an index in the excerpt list. It is never a fish-table index. For example, the two full gudgeon names occur at R1 `7253F` and `72555`. The GBA Japanese axe quest independently identifies the pair.
- **Booklet** — [55 terms](booklet.tsv) were read from the US *Legend of the River King GB* instruction booklet, using the printed page numbers. See pp. 2 and 4–9 for the story, menus and tackle, 14–17 for supplies, 18–21 for maps, 22–23 and 25 for battle and enemies, and 26–27 for raising fish. The booklet is English. Its Japanese lookup keys were supplied for this glossary.

Together the game tables contain 317 paired catch records, including repeats between editions, and 557 other paired labels. Adding the 27 English excerpts gives 901 game readings. Booklet entries and regional confirmations are counted separately.

## Recheck with your copies

Run from the repository root. Substitute local paths to a matching pair. Raw files and ZIPs containing matching files can be mixed. Multiple pairs or comparison editions may be supplied in one run.

```sh
python docs/river-king/verify_sources.py "my-japanese-copy.nds" "my-us-copy.zip"
```

No network call, emulator, artwork or game output is required. A CRC or table mismatch warrants checking the edition and offsets. Do not edit the evidence to agree with a preferred name. Keep game files and full dumps outside the repository.

## Resolving conflicts

The English editions preserve a localization history, with some contradictory choices. The following checks explain the most consequential departures. Specific identifications are separate from editorial decisions about capitalization, abbreviation and voice.

### Freshwater and story terms

| Lookup | Decision and supporting evidence |
|---|---|
| アユ | Both Ayu and Sweetfish are understandable. [NIES lists Ayu sweetfish](https://www.nies.go.jp/biodiversity/invasive/DB/detail/50870.html). All four game tables use the shorter Ayu. |
| カワマス, ブラウントラウト | R1 `B.Trout` maps to ブラウントラウト. R2 `B.Trout` maps to カワマス. The DS gives both names in full. [NIES confirms Brook Trout for カワマス](https://www.nies.go.jp/biodiversity/invasive/DB/detail/50190.html). |
| ヤマメ, サクラマス, アマゴ, サツキマス | [GAO](https://www.gao-aqua.jp/animal/29487.html) and [Kaiyukan](https://www.kaiyukan.com/connect/encyclopedia/125.html) describe two resident and migratory pairs. The Trout/Salmon split is a naming convention chosen to help distinguish them. R1's Cutthroat Trout and DS Seema remain searchable. |
| イワナ, アメマス, オショロコマ, イトウ | [Tokyo's fisheries center](https://www.ifarc.metro.tokyo.lg.jp/archive/27%2C927%2C55%2C225.html) describes the first two forms. [Japan's Fisheries Research and Education Agency](https://www.fra.go.jp/shigen/salmon/salmonidae.html) distinguishes the salmonids. Use Char, Sea-run Char, Dolly Varden and Japanese Huchen where applicable. |
| ヒメマス | Keep Kokanee distinct from Sockeye Salmon. [Japan Tourism Agency](https://www.mlit.go.jp/tagengo-db/H30-00126.html) describes the landlocked form. Princess Trout is the DS wording. |
| ホンモロコ, イトモロコ, モツゴ | Use the full R1 quest pair even though R2 calls one Loach and the other Roach. These are localization choices. [NIES](https://www.nies.go.jp/biodiversity/invasive/DB/detail/50680.html) also uses Itomoroko for the latter. For モツゴ, [both Stone Moroko and Topmouth Gudgeon are documented](https://www.nies.go.jp/biodiversity/invasive/DB/detail/50630.html). Prefer the full DS form. |
| ウグイ, カワムツ | R2 calls カワムツ Dace. The DS gives Dark Chub. Reserve Dace for ウグイ, following R1 and [GAO](https://www.gao-aqua.jp/animal/29580.html). |
| ハリヨ, イトヨ, トミヨ | [NIES describes the freshwater Hariyo](https://www.nies.go.jp/biodiversity/invasive/DB/detail/50900e.html). R1 spells out Threespine Stickleback for ハリヨ and Ninespine Stickleback for トミヨ. If イトヨ is also listed, use Hariyo to distinguish the two threespine names. |
| ヒガイ, オヤニラミ | [Osaka's freshwater guide](https://www.knsk-osaka.jp/zukan/zukan_database/tansui/6550b2c290c751e/7550b57d7c83c24.html) distinguishes multiple Higai forms. Avoid forcing Oily Gudgeon onto the bare word. [WWF Japan](https://www.wwf.or.jp/activities/basicinfo/4094.html) uses Japanese aucha perch for オヤニラミ. Keep Aucha Perch where possible. |
| アカザ, ギギ | Distinguish the [torrent catfish](https://www.jstage.jst.go.jp/article/aquaculturesci1953/54/2/54_2_225/_article/-char/ja) from the [bagrid](https://www.kahaku.go.jp/research/db/zoology/uodas_freshdb/area/bagridae/045.html). These descriptive project names avoid conflating two entries called types of bullhead on DS. |
| コクレン | Use Bighead Carp, including the white and giant forms. Compare the [Japanese record](https://www.nies.go.jp/biodiversity/invasive/DB/detail/50020.html) and [USGS species profile](https://nas.er.usgs.gov/queries/FactSheet.aspx?speciesID=551). The DS uses Black Silver Carp. Keep Black Carp and Silver Carp separate. |
| わし, ワシ | R2 enemy 19 says Cow. R1 enemy 9 and the US GB booklet p. 25 agree on Eagle. The current GBA script already says Eagle. The first-person pronoun わし belongs to dialogue and is outside this rule. |
| 川のぬし, ぬしの王 | R1's Guardian is the target in the sister's story. In R2 the compact inventory gives `W.Catfsh` and `Fsh King`. The unambiguous message names River King (`9F0E`) and King of Kings (`9EBA`) take priority. Sea King appears at `9F50`. |

### A quick check on the DS compendium

Of its 106 paired records, 79 give the recommended English wording directly, ignoring case. The other 27 include abbreviations, alternative common names, project choices and mistakes. These are a few especially useful lookups.

| DS ID | Japanese | US reading | Use in the glossary |
|---:|---|---|---|
| 23 | カマツカ | Pike Pudgeon | [Pike Gudgeon](https://kamo-kurage.jp/shonaizukan/kamatuka/) |
| 47 | タモロコ | Field Ludgeon | [Field Gudgeon](https://kamo-kurage.jp/shonaizukan/tamoroko/) |
| 48 | ツチフキ | Chinese False Ludgeon | [Chinese false gudgeon](https://www.nies.go.jp/biodiversity/invasive/DB/detail/50450.html), shortened to False Gudgeon |
| 64 | ハス | Lotus | [Three-lips](https://www.nies.go.jp/biodiversity/invasive/DB/detail/50610.html) |
| 81 | ムギツク | Striped Shinner | [Striped Shiner](https://medakanogakko.jp/dictionary/mugituku/) |

The DS also gives Alligator Arowana for the silver form. Use [Silver Arowana](https://nas.er.usgs.gov/queries/FactSheet.aspx?speciesID=799) and keep Alligator Gar distinct. For トウギョ, keep the current Paradise Fish provisionally. The bubble nest in the SFC entry cannot settle the identification alone. Check the illustration and location before changing it to the DS Fighting Fish.

### Super River King

The [Japanese and English script exports](../../hacks/super-legend-of-the-river-king/src/script/) list the source text and message IDs. The spelling and story decisions use the original cartridge as their primary reference.

| Lookup | Decision and supporting evidence |
|---|---|
| 両手投げ竿 | The SFC glyph is 両. The older transcription 岡手 was a recognition error. **Two-Handed Casting Rod** names the grip. This also consolidates the duplicate glossary keys. |
| 金アミ | In messages 173, 321 and 323 the player scoops insects from shallow water with this reward. Compare the [wire-mesh river insect net](https://hoga-kyoto.com/syouhinnphoto/chiritori.html) sold for the same purpose. Use **Wire Net**. |
| シビ | **Shibi Hook** preserves the name of the pattern. The Japanese trade also uses [シビ針](https://www.okizanmai.com/product/C1000019_1000027-P13673.html). This entry belongs to the hook menu. |
| メゴチ | Fishing Note 50 describes feeding through a small, downward-facing mouth on sand or mud. This agrees with [Honda’s account of the angling name](https://www.honda.co.jp/fishing/picture-book/megochi/), which covers several dragonets. Keep **Dragonet** without narrowing it to a single scientific name. See the separate CD decision below. |
| アカメ, タナゴ, ナマズ, コイ | Keep the catch labels **Japanese Lates**, **Bitterling**, **Catfish** and **Carp**. The special size or color belongs in the quest text. Compare [the four family routes](https://cap-games.jp/retro-190529-10/) and messages 315–318. |
| 遊 | Keep the original tiny 遊 above YOU on the delivered postcard. This is an intentional maker’s mark. Its precise attribution remains uncertain. |

### Sea names and growth stages

| Lookup | Decision and supporting evidence |
|---|---|
| メジナ, グレ | [Kamo Aquarium](https://kamo-kurage.jp/shonaizukan/mejina/) identifies Largescale Blackfish. [GAO](https://www.gao-aqua.jp/animal/47854.html) also records グレ. The [US Fish and Wildlife Service](https://www.fws.gov/species/opaleye-girella-nigricans) identifies Opaleye as another species. Keep the same Blackfish stem for the corresponding hook. |
| モロコ, クエ | Both sea projects link モロコ and クエ in record 105. [GAO gives Longtooth Grouper](https://www.gao-aqua.jp/animal/30281.html). Keep Kue as the local alias. In the CD game, the river catch モロコ increments the counter at $2791. The イトモロコ guide card reads that same byte, so both use Slender Gudgeon. |
| メゴチ, コチ, マゴチ | [The regional name メゴチ can refer to a dragonet](https://www.suinaka.or.jp/mameziten/nagyoufish/nezumigoti.html). Use Dragonet for the small bottom feeder when a separate flathead occurs. The [dictionary entry](https://kotobank.jp/word/めごち-3172839) also gives a flathead sense. The CD Bay illustration and 45 cm length support Flathead there. The prototype uses Flathead twice. |
| アジ, マアジ, サバ | SEA spells out Horse Mackerel in the bait list. Use [Japanese Jack Mackerel](https://www.gao-aqua.jp/animal/30138.html) or Jack Mackerel for the separate マアジ alias. Keep Mackerel for サバ, including cut bait. |
| イシダイ, イシガキダイ | Keep Striped Knifejaw and Spotted Knifejaw distinct. Toba Aquarium explains the mature [Blackmouth](https://aquarium.co.jp/picturebook/oplegnathus-fasciatus.html) and [Whitemouth](https://aquarium.co.jp/picturebook/oplegnathus-punctatus.html) names. |
| ワカシ, イナダ, ワラサ, ブリ | [Tokyo's fisheries center](https://www.ifarc.metro.tokyo.lg.jp/archive/27%2C1087%2C55%2C227.html) gives the Kanto progression. Keep Yellowtail Fry, Young Yellowtail, Medium Yellowtail and Yellowtail as distinct game stages. The translation of the first stage is descriptive. Keep ヒラマサ and カンパチ separate. |
| イナ, ボラ | [Japan's Keihin River Office](https://www.ktr.mlit.go.jp/keihin/keihin00499.html) lists the changing names. Use Young Mullet and Mullet. Gray Mullet can occupy the alias field. |
| カンダイ, コブダイ, タカベ | The sea records explicitly pair the first two. Use [Asian Sheepshead Wrasse](https://www.gao-aqua.jp/animal/43001.html) with Kobudai as its alias. [Marinepia identifies Yellowstriped Butterfish](https://www.marinepia.or.jp/picturebook/fish/entry-11502.html) for タカベ. Use Butterfish on tight screens. |
| スケトウダラ, オオクチイシナギ | [Japan Tourism Agency](https://www.mlit.go.jp/tagengo-db/R2-00583.html) gives Alaska Pollock. [Kamo Aquarium](https://kamo-kurage.jp/shonaizukan/ookuchiishinagi/) gives the more specific Striped Jewfish for the alternate name attached to イシナギ. |

These comparisons support translation decisions. Generic names, fictional targets and entries with ambiguous descriptions still need the individual game's context.
