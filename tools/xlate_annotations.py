#!/usr/bin/env python3
"""Rewrite the records `le1-block-*` of data/reverse_engineering/annotations.json from the fixtures tests/fixtures/block-*.json of tools/xlate_x86.py (the ranges are the exact byte spans of the
translated instructions). The records are cut from the first `le1-block-` record to the end of the file and written again as text (the rest of the file is not reformatted).
  python tools/xlate_annotations.py [--sets pixel,start,...] [--out file]"""
import argparse
import glob
import json
from pathlib import Path

ap = argparse.ArgumentParser(); ap.add_argument('--sets'); ap.add_argument('--out', type=Path); a = ap.parse_args()
root = Path(__file__).resolve().parent.parent; src = root / 'data/reverse_engineering/annotations.json'; t = src.read_text()
i = t.find('"id": "le1-block-')
if i >= 0:
    j = t.rfind('\n    {', 0, i); t = t[:j].rstrip()
    assert t.endswith('},') or t.endswith('}')
    t = t.rstrip(',') + ','
else:
    assert t.endswith('\n    }\n  ]\n}\n'); t = t[:-len('\n  ]\n}\n')] + ','
want = set(a.sets.split(',')) if a.sets else None
NOTES = {'pixel': '12E12..1E133', 'start': '0..2F03', 'load': '2F1B..3D40', 'save': 'F8E1..10075', 'beacon': '103EC..10AD2'}
lim = ('Generated one statement per instruction and verified in Unicorn on 24 inputs per procedure (registers, CF/ZF/SF/OF, memory writes, calls, interrupts); calls to procedures that are not translated, '
       'indirect calls/jumps and INT are recorded stubs; memory is a fixed function of the address (the stack region is zero and not logged); ZF/SF after MUL/IMUL and OF after a shift by more than one bit follow the oracle (QEMU); DF is assumed clear')
recs = []
for f in sorted(glob.glob(str(root / 'tests/fixtures/block-*.json'))):
    n = Path(f).stem[len('block-'):]
    if want is not None and n not in want: continue
    cls = n.capitalize() if not (n.startswith('g') and len(n) > 1 and all(c in '0123456789abcdef' for c in n[1:])) else 'G' + n[1:].upper()
    fx = json.loads(Path(f).read_text()); rs = []
    for s, e in sorted(fx['ranges']):
        if rs and s <= rs[-1][1]: rs[-1][1] = max(rs[-1][1], e)
        else: rs.append([s, e])
    for s, e in rs:
        d = {'id': f'le1-block-{n}-{s:x}', 'module': 'LE:1', 'start': s, 'end': e, 'name': 'Procedures translated from the original instructions (xlate_x86.py)', 'classification': 'code', 'status': 'ported',
             'evidence': ['docs/block-translation.md', f'tests/fixtures/block-{n}.json', 'tools/xlate_x86.py', 'tests/BlockPortChecks.cs'], 'implementation': [f'scripts/OriginalBlock{cls}.cs', 'scripts/X86Runtime.cs'], 'limitations': lim}
        recs.append('    ' + json.dumps(d, ensure_ascii=False, indent=2).replace('\n', '\n    '))
out = t + '\n' + ',\n'.join(recs) + '\n  ]\n}\n'
json.loads(out); (a.out or src).write_text(out)
tot = 0; cur = None; reg = json.loads(out)['regions']
for s, e in sorted((r['start'], r['end']) for r in reg if r['module'] == 'LE:1' and r['status'] == 'ported'):
    if cur and s <= cur[1]: cur[1] = max(cur[1], e)
    else:
        if cur: tot += cur[1] - cur[0]
        cur = [s, e]
tot += cur[1] - cur[0]; print(len(recs), 'records;', tot, 'bytes', round(tot / 146882 * 100, 2), '%')
