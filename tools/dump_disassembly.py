"""Linear capstone listings of NORWIND.EXE (LE objects) and ARMY__*.WRK with the region names of annotations.json.
Usage: python3 dump_disassembly.py --game <Program_Executable_Files> --repo <northwind> --out <dir>
Linear sweep: data embedded in code is shown as instructions (WRK tables after calls, jump tables)."""
import argparse, json, sys
from pathlib import Path
import capstone

ap = argparse.ArgumentParser()
ap.add_argument('--game', required=True); ap.add_argument('--repo', required=True); ap.add_argument('--out', required=True)
a = ap.parse_args()
sys.path.insert(0, str(Path(a.repo) / 'tools'))
from analyze_executable import read_le_objects, INNER_MZ
game, out = Path(a.game), Path(a.out); out.mkdir(parents=True, exist_ok=True)
regions = json.load(open(Path(a.repo) / 'data/reverse_engineering/annotations.json'))['regions']
labels = {}
for r in regions:
    labels.setdefault((r['module'], r['start']), []).append(f"{r['name']} [{r.get('status','')}] ({r['id']})")
md = capstone.Cs(capstone.CS_ARCH_X86, capstone.CS_MODE_32); md.skipdata = True

def dump(module, code, path):
    marks = sorted(s for (m, s) in labels if m == module)
    with open(path, 'w') as f:
        f.write(f"; {module} {len(code)} bytes, linear sweep (capstone), offsets object-relative\n")
        mi = 0
        for i in md.disasm(code, 0):
            while mi < len(marks) and marks[mi] <= i.address:
                note = '' if marks[mi] == i.address else ' (starts inside the previous instruction: the linear sweep is misaligned here)'
                for l in labels[(module, marks[mi])]: f.write(f"\n; ==== {marks[mi]:X}: {l}{note}\n")
                mi += 1
            f.write(f"{i.address:6X}  {i.bytes.hex():<24} {i.mnemonic} {i.op_str}\n")

data = (game / 'NORWIND.EXE').read_bytes()
le, objects = read_le_objects(data, INNER_MZ)
for n, obj in enumerate(objects, 1):
    # LE:1 is the code object; LE:2/LE:3 are data objects (interface blocks, strings) and get a listing and a hex dump
    dump(f'LE:{n}', obj['payload'], out / f'NORWIND.LE{n}.asm')
    if n > 1:
        with open(out / f'NORWIND.LE{n}.hex', 'w') as f:
            pl = obj['payload']
            for o in range(0, len(pl), 16):
                row = pl[o:o + 16]
                f.write(f"{o:6X}  {row.hex(' '):<47}  {''.join(chr(c) if 32 <= c < 127 else '.' for c in row)}\n")
for w in sorted(game.glob('ARMY__*.WRK')):
    dump(w.name, w.read_bytes(), out / f'{w.stem}.WRK.asm')
print('\n'.join(sorted(p.name for p in out.iterdir())))
