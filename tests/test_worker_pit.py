"""«Вырыть яму» (docs/worker-orders.md): the template of the button and the one of the state 5 are Skirmish.PitTemplate."""
import json
import os
import re
import struct
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
SABOTAGES = (
    (0xde8d, b"\x39\x04\x56", b"\x39\x04\x16"),   # the third plane is not read
    (0xdea6, b"\x75\x1d", b"\x90\x90"),   # the bytes of the property are not compared
    (0xdea8, b"\xc0\xc0\x04", b"\x90\x90\x90"),   # the halves are not turned
    (0xdebb, b"\x8d\x34\x6e", b"\x8d\x34\x2e"),   # the row step without the bug of the original
)


class WorkerPitTests(unittest.TestCase):
    def setUp(self):
        game = os.environ.get("NORTHWIND_GAME")
        if not game or not (Path(game) / "ARMY__02.WRK").exists():
            self.skipTest("NORTHWIND_GAME not set")
        self.wrk = (Path(game) / "ARMY__02.WRK").read_bytes()
        source = (ROOT / "scripts" / "SkirmishWorkerPit.cs").read_text(encoding="utf-8")
        self.ported = int(re.search(r"public const byte PitTemplate = (\d+);", source).group(1))

    def test_button_template(self):
        # The answer of the script 7F5 to AH = 6: mov edx, 4; call $+5; pop eax; add edx, eax; ret. 51AC: AL = [EDX + 4 * (slot - 4) + 7], slot 5.
        answer = bytes.fromhex("ba04000000e8000000005803d0c3")
        at = self.wrk.index(answer, 0x7F5)
        self.assertLess(at, 0x841)
        edx = at + 10 + 4
        self.assertEqual(edx, 0x841)
        self.assertEqual(self.wrk[edx + 4 + 7], self.ported)

    def test_place_fixture_is_fresh(self):
        try:
            import unicorn  # noqa: F401
        except ImportError:
            self.skipTest("unicorn not installed")
        import subprocess
        import sys
        run = subprocess.run([sys.executable, str(ROOT / "tools/verify_pit_place.py"), "--game", os.environ["NORTHWIND_GAME"], "--check"], capture_output=True, text=True)
        self.assertEqual(run.returncode, 0, run.stdout + run.stderr)

    def test_place_sabotages(self):
        """Broken instructions of DE0C must change the answers of the fixture (the row step, the third plane, the turn of the halves of the property)."""
        try:
            import unicorn  # noqa: F401
        except ImportError:
            self.skipTest("unicorn not installed")
        import sys
        sys.path.insert(0, str(ROOT / "tools"))
        from verify_pit_place import CODE, PitPlace
        cases = json.loads((ROOT / "tests/fixtures/pit-place.json").read_text(encoding="utf-8"))["cases"]
        for site, old, new in SABOTAGES:
            host = PitPlace(Path(os.environ["NORTHWIND_GAME"]))
            self.assertEqual(bytes(host.cpu.mem_read(CODE + site, len(old))), old, hex(site))
            host.cpu.mem_write(CODE + site, new)
            self.assertGreater(sum(host.run(c) != c["free"] for c in cases), 0, hex(site))

    def test_frames_of_the_atlas(self):
        import json
        frames = {f["frame"] for f in json.loads((ROOT / "assets/imported/battle_frames.json").read_text(encoding="utf-8"))["frames"]
                  if f["template_file"] == "ARMY__02.DAT" and f["template_index"] == self.ported}
        template = bytes.fromhex(json.loads((ROOT / "assets/imported/templates.json").read_text(encoding="utf-8"))["armies"]["ARMY__02.DAT"]["templates"][self.ported]["raw_record_hex"])
        base = struct.unpack_from("<H", template, 0x48)[0]
        self.assertEqual(frames, set(range(base, base + 0x30)))   # 16 frames for each of the three grounds of 81D9


if __name__ == "__main__":
    unittest.main()
