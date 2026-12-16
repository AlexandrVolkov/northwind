"""C89. Replay one-bit input mutations using the existing C# comparison methods."""
import argparse
import json
import os
from pathlib import Path
import re
import subprocess
import tempfile

ROOT = Path(__file__).resolve().parents[1]


FIELDS = {'buildcheck': 'hook', 'participant-stats': 'tick'}


def names():
    source = (ROOT/'tests/ReplayMutationChecks.cs').read_text()
    return re.findall(r'\("([a-z0-9-]+)", \w+Checks\)', source)


def run(godot, directory, altered):
    args = [str(godot), '--headless', '--path', str(directory), 'tests/TestRunner.tscn', '--', 'replay-audit']
    if altered:
        args.append('altered')
    result = subprocess.run(args, stdout=subprocess.PIPE, stderr=subprocess.STDOUT, text=True,
                            env={**os.environ, 'CHECK_CONTINUE': '0'}, timeout=300)
    if result.returncode:
        raise RuntimeError(result.stdout[-2000:])
    return dict(re.findall(r'^REPLAY (\S+) (.*)$', result.stdout, re.M))


def check(godot):
    cases = names()
    if not cases or len(cases) != len(set(cases)):
        raise ValueError('Missing or duplicate replay names')
    baseline = run(godot, ROOT, False)
    if set(cases) != set(baseline) or any(not re.fullmatch(r'PASS [1-9]\d*', v) for v in baseline.values()):
        raise ValueError(baseline)
    with tempfile.TemporaryDirectory(prefix='northwind-replay-') as tmp:
        root = Path(tmp)
        for name in ('project.godot', 'scripts', 'assets', 'data', 'scenes'):
            if (ROOT/name).exists():
                (root/name).symlink_to(ROOT/name)
        (root/'.godot').mkdir()
        for name in ('mono', 'imported', 'uid_cache.bin', 'global_script_class_cache.cfg'):
            (root/'.godot'/name).symlink_to(ROOT/'.godot'/name)
        fixtures = root/'tests/fixtures'
        fixtures.mkdir(parents=True)
        for path in (ROOT/'tests').iterdir():
            if path.is_file():
                (root/'tests'/path.name).symlink_to(path)
        for path in (ROOT/'tests/fixtures').iterdir():
            dest = fixtures/path.name
            if path.stem not in cases or path.suffix != '.json':
                dest.symlink_to(path)
                continue
            doc = json.loads(path.read_bytes())
            for row in doc['cases']:
                row[FIELDS.get(path.stem, 'seed')] ^= 1
            dest.write_text(json.dumps(doc, separators=(',', ':')))
        altered = run(godot, root, True)
        for name in cases:
            print(name, altered.get(name, 'MISSING'))
        missed = [n for n in cases if not altered.get(n, '').startswith('REJECT ')]
        if missed:
            raise ValueError(missed)


if __name__ == '__main__':
    parser = argparse.ArgumentParser()
    parser.add_argument('--godot', type=Path, required=True)
    check(parser.parse_args().godot.resolve())
