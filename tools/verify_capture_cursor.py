#!/usr/bin/env python3
"""C106: 18 native mode-6 cursor outcomes, including absent targets and no hover."""
import argparse
import hashlib
import json
from pathlib import Path
from verify_order_capture import CaptureOracle


def cases():
    vectors = [(False, 0, 1), (False, 0x10, 1),
               (True, 0, 1), (True, 1, 1), (True, 2, 1), (True, 3, 1), (True, 8, 1),
               (True, 0x10, 1), (True, 0x11, 1), (True, 0x12, 1), (True, 0x13, 1),
               (True, 0x14, 1), (True, 0xff, 1), (True, 0x10, 9), (True, 0x12, 9),
               (True, 0x10, 0), (True, 0x10, 16), (True, 0x10, 25)]
    return [dict(grouped=1, scheme=2, group=37, kind=kind, buttons=buttons, target=target,
                 salt=i * 7, slot=0x58, scan=0) for i, (target, kind, buttons) in enumerate(vectors)]


def generate(game):
    oracle = CaptureOracle(game)
    all_cases = cases()
    digest = hashlib.sha256()
    for c in all_cases:
        output = oracle.execute(c)
        c.update(frames_raw=oracle.last_cursor, hotspot_raw=oracle.last_hotspot,
                 sha256_prefix=hashlib.sha256(output).hexdigest()[:10])
        digest.update(output)
    from analyze_executable import EXE_SHA256
    return dict(format_version=1, source_sha256=EXE_SHA256, cases=all_cases,
                results=dict(case_count=len(all_cases), sha256=digest.hexdigest()))


if __name__ == '__main__':
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument('--game', type=Path, required=True)
    p.add_argument('--fixture', type=Path, required=True)
    a = p.parse_args(); fixture = generate(a.game)
    a.fixture.write_text(json.dumps(fixture) + '\n', encoding='utf-8')
    print(json.dumps(fixture['results']))
