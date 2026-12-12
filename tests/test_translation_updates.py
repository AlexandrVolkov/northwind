"""Incremental generation must keep previously reviewed code and annotations."""
import json
from pathlib import Path
import shutil
import subprocess
import sys
import tempfile
import unittest

ROOT = Path(__file__).resolve().parents[1]


class TranslationUpdateTests(unittest.TestCase):
    def test_generated_annotations_keep_other_work(self):
        with tempfile.TemporaryDirectory() as directory:
            out = Path(directory)/'ledger.json'
            src = ROOT/'data/reverse_engineering/annotations.json'
            before = json.loads(src.read_text(encoding='utf-8'))['regions']
            for args in (['--sets', 'k13d31'], []):
                subprocess.run([sys.executable, ROOT/'tools/xlate_annotations.py', *args, '--out', out],
                               capture_output=True, check=True)
                after = json.loads(out.read_text(encoding='utf-8'))['regions']
                by_id = {entry['id']: entry for entry in after}
                self.assertEqual(len(by_id), len(after))
                for entry in before:
                    if args or not entry['id'].startswith('le1-block-'):
                        self.assertEqual(by_id[entry['id']], entry)
                self.assertIn('AF/PF/IF/DF', by_id['le1-block-k13d31-13d31']['limitations'])

    def test_gap_pass_retains_existing_set_and_manual_checks(self):
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            for folder in ('scripts', 'tools', 'tests/fixtures'):
                (root/folder).mkdir(parents=True)
            shutil.copy(ROOT/'tools/xlate_gaps.py', root/'tools')
            registry = root/'tests/BlockPortGapChecks.cs'
            registry.write_text('    private void BlockPortGapChecks()\n    {\n        EdgeChecks();\n    }\n')
            (root/'tools/xlate_x86.py').write_text(
                'from pathlib import Path\nimport sys\nassert "--ext-flags" in sys.argv\n'
                'Path(sys.argv[sys.argv.index("--out")+1]).write_text("generated")\n'
                'Path(sys.argv[sys.argv.index("--fixture")+1]).write_text(\'{"addresses":[0]}\')\n')
            ledger = root/'ledger.json'
            ledger.write_text('{"regions":[]}')
            command = [sys.executable, root/'tools/xlate_gaps.py', '--game', root, '--annotations', ledger,
                       '--limit', '0x20', '--prefix', 'K', '--ext-flags']
            subprocess.run(command, capture_output=True, check=True)
            generated = registry.read_bytes()
            self.assertIn(b'EdgeChecks();', generated)
            self.assertEqual(generated.count(b'BlockPortCheck("K0"'), 1)
            target = root/'scripts/OriginalBlockK0.cs'
            self.assertEqual(target.read_text(), 'generated')
            target.write_text('reviewed')
            subprocess.run(command, capture_output=True, check=True)
            self.assertEqual(registry.read_bytes(), generated)
            self.assertEqual(target.read_text(), 'reviewed')
