#!/usr/bin/env python3
"""Translate a gap of LE:1 chunk by chunk: every procedure (up to `ret`) of the range goes to tools/xlate_x86.py alone; the entries that the oracle accepts are then translated together in one block
(--exclude for the rest), so that a failing procedure does not drag the neighbours with it. Writes scripts/OriginalBlock<NAME>.cs and tests/fixtures/block-<name>.json and prints the ranges
of the fixture, which are the ranges of the annotations (never type them by hand).  python tools/xlate_chunks.py --game <dir> --name G37F5 --start 37CC --end 3C08"""
import argparse
import json
import subprocess
import sys
from pathlib import Path

root = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(root / 'tools'))
import xlate_x86 as x  # noqa: E402

ap = argparse.ArgumentParser(); ap.add_argument('--game', type=Path, required=True); ap.add_argument('--name', required=True)
ap.add_argument('--start', type=lambda v: int(v, 16), required=True); ap.add_argument('--end', type=lambda v: int(v, 16), required=True); ap.add_argument('--min', type=int, default=12); ap.add_argument('--seed', default=None); ap.add_argument('--stack', action='store_true'); ap.add_argument('--keep', nargs='*', default=[])
a = ap.parse_args()
_, code = x.analyze(a.game); code = bytes(code)
_, cs = x.chunks(code, a.start, a.end)
bad = []
for c in cs:
    s, e = c[0].address, c[-1].address + c[-1].size
    if e - s < a.min: bad.append(s); continue
    r = subprocess.run([sys.executable, str(root / 'tools/xlate_x86.py'), '--game', str(a.game), '--name', 'C', '--start', f'{s:X}', '--end', f'{e:X}', '--out', '/tmp/C.cs', '--fixture', '/tmp/C.json', *(['--seed', a.seed] if a.seed else []), *(['--stack'] if a.stack else []) + (['--keep'] + a.keep if a.keep else [])], capture_output=True, text=True)
    last = (r.stdout.strip().splitlines() or ['?'])[-1]
    if not (r.returncode == 0 and last[:1].isdigit() and not last.startswith('0 ')): bad.append(s)
out = root / f'scripts/OriginalBlock{a.name}.cs'; fx = root / f'tests/fixtures/block-{a.name.lower()}.json'
r = subprocess.run([sys.executable, str(root / 'tools/xlate_x86.py'), '--game', str(a.game), '--name', a.name, '--start', f'{cs[0][0].address:X}', '--end', f'{a.end:X}', '--out', str(out), '--fixture', str(fx), '--exclude'] + [f'{v:X}' for v in bad] + (['--seed', a.seed] if a.seed else []) + (['--stack'] if a.stack else []) + (['--keep'] + a.keep if a.keep else []), capture_output=True, text=True)
print((r.stdout.strip().splitlines() or ['?'])[-1])
if fx.exists():
    spans = sorted(tuple(v) for v in json.loads(fx.read_text())['ranges']); merged = []
    for s, e in spans:
        if merged and s <= merged[-1][1]: merged[-1][1] = max(merged[-1][1], e)
        else: merged.append([s, e])
    print('ranges', merged)
