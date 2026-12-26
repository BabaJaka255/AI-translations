"""Dump fixed text fields from PAC/CN3.PAC. Usage: c3_cn3dump.py CN3.PAC OUT.json

Keep existing IDs and translations by location. Equal Japanese text may have
different English in a short label and a detail panel. For a fresh dump, reuse
the checked-in ID map so the translation TSVs still apply. The four skipped
legacy fragments document stale bytes in scenario slots, not separate fields.
"""

import json
from pathlib import Path
import sys

import c3_records
from c3pac import lzs_decompress, pac_read


def members(pac):
    for i, raw in enumerate(pac_read(pac)):
        yield i, (lzs_decompress(raw) if raw[:4] == b"LZS\0" else raw)


def extract(pac, template):
    prior = {}
    unique = {}
    records = {}
    for e in template:
        if e.get('skip'):
            records[e['id']] = e
            continue
        for m, off, _ in e['where']:
            prior[m, int(off, 16)] = e
        unique.setdefault(e['jp'], set()).add(e['id'])
    by_id = {e['id']: e for e in template}
    next_id = max(by_id, default=-1) + 1
    for m, raw in members(pac):
        for off, size, role, data in c3_records.active(m, raw):
            lead = 4 if role == 'career' else 0
            pos = off + lead
            text = data[lead:].decode('cp932')
            prev = prior.pop((m, pos), None)
            ids = unique.setdefault(text, set())
            if prev is None and len(ids) == 1:
                prev = by_id[next(iter(ids))]
            if prev is None:
                prev = dict(id=next_id, jp=text, en='', notes='')
                if lead:
                    prev['lead'] = lead
                by_id[next_id] = prev
                ids.add(next_id)
                next_id += 1
            if prev['jp'] != text or prev.get('lead', 0) != lead:
                raise ValueError(f'Mismatched source at {m}:{pos:#x}')
            cap = size - lead - 1
            rec = records.setdefault(prev['id'], dict(prev, where=[], cap=cap))
            rec['where'].append([m, f'0x{pos:05X}', cap])
            rec['cap'] = min(rec['cap'], cap)
    if prior:
        raise ValueError(f'Missing source locations: {list(prior)[:10]}')
    return [records[i] for i in sorted(records)]


def main(pac_path, out):
    out = Path(out)
    ref = out if out.exists() else Path(__file__).resolve().parents[1] / 'script' / 'cn3.json'
    script = json.loads(ref.read_text(encoding='utf-8'))
    entries = extract(Path(pac_path).read_bytes(), script['entries'])
    if not out.exists():
        for e in entries:
            e['en'] = ''
    script['entries'] = entries
    out.write_text(json.dumps(script, ensure_ascii=False, indent=1), encoding='utf-8')
    active = [e for e in entries if not e.get('skip')]
    print(len(active), 'entries,', sum(len(e['where']) for e in active), 'locations')


if __name__ == '__main__':
    main(*sys.argv[1:3])
