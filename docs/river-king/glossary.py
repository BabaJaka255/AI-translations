"""Check and search the shared River King glossary, or export it for offline use."""
import argparse
import csv
import json
from pathlib import Path
import re
import sys

import map_labels
from current import PROJECTS, RELATED, collect, key, normalize
from verify_sources import FIELDS, PAIRS, TABLES, WORDS, fields

HERE = Path(__file__).resolve().parent
SOURCES = {"R1": "GBC 1", "R2": "GBC 2", "SEA": "Sea King prototype", "DS": "Mystic Valley"}
GROUPS = ("Catch", "Bait", "Rod", "Hook", "Gear", "Style", "Fly", "Lure", "Tool",
          "Command", "Record", "Status", "Tank", "Speaker", "Place", "Enemy",
          "Food", "Cooking", "Bug", "Flower", "Shore")
HEADERS = {
    "terms": "group japanese preferred alternatives aliases guidance basis".split(),
    "usage": "game group japanese role preferred alternatives reason".split(),
    "readings": list(FIELDS),
    "booklet": "page group japanese label".split(),
    "map_names": "game japanese compact".split(),
}


def rows(name):
    with (HERE / (name + ".tsv")).open(encoding="utf-8-sig", newline="") as handle:
        reader = csv.DictReader(handle, delimiter="\t")
        if reader.fieldnames != HEADERS[name]:
            raise ValueError(f"Unexpected columns in {name}.tsv")
        for i, row in enumerate(reader, 2):
            where = f"{name}.tsv line {i}"
            if None in row or row.get("group", "Catch") not in GROUPS:
                raise ValueError(f"{where} has extra fields or an unknown group")
            for k, value in row.items():
                if value is None or value.strip() != value or any(ord(c) < 32 for c in value):
                    raise ValueError(f"{where} has missing or malformed {k}")
                if not value and k not in {"alternatives", "aliases", "jp_hex"}:
                    raise ValueError(f"{where} has empty {k}")
            yield row


def variants(row, field, main, fold):
    names = row[field].split("|") if row[field] else []
    if any(not n or n.strip() != n for n in names) or (
            len({fold(n) for n in [row[main], *names]}) != len(names) + 1):
        raise ValueError(f"Empty or repeated {field} for {row['japanese']}")
    return names


def check_readings(data):
    # This guards the inventory even without the optional game copies. Recheck
    # the literal names and all offsets with verify_sources.py when available.
    expected = {}
    for source, tables in TABLES.items():
        for table, _, _, spec in tables:
            for slot, group in enumerate(fields(spec)):
                if group != "-":
                    expected[source, table, str(slot)] = group
        for i, (group, _, _, _) in enumerate(WORDS.get(source, [])):
            expected[source, "message", str(i)] = group
    for i in range(106):
        expected["DS", "catch", str(i)] = "Catch"
    for r in data:
        ident = r["source"], r["table"], r["slot"]
        if expected.pop(ident, None) != r["group"]:
            raise ValueError(f"Duplicate or unexpected source record {ident}")
        message = r["table"] == "message"
        if (not re.fullmatch("[0-9A-F]+", r["en_hex"]) or
                (r["jp_hex"] != "" if message else not re.fullmatch("[0-9A-F]+", r["jp_hex"]))):
            raise ValueError(f"Invalid file offset for {ident}")
        if message:
            _, jp, offset, text = WORDS[r["source"]][int(r["slot"])]
            if (jp, f"{offset:X}", text) != (r["japanese"], r["en_hex"], r["label"]):
                raise ValueError(f"Message excerpt changed for {ident}")
    if expected:
        raise ValueError(f"Missing source record {next(iter(expected))}")


def rule(term, game, role="label"):
    if role == "fishery_short":
        fishery = next(m["fishery"] for m in term["maps"] if m["game"] == game)
        return {"preferred": fishery, "alternatives": [], "reason": "Fishery screen, 13 cells maximum."}
    if role == "map_short":
        tag = next(m for m in term["maps"] if m["game"] == game)
        return {"preferred": tag["proposed"], "alternatives": [],
                "reason": f"Map label, {tag['limit']} {tag['unit']} maximum."}
    for scope in (role, "*"):
        for use in term["usage"]:
            if use["game"] == game and use["role"] == scope:
                return use
    return term


def classify(choice, english):
    if english.casefold() == choice["preferred"].casefold():
        return "preferred"
    if english.casefold() in (s.casefold() for s in choice["alternatives"]):
        return "alternative"
    return "review"


def catalog():
    terms, index = list(rows("terms")), {}
    for t in terms:
        if t["basis"] not in {"Guide", *PROJECTS, *PAIRS}:
            raise ValueError(f"Unknown origin {t['basis']}")
        t["alternatives"] = variants(t, "alternatives", "preferred", str.casefold)
        t["aliases"] = variants(t, "aliases", "japanese", normalize)
        if t["guidance"] == "-":
            t["guidance"] = ""
        t.update(usage=[], readings=[], booklet=[], occurrences=[])
        for jp in [t["japanese"], *t["aliases"]]:
            k = t["group"], normalize(jp)
            if k in index:
                raise ValueError(f"Two definitions for {k}")
            index[k] = t

    def resolve(game, group, jp):
        k = key(game, group, jp)
        if k not in index:
            raise ValueError(f"Add a term or explicit alias for {game} / {group} / {jp}")
        return index[k]

    for r in rows("usage"):
        t = resolve("", r["group"], r["japanese"])
        if (r["game"] not in PROJECTS or r["role"] not in {"*", "label", "alias"}
                or r["japanese"] != t["japanese"]
                or any((u["game"], u["role"]) == (r["game"], r["role"]) for u in t["usage"])):
            raise ValueError(f"Review duplicate or invalid local rule {r}")
        r["alternatives"] = variants(r, "alternatives", "preferred", str.casefold)
        t["usage"].append(r)

    evidence = list(rows("readings"))
    check_readings(evidence)
    for r in evidence:
        resolve(r["source"], r["group"], r["japanese"])["readings"].append(r)
    for r in rows("booklet"):
        t = resolve("GB", r["group"], r["japanese"])
        if not r["page"].isdigit() or r in t["booklet"]:
            raise ValueError(f"Review manual reference {r}")
        t["booklet"].append(r)

    seen = set()
    for a in collect(evidence):
        ident = a.game, a.path, a.location, a.role
        if ident in seen or not a.english or not a.japanese:
            raise ValueError(f"Duplicate or empty source label at {ident}")
        seen.add(ident)
        t = resolve(a.game, a.group, a.japanese)
        t["occurrences"].append(a._asdict())
    if {k[0] for k in seen} != set(PROJECTS):
        raise ValueError("One or more projects have no labels")
    map_labels.attach(terms, rows("map_names"), rule)
    for t in terms:
        for a in t["occurrences"]:
            choice = rule(t, a["game"], a["role"])
            a["status"] = classify(choice, a["english"])
    return terms


def matches(t, query):
    if not query:
        return True
    strings = [t["japanese"], *t["aliases"], t["preferred"], *t["alternatives"]]
    for u in t["usage"]:
        strings.extend([u["preferred"], *u["alternatives"]])
    for r in t["readings"] + t["booklet"]:
        strings.extend([r["japanese"], r["label"]])
    for m in t["maps"]:
        strings.extend([m["current"], m["proposed"], m["field"], m["fishery"]])
    for a in t["occurrences"]:
        strings.extend([a["japanese"], a["english"], a["location"]])
    return any(normalize(query).casefold() in normalize(s).casefold() for s in strings)


def in_game(t, game):
    return not game or any(a["game"] == game for a in t["occurrences"] + t["usage"])


def cite(r):
    return f"{SOURCES[r['source']]} {r['table']} {r['slot']} = {r['label']}"


def references(t):
    return [cite(r) for r in t["readings"]] + [
        f"GB manual p. {b['page']} = {b['label']}" for b in t["booklet"]]


def review(terms, path, game=None):
    with path.open("w", newline="", encoding="utf-8-sig") as stream:
        out = csv.writer(stream, delimiter="\t", lineterminator="\n")
        out.writerow("game scope group role japanese current status preferred alternatives "
                     "key basis source location guidance local_rule evidence map_now map_proposed map_fit map_status snes_name fishery".split())
        for t in terms:
            for a in t["occurrences"]:
                g = a["game"]
                if game and g != game:
                    continue
                choice = rule(t, g, a["role"])
                tag = next((m for m in t["maps"] if m["game"] == g and a["role"] == "label"), None)
                out.writerow([g, "advisory" if g in RELATED else "series", t["group"], a["role"],
                              a["japanese"], a["english"], a["status"], choice["preferred"],
                              " | ".join(choice["alternatives"]), t["japanese"], t["basis"],
                              f"hacks/{PROJECTS[g][0]}/src/{a['path']}", a["location"],
                              t["guidance"], choice.get("reason", ""), " / ".join(references(t)),
                              tag["current"] if tag else "", tag["proposed"] if tag else "",
                              f"{tag['width']}/{tag['limit']} {tag['unit']}" if tag else "",
                              ("change" if tag["changed"] else "match") if tag else "",
                              tag["field"] if tag and tag["field_limit"] else "",
                              tag["fishery"] if tag else ""])


def render(terms, path):
    payload = {"terms": terms, "projects": {k: v[1] for k, v in PROJECTS.items()},
               "related": sorted(RELATED), "sources": SOURCES, "groups": GROUPS}
    raw = json.dumps(payload, ensure_ascii=False, separators=(",", ":")).replace("<", "\\u003c")
    template = (HERE / "viewer.html").read_text(encoding="utf-8")
    if template.count("@@CATALOG@@") != 1:
        raise ValueError("Expected one catalog marker")
    path.write_text(template.replace("@@CATALOG@@", raw), encoding="utf-8", newline="\n")


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--html", type=Path, help="write a standalone viewer of the full glossary")
    parser.add_argument("--review", type=Path, help="export a comparison of selected source labels")
    parser.add_argument("--game", choices=PROJECTS, help="limit printed and TSV results to one game")
    parser.add_argument("--group", choices=GROUPS, help="limit printed and TSV results to one category")
    parser.add_argument("--find", help="search labels, aliases or string IDs (normalizes width and kana)")
    args = parser.parse_args()
    terms = catalog()
    selected = [t for t in terms if in_game(t, args.game) and matches(t, args.find)
                and (not args.group or t["group"] == args.group)]
    if args.html:
        render(terms, args.html)
    if args.review:
        review(selected, args.review, args.game)
    if args.find:
        for t in selected:
            print(f"{t['group']}  {t['japanese']}  {t['preferred']}")
            if t["alternatives"]:
                print("  Also  " + " / ".join(t["alternatives"]))
            for u in t["usage"]:
                if not args.game or u["game"] == args.game:
                    print(f"  {u['game']} ({u['role']})  {u['preferred']}  {u['reason']}")
            if t["guidance"]:
                print("  " + t["guidance"])
            for m in t["maps"]:
                if not args.game or m["game"] == args.game:
                    print(f"  {m['game']} map  {m['current']} → {m['proposed']}  "
                          f"{m['width']}/{m['limit']} {m['unit']}")
            for ref in references(t):
                print("  " + ref)
            for a in t["occurrences"]:
                if not args.game or a["game"] == args.game:
                    print(f"  {a['game']}  {a['location']}  {a['english']}  ({a['status']})")
    labels = [a for t in selected for a in t["occurrences"] if not args.game or a["game"] == args.game]
    sources = sum(len(t["readings"]) for t in selected)
    print(f"{len(selected)} terms · {sources} readings · {len(labels)} project labels · "
          f"{sum(a['status'] == 'review' for a in labels)} for review")
    return 0 if selected else 1


if __name__ == "__main__":
    sys.exit(main())
