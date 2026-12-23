"""AH = 5 of the scripts of the six WRK files (D182 from 8A7F: may the visitor enter?): the scripts with a body of their own are exactly those the port runs (SkirmishActionWorld.ScriptCall)."""
import json
import os
import re
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
GAME = os.environ.get('NORTHWIND_GAME')
CONSTANT = {('ARMY__03', 0x2a6b), ('ARMY__03', 0x2c6d)}   # the chests: mov al, 1 / ret


def front(code, at):
    """Walks the comparisons of AH = 5 at the start of a script; the offset of its body, or None for a plain ret (ZF = 0)."""
    zf = None
    for _ in range(40):
        op = code[at:at + 6]
        if op[:2] == b'\x84\xe4': zf, at = False, at + 2             # test ah, ah
        elif op[:2] == b'\x80\xfc': zf, at = op[2] == 5, at + 3      # cmp ah, n
        elif op[0] == 0x74: at += 2 + (int.from_bytes(op[1:2], 'little', signed=True) if zf else 0)
        elif op[:2] == b'\x0f\x84': at += 6 + (int.from_bytes(op[2:6], 'little', signed=True) if zf else 0)
        elif op[0] == 0x75: at += 2 + (0 if zf else int.from_bytes(op[1:2], 'little', signed=True))
        elif op[:2] == b'\x0f\x85': at += 6 + (0 if zf else int.from_bytes(op[2:6], 'little', signed=True))
        elif op[0] == 0xeb: at += 2 + int.from_bytes(op[1:2], 'little', signed=True)
        elif op[0] == 0xe9: at += 5 + int.from_bytes(op[1:5], 'little', signed=True)
        elif op[0] == 0xc3:
            assert zf is False
            return None
        else: return at
    raise AssertionError('no end')


@unittest.skipUnless(GAME, 'NORTHWIND_GAME is not set')
class VisitorScripts(unittest.TestCase):
    def test_bodies(self):
        files = {p.name.upper(): p for p in Path(GAME).iterdir()}
        data = json.loads((ROOT / 'assets/imported/templates.json').read_text(encoding='utf-8'))
        armies = data.get('Armies') or data['armies']
        bodies, scripts = set(), 0
        for n in range(6):
            stem = f'ARMY__0{n}'
            code = files[stem + '.WRK'].read_bytes()
            army = armies[stem + '.DAT']
            for t in army.get('Templates') or army['templates']:
                record = bytes.fromhex(t.get('RawRecordHex') or t['raw_record_hex'])
                offset = int.from_bytes(record[0x3b:0x3f], 'little')
                scripts += 1
                body = front(code, offset)
                if body is None: continue
                bodies.add((stem, offset))
                self.assertEqual((stem, offset) in CONSTANT, code[body:body + 3] == b'\xb0\x01\xc3', (stem, hex(offset)))
        source = (ROOT / 'scripts/SkirmishActionWorld.cs').read_text(encoding='utf-8')
        line = next(x for x in source.splitlines() if 'BuildingKinds = new()' in x)
        ported = {(a, int(b, 16)) for a, b in re.findall(r'\("(ARMY__\d\d)\.DAT", 0x([0-9a-f]+)\)\]', line)}
        self.assertGreater(scripts, 90)
        # ARMY__02 154E (the invincible man) is in the list of the port, but its script has no AH = 5
        self.assertEqual(ported - {('ARMY__02', 0x154e)}, bodies - CONSTANT)


if __name__ == '__main__':
    unittest.main()
