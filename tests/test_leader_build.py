"""The leader's state 4 (ARMY__02.WRK 1197) founds the template that Skirmish.LeaderBuildTemplate names."""
import os
import re
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]


class LeaderBuildTests(unittest.TestCase):
    def test_wrk_byte_after_the_call_is_the_ported_template(self):
        game = os.environ.get("NORTHWIND_GAME")
        if not game:
            self.skipTest("NORTHWIND_GAME not set")
        wrk = Path(game) / "ARMY__02.WRK"
        if not wrk.exists():
            self.skipTest("ARMY__02.WRK not found")
        data = wrk.read_bytes()
        # 1197: mov edx, 6; call fs:[51h]; and byte [esi+0Fh], 0EFh; jmp 1182
        self.assertEqual(data[0x1197:0x11A8].hex(), "ba060000006467ff16510080660fefebda")
        # AFDB: EDX += return address (11A2), then the WRK branch AFED adds 7 and reads AL = [EDX]
        index = data[0x11A2 + 6 + 7]
        source = (ROOT / "scripts" / "SkirmishAi.cs").read_text(encoding="utf-8")
        ported = int(re.search(r"public const byte LeaderBuildTemplate = (\d+);", source).group(1))
        self.assertEqual(index, ported)


if __name__ == "__main__":
    unittest.main()
