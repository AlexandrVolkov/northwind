"""C81. Sweep both nibbles of +2D through the real 9210 and OriginalUnitMotion."""
import argparse
import json
import os
from pathlib import Path
import subprocess
import tempfile
from unittest.mock import patch

from replay_mutations import prepare_project
import verify_unit_motion as motion


def sweep(game, godot):
    samples = motion.cases()
    with tempfile.TemporaryDirectory(prefix='motion-') as tmp:
        fixtures = prepare_project(Path(tmp))
        path = fixtures / 'unit-motion.json'
        # The existing C# runner requires exactly eight distinct current states per run.
        for start in (0, 8):
            rows = []
            for state in range(start, start + 8):
                for request in range(16):
                    for flag in (0, 128):
                        for timer in (0, 1, 2):
                            sample = samples[(16 * state + request) * 3 + timer]
                            rows.append(dict(sample, cur=state, req=request, flag17=flag, f26=timer))
            with patch.object(motion, 'cases', return_value=rows):
                doc = motion.generate(game)
            for altered in (False, True):
                if altered:
                    rows[0]['flag17'] ^= 128
                path.write_text(json.dumps(doc))
                result = subprocess.run(
                    [str(godot), '--headless', '--path', tmp, 'tests/TestRunner.tscn',
                     '--', 'motion-dispatch'], stdout=subprocess.PIPE, stderr=subprocess.STDOUT,
                    text=True, timeout=90, env={**os.environ, 'CHECK_CONTINUE': '0'})
                expected = 'Motion: first mismatch ' + ('0\n' if altered else '-1\n')
                if expected not in result.stdout or bool(result.returncode) != altered:
                    raise RuntimeError(result.stdout)
                if altered and 'Unit motion machine LE:1 9210' not in result.stdout:
                    raise RuntimeError(result.stdout)
            print(start, len(rows), doc['results']['motion']['sha256'], 'mutation rejected')


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--game', type=Path, required=True)
    parser.add_argument('--godot', type=Path, required=True)
    args = parser.parse_args()
    sweep(args.game, args.godot.resolve())
