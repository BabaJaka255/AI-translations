"""Check candidate fish tags against the two SNES maps and River King 64."""
import ast
import re

from current import path_for


def constants(game, name, wanted):
    tree = ast.parse(path_for(game, name).read_text(encoding="utf-8"))
    return {node.targets[0].id: ast.literal_eval(node.value)
            for node in tree.body if isinstance(node, ast.Assign)
            and isinstance(node.targets[0], ast.Name) and node.targets[0].id in wanted}


def dimensions():
    for game in ("SR", "SS"):
        specs = constants(game, "build/map_labels.py", {"CHARS", "MAXLEN", "SHORT"})
        if game == "SR":
            specs["SHORT"] = constants(game, "build/user_edits.py", {"MAP_SHORT_USER"})["MAP_SHORT_USER"]
        # Each uses kana slot 78 for the hyphen, outside the CHARS pool.
        sizes = dict.fromkeys(specs["CHARS"] + "-", 1)
        yield game, specs["MAXLEN"], sizes, specs["SHORT"]
    header = path_for("64", "engine/maplabel.h").read_text(encoding="utf-8")
    raw = re.search(r"ML_W\[96\]\s*=\s*\{([^}]+)\}", header).group(1)
    widths = [int(v) for v in raw.split(",")]
    if len(widths) != 96:
        raise ValueError("Unexpected N64 map advance table")
    sizes = {chr(i + 32): w for i, w in enumerate(widths) if w}
    specs = constants("64", "tools/maplabel.py", {"MAXW", "SHORT"})
    yield "64", specs["MAXW"], sizes, specs["SHORT"]


def measure(text, sizes, pixels):
    if not text or any(c not in sizes for c in text):
        raise ValueError(f"Empty map tag or unsupported glyph in {text!r}")
    gaps = sum(a != " " and b != " " for a, b in zip(text, text[1:])) if pixels else 0
    return sum(sizes[c] for c in text) + gaps


def fit(choice, limit, existing=""):
    """Prefer the headword if it fits, then an accepted local label or alternative."""
    if len(choice["preferred"]) <= limit:
        return choice["preferred"]
    if existing in choice["alternatives"] and len(existing) <= limit:
        return existing
    for alt in choice["alternatives"]:
        if len(alt) <= limit:
            return alt
    raise ValueError(f"No {limit}-cell form for {choice['preferred']}")


def attach(terms, rules, choice):
    compact = {}
    for r in rules:
        k = r["game"], r["japanese"]
        if k in compact:
            raise ValueError(f"Repeated map form {k}")
        compact[k] = r["compact"]
    for t in terms:
        t["maps"] = []
    fishery_limit = constants("SR", "build/fishery.py", {"MAXC"})["MAXC"]
    used = set()
    for game, limit, sizes, existing in dimensions():
        pixels = game == "64"
        labels, inputs = {}, {}
        for t in terms:
            if t["group"] != "Catch":
                continue
            entries = [a for a in t["occurrences"] if a["game"] == game and a["role"] == "label"]
            if not entries:
                continue
            candidate = choice(t, game)
            cap = {"SR": 22, "SS": 18}.get(game, 0)
            field = fit(candidate, cap) if cap else candidate["preferred"]
            fishery = ""
            if game == "SR":
                previous = next((a["english"] for a in t["occurrences"]
                                 if a["game"] == game and a["role"] == "fishery_short"), "")
                fishery = field if len(field) <= fishery_limit else fit(candidate, fishery_limit, previous)
            full = field
            before = entries[0]["english"]
            if any(a["english"] != before for a in entries):
                raise ValueError(f"Check multiple names for {game} / {t['japanese']}")
            if pixels:
                # The N64 map removes Big before matching the short-name table.
                before, full = before.removeprefix("Big "), full.removeprefix("Big ")
            current = existing.get(before, before) if pixels or len(before) > limit else before
            if measure(current, sizes, pixels) > limit:
                raise ValueError(f"Existing map overflow in {game} / {current}")
            k = game, t["japanese"]
            after = compact.get(k, full)
            if k in compact:
                used.add(k)
                if not pixels and len(full) <= limit and full != after:
                    raise ValueError(f"SNES shortening would never run for {k}")
            width = measure(after, sizes, pixels)
            if width > limit:
                raise ValueError(f"Map overflow for {k} / {after} ({width} > {limit})")
            if inputs.setdefault(full, after) != after:
                raise ValueError(f"Conflicting map rules for {game} / {full}")
            # Only the explicit large variant of the same N64 catch may share a tag.
            species = t["japanese"].removeprefix("大") if pixels else t["japanese"]
            if labels.setdefault(after.casefold(), species) != species:
                raise ValueError(f"Map collision in {game} / {after}")
            t["maps"].append(dict(game=game, current=current, proposed=after, width=width,
                                  limit=limit, unit="px" if pixels else "cells",
                                  field=field, field_limit=cap, fishery=fishery,
                                  count=len(entries), compact=k in compact,
                                  changed=current.casefold() != after.casefold()))
    if set(compact) != used:
        raise ValueError(f"Unknown or unused map forms {set(compact) - used}")
