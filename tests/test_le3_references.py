"""C77. Check the LE:3 index and cross-page fixups."""
import os
from pathlib import Path
import sys
import unittest

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT/'tools'))


@unittest.skipUnless(os.environ.get('NORTHWIND_GAME'), 'needs original GAME directory')
class References(unittest.TestCase):
    def test_index(self):
        import le3_references as audit
        raw = (Path(os.environ['NORTHWIND_GAME'])/'NORWIND.EXE').read_bytes()
        le, objects = audit.read_le_objects(raw, audit.INNER_MZ)
        refs = audit.references(raw, le, objects)
        self.assertEqual(len(refs), 528)
        self.assertEqual(sum(map(len, refs.values())), 2456)
        self.assertEqual({s: t for t, sites in refs.items() for s in sites if s % 4096 > 4092},
                         {0xdffd: 0xdce, 0xffff: 0x908d, 0x12fff: 0x90b2, 0x17ffe: 0x9b3e})
        self.assertEqual(refs[0x91ae], [0x14d42, 0x18713, 0x19474])
        self.assertEqual((ROOT/'docs/le3-references.md').read_text(),
                         '\n'.join(audit.report(refs))+'\n')
        code = bytearray(objects[0]['payload'])
        code[0x18000] ^= 1
        with self.assertRaisesRegex(ValueError, 'Operand mismatch at 17FFE'):
            audit.references(raw, le, [dict(objects[0], payload=code), *objects[1:]])

        record = bytes.fromhex('0700feff033e9b')
        self.assertEqual(raw.count(record), 1)
        with self.assertRaisesRegex(ValueError, 'Missing split fixup'):
            audit.references(raw.replace(record, record[:4]+b'\x02'+record[5:]), le, objects)

    def test_pixel_table(self):
        import json
        import le3_references as audit
        import verify_block16_caller as caller
        import verify_block16 as handlers
        import verify_smacker_blocks as blocks
        game = Path(os.environ['NORTHWIND_GAME'])
        raw = (game/'NORWIND.EXE').read_bytes()
        refs = audit.references(raw, *audit.read_le_objects(raw, audit.INNER_MZ))
        self.assertEqual(refs[0x9b69], [0x176d8, 0x176f6])
        for name, generate, options in [
            ('block16-pixel-dispatch', handlers.generate, {}),
            ('block16-caller', caller.generate, {}),
            ('block16-pairs', caller.generate, {'exhaustive': True}),
            ('smacker-blocks', blocks.generate, {}),
        ]:
            with self.subTest(name=name):
                fixture = ROOT/'tests/fixtures'/f'{name}.json'
                self.assertEqual(generate(game, **options), json.loads(fixture.read_text()))
