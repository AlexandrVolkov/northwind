"""Protect the four loader procedures lost when G37CC was regenerated."""
import json
import os
from pathlib import Path
import subprocess
import sys
import tempfile
import unittest

ROOT = Path(__file__).resolve().parents[1]


@unittest.skipUnless(os.environ.get('NORTHWIND_GAME'), 'needs original GAME directory')
class ScenarioAssetsRestore(unittest.TestCase):
    def test_original_fixture(self):
        with tempfile.TemporaryDirectory() as folder:
            fixture = Path(folder)/'fixture.json'
            result = subprocess.run([sys.executable, str(ROOT/'tools/xlate_x86.py'),
                '--game', os.environ['NORTHWIND_GAME'], '--name', 'ScenarioAssets',
                '--start', '37CC', '--end', '3C08', '--out', str(Path(folder)/'port.cs'),
                '--fixture', str(fixture), '--exclude', '37CC', '390E', '3AAB'],
                cwd=ROOT, text=True, capture_output=True, timeout=60)
            self.assertEqual(result.returncode, 0, result.stdout+result.stderr)
            actual = json.loads(fixture.read_text())
            expected = json.loads((ROOT/'tests/fixtures/block-scenario-assets.json').read_text())
            self.assertEqual(actual, expected)
            self.assertEqual(actual['addresses'], [0x37f5, 0x3a75, 0x3a8d, 0x3b23])
            self.assertEqual(actual['inputs'], 24)
