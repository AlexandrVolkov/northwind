import sqlite3
import struct
import sys
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / 'tools'))
from indirect_jumps import actions, widgets


class DispatchTables(unittest.TestCase):
    def test_widget_stride(self):
        records = struct.pack('<III', 8, 11, 12) + struct.pack('<III', 31, 0, 0xffffffff)
        self.assertEqual(list(widgets(records, 0, 0, 4)), [11, 31])
        self.assertEqual(list(widgets(struct.pack('<III', 42, 56, 0xffffffff), 0, 4, 0)), [42, 56])
        with self.assertRaises(ValueError):
            list(widgets(bytes(16), 0, 0, 4))

    def test_signed_offsets_from_return_address(self):
        with sqlite3.connect(':memory:') as db:
            db.executescript("""
                CREATE TABLE edges(module,address,target_module,target);
                CREATE TABLE instructions(module,address,size,view);
                INSERT INTO edges VALUES('a',2,'LE:1',1);
                INSERT INTO instructions VALUES('a',2,6,'flow-candidate'),('a',2,5,'linear-candidate');
            """)
            data = bytes(8) + struct.pack('<6i', -8, 1, 1, 2, 3, 23)
            self.assertEqual(list(actions(db, {'a': data}, 1)), [('a', 8, [0, 9, 9, 10, 11, 31])])
            with self.assertRaises(ValueError):
                list(actions(db, {'a': data[:-4] + struct.pack('<i', 24)}, 1))

    def test_mixer_tables(self):
        from indirect_jumps import audio_targets
        code = bytearray(0x13500)
        for start in (0x13329, 0x133a2, 0x1341b):
            for j in range(4):
                struct.pack_into('<2sII', code, start+j*10, b'\xc7\x05', 0x7003+4*j, start+j)
        self.assertEqual(audio_targets(code), [base+i for base in (0x13329, 0x133a2, 0x1341b) for i in range(4)])
        code[0x1332b] ^= 1
        with self.assertRaises(ValueError):
            audio_targets(code)

    def test_wrk_jump_needs_fs_and_table_target(self):
        from indirect_jumps import wrk_sites
        with sqlite3.connect(':memory:') as db:
            db.executescript("""
                CREATE TABLE annotations(id, module, start);
                CREATE TABLE edges(module, address, kind, target_module, target);
                CREATE TABLE instructions(module, address, size, view);
                INSERT INTO edges VALUES('ARMY__01.WRK',0,'call','LE:1',0x8227);
                INSERT INTO edges VALUES('ARMY__01.WRK',34,'unresolved-indirect',NULL,NULL);
                INSERT INTO instructions VALUES('ARMY__01.WRK',0,6,'flow-candidate');
            """)
            code = bytearray(0x3000)
            for pos, slot, dest in [(0x2ac5, 0xe9, 0x8273), (0x2c23, 0x177, 0x12b29)]:
                struct.pack_into('<4sHI', code, pos, bytes.fromhex('6467c706'), slot, dest)
            raw = bytearray(64)
            struct.pack_into('<6i', raw, 6, 27, 0, 0, 0, 0, 0)
            raw[33:39] = bytes.fromhex('6467ff26e900')
            files = {'ARMY__01.WRK':raw}
            self.assertEqual(wrk_sites(db, files, code), [('ARMY__01.WRK', 34, 6, 33, 0xe9, 0x8273)])
            raw[33] = 0
            with self.assertRaises(ValueError):
                wrk_sites(db, files, code)

    def test_timer_ranges(self):
        import json
        root = Path(__file__).resolve().parents[1]
        regions = json.loads((root / 'data/reverse_engineering/annotations.json').read_text(encoding='utf8'))['regions']
        indexed = {r['id']: r for r in regions}
        for site, operand in [(0x1422c, 'ff1d2b700000'), (0x1430d, 'ff148503700000')]:
            r = indexed[f'cx-c75-{site:x}']
            self.assertEqual((r['module'], r['start'], r['end']),
                             ('LE:1', site, site + len(bytes.fromhex(operand))))

    def test_wrk_annotation_boundaries(self):
        import json
        from collections import Counter
        root = Path(__file__).resolve().parents[1]
        regions = json.loads((root / 'data/reverse_engineering/annotations.json').read_text(encoding='utf8'))['regions']
        sites = {(r['module'], r['start']): r for r in regions if r['id'].startswith('cx-c76-')}
        counts = Counter()
        for row in (root / 'docs/indirect-jumps.md').read_text(encoding='utf8').splitlines():
            if not row.startswith('| ARMY'):
                continue
            module, candidate, table, site, slot, target = row.strip('| ').split(' | ')
            start = int(site, 16)
            self.assertEqual(int(candidate, 16), start + 1)
            region = sites.pop((module, start))
            self.assertEqual(region['end'], start + 6)
            self.assertEqual(region['name'], f'JMP FS:[{slot}] → LE:1 {target}')
            counts[module] += 1
        self.assertFalse(sites)
        self.assertEqual(counts, {f'ARMY__0{i}.WRK': n for i, n in [(1, 7), (2, 6), (3, 1), (5, 2)]})

    def test_all_le_sites_have_annotations(self):
        import json
        root = Path(__file__).resolve().parents[1]
        ledger = json.loads((root / 'data/reverse_engineering/annotations.json').read_bytes())
        sites = {r['start']: r for r in ledger['regions'] if r['id'].startswith('cx-c75-')}
        self.assertEqual(len(sites), 64)
        for row in (root / 'docs/indirect-jumps.md').read_text(encoding='utf8').splitlines():
            if row.startswith('| Модуль'):
                break
            if not row.startswith('| ') or row.startswith('| Инструкции'):
                continue
            for address in row.split('|')[1].split():
                site = int(address, 16)
                r = sites.pop(site)
                self.assertEqual((r['module'], r['id']), ('LE:1', f'cx-c75-{site:x}'))
                self.assertTrue(2 <= r['end'] - site <= 15)
        self.assertFalse(sites)
