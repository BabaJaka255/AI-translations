"""Export the same reviewed translation used by build_patch2.py to UTF-8 CSV and JSON."""
import csv
import json
from pathlib import Path
import sys

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / 'build'))
import knt2lib as k
import paths as P
import script_io as editor
import text_rules as rules
from cs_names import ROLES

SCRIPT = Path(P.ROOT) / 'script'


def presentation(i):
    if i == 3:
        return 'role tags', '', '1', 'graphics', ' / '.join(ROLES) + ' on both character-select panels.'
    if i in (10, 11, 13):
        return 'name entry', '', '', 'keyboard', 'Replaced by the English character keyboard.'
    if i in (14, 15, 16):
        return 'postcard entry', '', '', 'keyboard', 'Replaced by the English postcard keyboard.'
    if i in rules.SPECIAL:
        return 'insert only', '', '', 'code', 'Bare substitution. No literal characters.'
    kind, limit, lines = 'dialogue', rules.limit(i), ''
    if i in rules.PLAYERS:
        kind, lines = 'default name', 1
    elif i in rules.LEADERS:
        kind, lines = 'record name', 1
    elif i in rules.BOARDS:
        kind, lines = 'record heading', 1
    elif i in rules.SENDERS:
        kind, lines = 'postcard sender', 1
    elif i in rules.postcard_regions.IDS:
        kind, limit, lines = 'postal address', '13 / 16', 2
    elif i in rules.POSTCARD:
        kind, lines = 'postcard/letter', 5
    elif i in rules.FIXED:
        kind = 'Fishing Note contents' if i == 53 else 'fixed columns'
        limit, lines = rules.FIXED[i], 1
    elif i in rules.WIDE:
        kind = 'wide window'
    return kind, str(limit), str(lines), 'yes', editor.note(i)


def export():
    rom = P.check_rom()
    data = rules.sources(rom)
    script, locations, descriptions, fish = data
    en, labels, notes, prices, maps = editor.current()
    rules.validate(data, en, labels, notes, prices, maps)
    single, kanji = k.load_single(), k.load_kanji()
    messages = []
    for i, item in sorted(script.items()):
        kind, width, lines, treatment, note = presentation(i)
        messages.append(dict(id=i, snes=item['snes'], rom=item['rom'], aliases=' '.join(map(str, item['aliases'])),
                             box=kind, max_cols=width, max_lines=lines, jp=item['jp'], en=en.get(i, ''),
                             translated=treatment, note=note))
    names = []
    for group, jp in dict.fromkeys(locations.values()):
        name = labels[jp]
        names.append(dict(kind=editor.ZONE_LABEL[group], jp=jp, en=name, max_len=rules.ZONE_LIMIT[group],
                          fishery_short=prices.get(name, '') if group == 'fish' else '',
                          map_short=maps.get(name, '') if group == 'fish' else ''))
    pages = []
    for i, p in enumerate(descriptions):
        name = locations[fish[i]][1]
        desc = k.japanese(rom, p, single, kanji)
        use = locations[rules.use_address(rom, i)][1]
        pages.append(dict(fish_index=i, record_rom=f'{0x28018+23*i:06X}', name_jp=name, name_en=labels[name],
                          desc_jp=desc, desc_en=notes[i], use_jp=use, use_en=labels[use],
                          limit='22 cols on line 1, 27 after, max 4 lines (wrapped by the build)'))
    return messages, names, pages


def main():
    messages, names, pages = export()
    for title, rows in (('strings', messages), ('names', names), ('fish_notes', pages)):
        with (SCRIPT / (title + '.csv')).open('w', newline='', encoding='utf-8') as f:
            writer = csv.DictWriter(f, list(rows[0]), lineterminator='\n')
            writer.writeheader()
            writer.writerows(rows)
    (SCRIPT / 'strings.json').write_text(json.dumps(messages, ensure_ascii=False, indent=1) + '\n',
                                         encoding='utf-8', newline='\n')
    print(f'{len(messages)} script rows, {len(names)} names and uses, {len(pages)} Fishing Note pages')


if __name__ == '__main__':
    main()
