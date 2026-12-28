# River King translation glossary

Use this guide when editing the *Nushi Tsuri* games here. It separates **what the English games actually say**, **what we recommend**, and **what each patch currently displays**. A change here never rewrites a game.

[Browse terms](terms.tsv) · [Game rules](usage.tsv) · [Map names](map_names.tsv) · [English readings](readings.tsv) · [Evidence and identifications](SOURCES.md) · [Project audit](AUDIT.md)

## Find a name

With Python 3.10 or newer, run these from the repository root. The first command creates a single offline HTML file that you can open in a browser. It needs no game files, server, or installed Python packages.

```sh
python docs/river-king/glossary.py --html River-King-Glossary.html
python docs/river-king/glossary.py --find アユ
python docs/river-king/glossary.py --game AC3 --find Guardian
python docs/river-king/glossary.py --group Catch --review fish.tsv
```

In the viewer, search for a Japanese name, English name or source ID. Open a result for the individual readings, current patch locations and any map measurements. The Super Famicom entries also show the suggested forms for the name list and, in Super River King, the fishery. Choose **Mystic Valley** to browse the 106 DS catch records, **For review** to compare differences or **Map labels** for the short forms. Selecting a project narrows the results to indexed uses and rules in that game. Clear it to find terms that may occur only in artwork or prose.

## A few decisions that matter in play

| Japanese | Recommended wording | What to check |
|---|---|---|
| アユ | **Ayu** | All four game sources agree. Also change Sweetfish in quest hints, decoy bait, rods, sushi and place names when adopting it. |
| イトモロコ / ホンモロコ | **Slender Gudgeon / Willow Gudgeon** | The first game's axe quest spells both out. Keep Loach for ドジョウ. |
| ブラウントラウト / カワマス | **Brown Trout / Brook Trout** | `B.Trout` means a different fish in each English GBC game. |
| ヤマメ / サクラマス | **Masu Trout / Masu Salmon** | Keep the resident and sea-run entries distinguishable. Likewise アマゴ / サツキマス are Red-Spotted Trout / Red-Spotted Salmon. |
| ヤマノカミ / 山の神 | **Roughskin Sculpin / Mountain God** | The same sounds name a catch and a speaker. Check the category. |
| メジナ / グレ | **Largescale Blackfish / Blackfish Hook** | Use Blackfish in a tight slot. Search for Opaleye in the hint, catch, map and hook together. |
| モロコ | **Slender Gudgeon** in the CD river, **Longtooth Grouper** at sea | The CD guide records it under イトモロコ. The two sea games link it to クエ in an alternate-name field. Keep the alternate name **Kue** there. |
| 川のぬし | **River King**, except **Guardian** in the Kawa 3 quest | The first game's manual also uses Guardian Fish. Kawa 4 has River King, Sea King and King of Kings. Preserve the published title. |
| びく / クーラー | **Creel / Cooler** | The first English game uses Pail. The CD menu now fits Creel. |
| つりメモ / 釣りノート | **Fishing Memo / Fishing Note** | Short labels may use Fish Memo and Fish Note. Match the screen title, help and completion text. |
| 両手投げ竿 / 金アミ | **Two-Handed Casting Rod / Wire Net** | In Super River King, the rod takes both hands. The net catches bait in shallow water. Check the original glyph and the item’s use together. |
| うおっち | **Raise Mode** | Revisit the old Uocchi logo, menu, options and exit prompt together. |
| 寄せエサ / コマセ | **Ground Bait / Scatter Bait** in Kawa 4 | The second English game sells both. The standalone attractant in other games can be Chum. |

The guide has **1,643 entries**, including **309 catch names**. A catch can be a fish, a form, a local alias, a quest target or another creature. Counts here describe names and records, never a biological species census.

## Choosing a form

1. **Match the Japanese and the role.** Check the species, quest, growth stage, location or item. Width and kana variants are folded. Kanji, size indicators, color and regional meanings stay distinct unless an explicit alias links them. A bare ぬし follows the local story. Never replace every occurrence of a short English string.
2. **Look at the matching English game first.** Advance Collection's Kawa 3 and 4 correspond to GBC 1 and 2 respectively. The separate GBA project titled *River King 3* is Kawa 5. Prefer a full quest or manual name to an ambiguous abbreviation. Use the DS as a second source. Check the unreleased sea localization separately. A label in a game is evidence of usage, even if it contains a spelling or identification error.
3. **Apply the local rule before the series default.** A game and role in [usage.tsv](usage.tsv) override the row in [terms.tsv](terms.tsv). An asterisk covers all roles in that game. A role-specific rule takes priority. For a map use [map_names.tsv](map_names.tsv) when present. An alternative is acceptable in context, with no implicit fit guarantee. Keep duplicate slots and local aliases intact.
4. **Keep text natural.** Use title case in lists and ordinary sentence case in dialogue. Capitalize story titles, place names and named characters. Write “an ayu” or “a brook trout” in prose. Use the actual currency and units in the source. Keep yen for 円 and G for Kawa 5. Preserve size thresholds, counts and control codes.
5. **Change linked text together.** Check the label, aliases, speaker tags, requests, catch messages, hints, guide, map, credits, help and text baked into graphics. Verify width with the target font, rebuild and test the relevant interaction. Some exports under `src/script/` are generated. See [the project audit](AUDIT.md) before editing.

## Maintaining the tables

The UTF-8 TSV files use one row per definition or observation. The text after a vertical bar in an alternatives or aliases cell is another accepted form. Leave optional forms empty. A dash in the guidance column means no special note.

| File | Edit it for |
|---|---|
| [terms.tsv](terms.tsv) | One category and Japanese headword, preferred English, alternatives, other Japanese spellings, guidance and basis. `Guide` marks an editorial decision. A project or source code marks a carried-over starting point. Those terms still warrant individual review. |
| [usage.tsv](usage.tsv) | A local choice, its alternatives and why that game or role differs. Keep these tied to the headword. |
| [map_names.tsv](map_names.tsv) | A map-only abbreviation. Current tags come from the game tools. The candidate is checked against the corresponding map font. |
| [readings.tsv](readings.tsv) | Short verified game readings with slot numbers and file offsets. Preserve original capitalization, abbreviations and mistakes. |
| [booklet.tsv](booklet.tsv) | US GB manual terms and printed page numbers. Their Japanese keys are editorial. |
| [current.py](current.py) | The project codes, selectors, explicit disambiguations and source locations. Add a selector when a new label table becomes available. |

When changing a term, preserve existing spellings as search evidence where they occur. Add a usage rule only for a real local distinction. Check that a new compact form cannot collide with another catch on the same screen.

```sh
python docs/river-king/glossary.py
python -m unittest discover -s docs/river-king
python docs/river-king/glossary.py --review River-King-review.tsv
```

The comparison export has one row per indexed occurrence. Filter `status` to `review` for wording that differs from both the effective preference and its alternatives. Filter `map_status` to `change` to see the proposed Fishing Note map updates on the corresponding primary rows. The `snes_name` and `fishery` columns contain the suggested names for the constrained displays. A match ignores English capitalization. A difference can be deliberate. These checks cover selected tables. They cannot certify an entire script, the fit of every screen or a playthrough. Optional [source verification](SOURCES.md) uses your own copies.

[Earlier series notes](legacy.md) preserve the pre-review wording. The [Super River King glossary](../../hacks/super-legend-of-the-river-king/docs/glossary.csv) follows the current release, including the full, map and fishery forms, addresses and Fishing Note uses.
