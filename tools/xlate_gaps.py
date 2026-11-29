#!/usr/bin/env python3
"""Run tools/xlate_x86.py on every gap of the ported ranges of LE:1 (data/reverse_engineering/annotations.json) separately (each gap has its own set of stubs), and write
tests/BlockPortGapChecks.cs that replays the sets that translated.  python tools/xlate_gaps.py --game <dir>"""
import argparse
import json
import subprocess
import sys
from pathlib import Path

ap = argparse.ArgumentParser(); ap.add_argument('--game', type=Path, required=True); ap.add_argument('--min', type=lambda x: int(x, 0), default=0x10); ap.add_argument('--limit', type=lambda x: int(x, 0), default=0x23dc2); ap.add_argument('--annotations', type=Path); ap.add_argument('--prefix', default='G', help='set name prefix: G for the first pass, another letter adds sets of the gaps that remain to the existing registry')
a = ap.parse_args(); root = Path(__file__).resolve().parent.parent
reg = json.loads((a.annotations or root / 'data/reverse_engineering/annotations.json').read_text())['regions']
iv = sorted((r['start'], r['end']) for r in reg if r['module'] == 'LE:1' and r['status'] == 'ported'); merged = []
for s, e in iv:
    if merged and s <= merged[-1][1]: merged[-1][1] = max(merged[-1][1], e)
    else: merged.append([s, e])
gaps = []; prev = 0
for s, e in merged:
    if s > prev: gaps.append((prev, s))
    prev = e
gaps.append((prev, a.limit)); gaps = [(s, min(e, a.limit)) for s, e in gaps if min(e, a.limit) - s >= a.min]
# procedures whose replay differs from Unicorn for a not yet found reason: translated without them (listed in docs/block-translation.md)
EXCLUDE = {}
done = []
registry = root / 'tests/BlockPortGapChecks.cs'
for s, e in gaps:
    name = f'{a.prefix}{s:X}'; out = root / f'scripts/OriginalBlock{name}.cs'; fx = root / f'tests/fixtures/block-{name.lower()}.json'
    r = subprocess.run([sys.executable, str(root / 'tools/xlate_x86.py'), '--game', str(a.game), '--name', name, '--start', f'{s:X}', '--end', f'{e:X}', '--out', str(out), '--fixture', str(fx)] + (['--exclude'] + EXCLUDE[name] if name in EXCLUDE else []), capture_output=True, text=True, cwd=root / 'tools')
    last = (r.stdout.strip().splitlines() or ['?'])[-1]
    if r.returncode == 0 and last.startswith(('1 ', '2 ', '3 ', '4 ', '5 ', '6 ', '7 ', '8 ', '9 ')) or (r.returncode == 0 and last[:1].isdigit() and not last.startswith('0 ')): done.append(name)
    else:
        for p in (out, fx):
            if p.exists(): p.unlink()
    print(name, last, flush=True)
lines = ['using Northwind;', '', 'public partial class TestRunner', '{', '    /// <summary>The gaps of LE:1 translated one by one by tools/xlate_gaps.py (each with its own stubs).</summary>', '    private void BlockPortGapChecks()', '    {']
if a.prefix != 'G' and registry.exists():   # a later pass keeps the sets of the earlier ones
    kept = [l for l in registry.read_text().splitlines() if l.strip().startswith('BlockPortCheck(')]
    lines += kept
for n in done: lines.append(f'        BlockPortCheck("{n}", "res://tests/fixtures/block-{n.lower()}.json", OriginalBlock{n}.Run, OriginalBlock{n}.Addresses);')
lines += ['    }', '}']
(root / 'tests/BlockPortGapChecks.cs').write_text('\n'.join(lines) + '\n')
print(len(done), 'sets')
