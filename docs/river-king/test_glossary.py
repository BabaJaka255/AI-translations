"""Regression checks for term identity, compact forms and the indexed exports."""
import ast
from collections import Counter
import json
import re
import unittest

import glossary as G
from current import normalize, path_for, table
from map_labels import constants


def assignments(game, name, field, include=None):
    """Read a literal text dictionary. GBA dictionaries also join page breaks with +."""
    body = ast.parse(path_for(game, name).read_text(encoding="utf-8-sig")).body
    named = {stmt.targets[0].id: stmt.value for stmt in body
             if isinstance(stmt, ast.Assign) and isinstance(stmt.targets[0], ast.Name)}

    def text(node):
        if isinstance(node, ast.Constant):
            return node.value
        if isinstance(node, ast.Name) and node.id == "P":
            return ast.literal_eval(named["P"])
        if isinstance(node, ast.BinOp) and isinstance(node.op, ast.Add):
            return text(node.left) + text(node.right)
        raise ValueError(f"Check {name} at {node.lineno}")

    data = named[field]
    return {ast.literal_eval(k): text(v) for k, v in zip(data.keys, data.values)
            if include is None or ast.literal_eval(k) in include}


class GlossaryTest(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.terms = G.catalog()
        cls.index = {(t["group"], t["japanese"]): t for t in cls.terms}
        cls.labels = [a for t in cls.terms for a in t["occurrences"]]

    def game(self, game):
        return [a for a in self.labels if a["game"] == game]

    def test_identity(self):
        self.assertEqual(normalize("あゆ"), normalize(" ｱﾕ"))
        self.assertEqual(normalize("ｶﾞ"), normalize("が"))
        self.assertNotEqual(normalize("ヒラメ"), normalize("大ヒラメ"))
        self.assertNotEqual(normalize("釣りノート"), normalize("つりメモ"))
        for jp, title in [("モロコ（海）", "Longtooth Grouper"), ("モロコ（川）", "Gudgeon")]:
            self.assertEqual(self.index["Catch", jp]["preferred"], title)
        self.assertNotEqual(self.index["Catch", "ヤマノカミ"]["preferred"],
                            self.index["Speaker", "山の神"]["preferred"])
        target = self.index["Catch", "川のぬし"]
        self.assertEqual(G.rule(target, "AC3")["preferred"], "Guardian")
        self.assertEqual(G.rule(target, "AC4")["preferred"], "River King")
        self.assertEqual(G.rule(self.index["Catch", "クエ"], "SS", "alias")["preferred"], "Kue")

    def test_english_evidence(self):
        ayu = self.index["Catch", "アユ"]
        self.assertEqual({r["source"]: r["label"] for r in ayu["readings"]},
                         dict.fromkeys(G.SOURCES, "Ayu"))
        trout = {t["preferred"] for t in self.terms if any(
            r["label"] == "B.Trout" for r in t["readings"])}
        self.assertEqual(trout, {"Brown Trout", "Brook Trout"})
        self.assertEqual(self.index["Catch", "ハス"]["preferred"], "Three-lips")
        self.assertTrue(G.matches(self.index["Catch", "ハス"], "lotus"))

    def test_catch_inventory(self):
        main = Counter(a["game"] for a in self.labels if a["role"] == "label" and a["group"] == "Catch")
        self.assertEqual(main, {"FC": 59, "CD": 60, "SR": 72, "AC3": 40, "AC4": 104,
                                "RK3": 49, "HL": 72, "64": 144, "SS": 109, "TI": 99,
                                "TT": 45, "FT": 106, "ISO": 40})
        self.assertEqual(Counter(a["game"] for a in self.labels if a["role"] == "alias"),
                         {"SS": 28, "TI": 29})
        ti = [a["location"] for a in self.game("TI") if a["group"] == "Catch" and a["role"] == "label"]
        self.assertIn("828 · slot 101", ti)
        self.assertIn("836 · slot 110", ti)
        self.assertEqual(sum(s.startswith("808 ·") for s in ti), 2)
        self.assertTrue(any(a["location"].startswith("system_0487") for a in self.game("64")))

    def test_maps(self):
        maps = [m for t in self.terms for m in t["maps"]]
        for game, count, species in (("SR", 72, 72), ("SS", 109, 109), ("64", 144, 126)):
            selected = [m for m in maps if m["game"] == game]
            self.assertEqual(sum(m["count"] for m in selected), count)
            self.assertEqual(len({m["proposed"].lower() for m in selected}), species)
            self.assertTrue(all(m["width"] <= m["limit"] for m in selected))
            if game in {"SR", "SS"}:
                self.assertEqual(len({m["field"] for m in selected}), count)
                self.assertTrue(all(len(m["field"]) <= m["field_limit"] for m in selected))
            if game == "SR":
                self.assertTrue(all(m["current"] == m["proposed"] for m in selected))
                self.assertEqual({m["field_limit"] for m in selected}, {22})
                self.assertEqual(len({m["fishery"] for m in selected}), count)
                self.assertTrue(all(0 < len(m["fishery"]) <= 13 for m in selected))

    def test_short_forms_use_the_correct_screen(self):
        puffer = self.index["Catch", "クサフグ"]
        self.assertEqual(G.rule(puffer, "SR", "map_short")["preferred"], "Puffer")
        self.assertEqual(G.rule(puffer, "SR")["preferred"], "Grass Puffer")
        salmon = self.index["Catch", "サツキマス"]
        self.assertEqual(G.rule(salmon, "SR", "fishery_short")["preferred"], "Redspot Salm.")
        self.assertTrue(G.matches(self.index["Catch", "アユ"], "鮎"))
        self.assertEqual(G.rule(self.index["Catch", "イシガキダイ"], "SS", "map_short")
                         ["preferred"], "Sp.Knifejw")

    def test_advance_exports(self):
        for game, parts in (("AC3", "ab"), ("AC4", "abc")):
            prefix = "g" + game[-1]
            source = {}
            for part in parts:
                source.update(assignments(game, f"tools/tr_{prefix}_{part}.py", "T"))
            dump = json.loads(path_for(game, f"tools/{prefix}_jp.json").read_text(encoding="utf-8"))
            japanese = {e["addr"]: e["jp"] for e in dump}
            for row in table(game, f"script/kawa{game[-1]}.tsv"):
                address = int(row["id"].split("_")[-1], 16)
                self.assertEqual(source.get(address, ""), row["english"], row["id"])
                self.assertEqual(japanese.get(address, ""), row["japanese"], row["id"])

    def test_text_sources(self):
        for game in ("HL", "TI", "RK3"):
            sep = "\t" if game == "RK3" else "|"
            pattern = "text/ui_en.txt" if game == "RK3" else "text/en_*.txt"
            data = {}
            for path in sorted(path_for(game, "").glob(pattern)):
                for line in path.read_text(encoding="utf-8-sig").splitlines():
                    ident, _, en = line.partition(sep)
                    if ident.isdecimal():
                        data[int(ident)] = en.strip()
            for a in self.game(game):
                i = int(a["location"].split()[0].removeprefix("ui"))
                self.assertEqual(data[i], a["english"], (game, i))

    def test_snes_sources(self):
        sea = constants("SS", "build/tr_names.py", {"NAMES86", "FISH"})
        for a in self.game("SS"):
            loc = a["location"]
            if a["group"] == "Catch":
                i = int(re.fullmatch(r"fish(\d+)_(name|alias)", loc)[1])
                en = sea["FISH"][i][int(a["role"] == "alias")]
            else:
                en = sea["NAMES86"][int(loc.split(":")[1], 16)]
            self.assertEqual(en.strip(), a["english"], loc)
        river = constants("SR", "build/user_edits.py", {"EN_USER", "Z_USER", "FISHERY_SHORT_USER", "MAP_SHORT_USER"})
        maps = river["MAP_SHORT_USER"]
        self.assertEqual(sum(a["group"] == "Place" for a in self.game("SR")), 15)
        sr = [m for term in self.terms for m in term["maps"] if m["game"] == "SR"]
        self.assertEqual({m["field"]: m["current"] for m in sr if m["field"] != m["current"]}, maps)
        self.assertEqual({m["field"]: m["fishery"] for m in sr if m["field"] != m["fishery"]},
                         river["FISHERY_SHORT_USER"])
        self.assertEqual(self.index["Rod", "両手投げ竿"]["preferred"], "Two-Handed Casting Rod")
        self.assertNotIn(("Rod", "岡手投げ竿"), self.index)
        self.assertEqual(self.index["Tool", "金アミ"]["preferred"], "Wire Net")
        for a in self.game("SR"):
            if a["group"] == "Place":
                i = int(a["location"].split()[1])
                lines = river["EN_USER"][i].split("\n")
                self.assertEqual(len(lines), 2 if i >= 290 else 1)
                self.assertEqual(", ".join(lines), a["english"])
                continue
            en = river["Z_USER"][a["japanese"]]
            if a["role"] == "map_short":
                en = maps[en]
            if a["role"] == "fishery_short":
                en = river["FISHERY_SHORT_USER"][en]
            self.assertEqual(en.strip(), a["english"], a["location"])

    def test_cd_sources(self):
        files = {"menu": ("tr_menus", "LABELS"), "guide_area": ("fish_guide", "AREAS"),
                 "guide_fish": ("fish_guide", "FISH"), "guide_use": ("fish_guide", "USES"),
                 "guide_label": ("fish_guide", "LABELS"), "catch_name": ("catch_names", "EXTRA")}
        lookups = {}
        for k, (filename, var) in files.items():
            labels = {a["japanese"] for a in self.game("CD") if a["location"].split()[0] == k}
            lookups[k] = assignments("CD", f"tools/{filename}.py", var, labels)
        actual = self.game("CD")
        enemies = constants("CD", "tools/tr_main.py", {"ANIMALS"})["ANIMALS"]
        script = json.loads(path_for("CD", "out/script.json").read_text(encoding="utf-8"))
        self.assertEqual(len(enemies), 25)
        self.assertEqual(sum(a["group"] == "Enemy" for a in actual), 25)
        for a in actual:
            key = a["location"].split()[0]
            if key.startswith("animal_"):
                i = int(key[7:])
                self.assertEqual(a["english"], enemies[i])
                self.assertEqual(a["japanese"], script[300+i]["jp"])
                self.assertEqual(a["japanese"], script[6+i]["jp"])
                continue
            data = lookups[key]
            self.assertEqual(data[a["japanese"]].strip(), a["english"], a["location"])

    def test_comparison_sources(self):
        names = constants("TT", "tools/insert_menus.py", {"FISH_EN", "FISH_ORDER"})
        for a in self.game("TT"):
            if a["location"].startswith("fishlist_"):
                en = names["FISH_EN"][a["japanese"]]
            else:
                en = names["FISH_ORDER"][int(a["location"].split("_")[-1]) - 1]
            self.assertEqual(en, a["english"], a["location"])
        for game, filename in (("FT", "lists"), ("ISO", "tables")):
            data = json.loads(path_for(game, f"script/{filename}.json").read_text(encoding="utf-8"))
            for a in self.game(game):
                name, n = re.fullmatch(r"(fish(?:_title|_name)?)[_\[](\d+)\]?", a["location"]).groups()
                entry = data[name]["entries"][int(n)]
                self.assertEqual(entry["en"], a["english"], a["location"])


if __name__ == "__main__":
    unittest.main()
