"""Fast checks for the script editor, source data and patch format. No emulator required."""
from pathlib import Path
import sys
import tempfile
import unittest
from unittest.mock import patch

from openpyxl import load_workbook

SRC = Path(__file__).resolve().parents[1]
sys.path[:0] = [str(SRC / p) for p in ('build', 'tools')]
import make_ips
import paths
import script_io
import text_rules
from verify_release import read_patch


class PatchTests(unittest.TestCase):
    def test_ips_copy_and_expansion(self):
        source = bytes(0x180000)
        target = bytearray(source)
        target[:3] = b'ABC'
        target[8:10] = b'EF'
        target[22:65570] = b'X' * (65570-22)
        # Exercise a long literal, zero and nonzero runs and the last byte.
        target.extend(bytes(range(256))*512 + bytes(0x20000) + b'\xff'*0x40000)
        patch_data = make_ips.ips(source, target)
        self.assertEqual(read_patch(source, patch_data), target)
        self.assertEqual(len(target), 0x200000)
        self.assertLess(len(patch_data), 132000)
        for bad in (patch_data[:-1], patch_data + b'0', b'BROKE' + patch_data[5:],
                    b'PATCHEOF', b'PATCH\x18\0\1\0\1XEOF', b'PATCH\0\0\0\0\0\0\0XEOF',
                    b'PATCH\0\0\0\0\1Y' + patch_data[5:], b'PATCH\0\0\0\0\x07abc'):
            with self.assertRaises(ValueError):
                read_patch(source, bad)

    def test_base_image(self):
        source = paths.check_rom()
        with tempfile.TemporaryDirectory() as d:
            path = Path(d) / 'test.sfc'
            with patch.object(paths, 'ROM', path):
                for data, message in ((bytes(512)+source, 'header'), (source[1:], '1,572,864'),
                                      (bytes([source[0] ^ 1])+source[1:], 'Wrong source')):
                    path.write_bytes(data)
                    with self.assertRaisesRegex(SystemExit, message):
                        paths.check_rom()


class ScriptTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.source = paths.check_rom()
        cls.data = text_rules.sources(cls.source)

    def test_lookup_counts(self):
        en, names, notes, prices, maps = script_io.current()
        script, locations, descriptions, fish = self.data
        self.assertEqual(len(script), 526)
        self.assertEqual(len(fish), 73)  # #67 is unused
        self.assertEqual((len(en), len(locations), len(descriptions)), (511, 426, 66))
        text_rules.validate(self.data, en, names, notes, prices, maps)

    def test_bad_edits(self):
        valid = script_io.current()
        for table, key, value, message in [
                (0, 20, 'Hey!', 'incorrect inserts'),
                (0, 18, '{CC}', 'incorrect inserts'),
                (0, 18, '{CD} {CD}', 'incorrect inserts'),
                (0, 18, '{CD} {??}', 'unsupported'),
                (0, 35, '1234567890123456{CD}', '24/23'),
                (0, 52, 'Got', 'Fixed layout'),
                (0, 290, 'Only one line', 'region'),
                (0, 528, '1\n2\n3\n4\n5\n6', 'five lines'),
                (0, 282, 'W' * 30, 'Heading'),
                (0, 497, 'W' * 12, '12/11'),
                (1, 'コイ', 'Ayu', 'identical'),
                (1, 'コイ', 'サカナ', 'unsupported'),
                (2, 0, 'x' * 23, 'Fishing Note'),
                (2, 0, 'too many lines ' * 20, 'Fishing Note'),
                (3, 'White Crucian Carp', 'White Crucian Carp', 'Fishery cannot'),
                (4, 'White Crucian Carp', 'XYZ@', 'Map cannot'),
                (4, 'White Crucian Carp', 'Carp', 'Ambiguous')]:
            candidate = [dict(d) for d in valid]
            candidate[table][key] = value
            with self.subTest(key=key, value=value), self.assertRaisesRegex(ValueError, message):
                text_rules.validate(self.data, *candidate)
        missing = [dict(d) for d in valid]
        del missing[2][0]
        with self.assertRaisesRegex(ValueError, 'Notes keys differ'):
            text_rules.validate(self.data, *missing)

    def test_dynamic_food_width(self):
        candidate = list(script_io.current())
        food = next(j for g, j in self.data[1].values() if g == 'food')
        # Still within the name limit but too wide when offered to an animal.
        candidate[1][food] = 'X' * 15
        with self.assertRaisesRegex(ValueError, 'Dialogue 265 needs 24/23'):
            text_rules.validate(self.data, *candidate)


class WorkbookTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.folder = tempfile.TemporaryDirectory()
        cls.addClassCleanup(cls.folder.cleanup)
        cls.path = Path(cls.folder.name) / 'fresh.xlsx'
        script_io.export(cls.path)

    def setUp(self):
        self.edited = self.path.with_name('changed.xlsx')
        self.output = self.path.with_name('script.py')
        self.output.write_bytes(b'preserve')

    def test_roundtrip(self):
        self.assertEqual(script_io.import_(self.path, self.output), ([], []))
        self.assertEqual(self.output.read_text(encoding='utf8'),
                         (SRC / 'build/user_edits.py').read_text(encoding='utf8'))

    def test_valid_rename(self):
        import runpy
        book = load_workbook(self.path)
        for row in book['Names'].iter_rows(min_row=2):
            if row[1].value == 'コイ':
                row[2].value = 'A Longer Carp'
        for row in book['Short Names'].iter_rows(min_row=2):
            if row[1].value == 'Carp' and row[3].value == 9:
                row[2].value = 'Long Carp'
        book.save(self.edited)
        changes, errors = script_io.import_(self.edited, self.output)
        self.assertFalse(errors)
        self.assertEqual(len(changes), 2)
        self.assertEqual(runpy.run_path(str(self.output))['MAP_SHORT_USER']['A Longer Carp'], 'Long Carp')

    def test_bad_workbooks_preserve_previous_script(self):
        for sheet, cell, value, expected in [
                ('How to edit', 'A2', 'old', 'out of date'),
                ('Names', 'B2', 'missing', 'unknown key'),
                ('Dialogue', 'A3', 0, 'duplicate'),
                ('Dialogue', 'A3', 1.2, 'unknown key'),
                ('Dialogue', 'C2', '=A4', 'plain text'),
                ('Dialogue', 'C2', '', 'empty'),
                ('Dialogue', 'B2', 'incorrect', 'changed reference'),
                ('Fish Notes', 'C4', None, 'changed reference'),
                ('Short Names', 'D3', 12, 'changed reference'),
                ('Short Names', None, None, 'missing rows')]:
            with self.subTest(sheet=sheet, cell=cell):
                book = load_workbook(self.path)
                if cell:
                    book[sheet][cell].value = value
                else:
                    book[sheet].delete_rows(2)
                book.save(self.edited)
                _, errors = script_io.import_(self.edited, self.output)
                self.assertIn(expected, '\n'.join(errors))
                self.assertEqual(self.output.read_bytes(), b'preserve')


if __name__ == '__main__':
    unittest.main()
