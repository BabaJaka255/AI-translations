"""Export the editable Python translation tables to review copies in script/."""
import csv

from catch_names import EXTRA
from check_tr import records, check
from fish_guide import FISH, USES, LABELS, AREAS, W, USE_W
from text_slots import ROOT, ANIMAL_TABLES
from tr_main import FIXED
from tr_menus import LABELS as MENUS


def write(name, rows):
    path = ROOT / 'script' / name
    path.parent.mkdir(exist_ok=True)
    with path.open('w', encoding='utf8', newline='') as f:
        w = csv.writer(f, delimiter='\t', lineterminator='\n')
        w.writerow(['id', 'location', 'japanese', 'english', 'limit', 'notes'])
        for row in rows:
            w.writerow([str(c).replace('\n', '\\n').rstrip(' ') for c in row])
    print(len(rows), 'rows -> script/' + name)


def export():
    check()
    rows, animals = [], []
    for it, kind, en, limit, note in records():
        p = it['off']
        location = f"sector {it['sector']} +{p % 2048:04X} (file offset {p:06X})"
        rows.append((it['id'], location, it['jp'], en, limit, ' / '.join(filter(None, (kind, note)))))
        if kind == 'animal' and p >= ANIMAL_TABLES[1]:
            animals.append((f'animal_{len(animals):02d}', 'main $C89F', it['jp'], en,
                            'shared table', 'Name inserted by {B1}'))
    for p, (size, en) in FIXED.items():
        jp = 'に　逃げられた。' if en else '　' * 12
        note = 'Fish-name suffix' if en else 'Separate blank line around THE END'
        rows.append((f'fixed_{p:06X}', f'file offset {p:06X}', jp, en, f'{size} bytes', note))
    write('script.tsv', rows)

    names = []
    for jp, en in MENUS.items():
        names.append(('menu', 'window templates', jp, en, 'template width', '_ = blank cell'))
    for jp, en in FISH.items():
        names.append(('guide_fish', 'fish guide pool', jp, en, f'{W} letters', 'Guide name'))
    for jp, en in USES.items():
        names.append(('guide_use', 'fish guide pool', jp, en, f'{USE_W} letters', 'Guide note'))
    for jp, en in LABELS.items():
        names.append(('guide_label', 'fish guide pool', jp, en, f'{W} letters', 'Guide label'))
    for jp, en in AREAS.items():
        names.append(('guide_area', 'fish guide pool', jp, en, '', 'Area heading'))
    for jp, en in EXTRA.items():
        names.append(('catch_name', 'sector 990', jp, en, '', 'Also uses the guide names'))
    assert len(animals) == 25
    write('names.tsv', names + animals)


if __name__ == '__main__':
    export()
