#!/usr/bin/env python3
"""Extract the effect tables of ARMY__00..03.DAT into tests/fixtures/effect-types.json.
After the templates (a word N, then N bytes) the .DAT holds the effect table of 7-byte entries (w, h, script dword relative to the WRK base, mode); the loader
(NORWIND.EXE 3599..359E, 35B9..35BF) stores the table in the army record +0Dh and the WRK base in +9; 9727 (FS:19) starts the script
[[army+0Dh] + 7*type + 2] + [army+9]. The table ends where the text of the file begins (a script above FFFFh or a mode above 6)."""
import hashlib
import json
from pathlib import Path
import struct
import sys

game = Path(sys.argv[1] if len(sys.argv) > 1 else '/opt/game/install/Program_Executable_Files')
out = {'source': __doc__.strip().splitlines()[0], 'armies': {}, 'sha256': {}}
for army in range(4):
    name = f'ARMY__{army:02d}.DAT'
    data = (game / name).read_bytes()
    table = 2 + struct.unpack_from('<H', data, 0)[0]
    entries = []
    while table + 7 * len(entries) + 7 <= len(data):
        entry = data[table + 7 * len(entries):table + 7 * len(entries) + 7]
        script = struct.unpack_from('<I', entry, 2)[0]
        if script > 0xffff or entry[6] > 6:
            break
        entries.append([entry[0], entry[1], script, entry[6]])
    out['armies'][str(army)] = entries
    out['sha256'][name] = hashlib.sha256(data).hexdigest()
Path('tests/fixtures/effect-types.json').write_text(json.dumps(out, indent=1) + '\n')
