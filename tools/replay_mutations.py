"""C89. Replay one-bit input mutations using the existing C# comparison methods."""
import argparse
import json
import os
from pathlib import Path
import re
import subprocess
import tempfile

ROOT = Path(__file__).resolve().parents[1]


LIMITED = {'buildcheck', 'builder', 'camp', 'ai-turn', 'ai-plans'}
MASKS = {'enemy-search': 2}
FIELDS = {
    'ai-census': 'previous_gold',
    'ai-turn': 'turn',
    'ai-plans': 'flags',
    'ai-upkeep': 'flags',
    'ai-research': 'random',
    'ai-formations': 'salt',
    'ai-military': 'random',
    'ai-squads': 'salt',
    'ai-squad-steps': 'salt',
    'ai-workers': 'salt',
    'army01-effects': 'tick',
    'builder': 'fail_create',
    'building-frames': 'frame_off',
    'burn': 'f06',
    'camp': 'timer',
    'campaign-flagfit': 'recs[].x',
    'campaign-losses': 'population',
    'campaign-widgets': 'flag',
    'carrier-986': 'f14',
    'carrier-bd1': 'f14',
    'container': 'timer',
    'diplomacy': 'time',
    'effect-pool': 'cx',
    'fauna': 'health',
    'frame-range': 'base',
    'gate-motion': 'f17',
    'items': 'gold',
    'item-use': 'create_zf',
    'lab': 'remaining',
    'mage-cloak': 'charge',
    'name-lookup': 'eax',
    'object-alloc': 'owner',
    'pit': 'frame',
    'quest': 'parameter',
    'save-container': 'fill',
    'enemy-search': 'hostile',
    'tower': 'condition',
    'volcano': 'x',
    'scroll': 'pan',
    'buildcheck': 'hook',
    'participant-stats': 'tick',
}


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
        raise RuntimeError(result.stdout)
    return dict(re.findall(r'^REPLAY (\S+) (.*)$', result.stdout, re.M))


def prepare_project(root):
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
    return fixtures


def check(godot):
    cases = names()
    if not cases or len(cases) != len(set(cases)):
        raise ValueError('Missing or duplicate replay names')
    baseline = run(godot, ROOT, False)
    if set(cases) != set(baseline) or any(not re.fullmatch(r'PASS [1-9]\d*', v) for v in baseline.values()):
        raise ValueError(baseline)
    with tempfile.TemporaryDirectory(prefix='northwind-replay-') as tmp:
        root = Path(tmp)
        fixtures = prepare_project(root)
        for path in (ROOT/'tests/fixtures').iterdir():
            dest = fixtures/path.name
            if path.stem not in cases or path.suffix != '.json':
                dest.symlink_to(path)
                continue
            doc = json.loads(path.read_bytes())
            rows = doc['cases']
            if path.stem in LIMITED:
                rows = rows[:100]
            field = FIELDS.get(path.stem, 'seed')
            parent, _, key = field.rpartition('[].')
            for row in rows:
                for record in row[parent] if parent else [row]:
                    record[key] ^= MASKS.get(path.stem, 1)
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
