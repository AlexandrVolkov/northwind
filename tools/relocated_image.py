"""The objects of NORWIND.EXE as the loader leaves them in memory: every LE fixup applied for chosen bases.

LE:2 (the globals «DS:») and LE:3 (the tables and the widgets) are different objects with overlapping offsets; the raw code bytes
of LE:1 hold only the offsets. A scenario that uses both needs the relocated operands, or 1F45h of one object lands in the text of the other.
"""
import hashlib
from pathlib import Path
import struct

from analyze_executable import EXE_SHA256, INNER_MZ, read_le_objects


def relocated(game: Path, bases=(0x100000, 0x200000, 0x300000)):
    """Returns the three payloads with the 32-bit offset fixups applied (kind 7); the selector fixups (kind 2) are left out."""
    raw = (Path(game) / 'NORWIND.EXE').read_bytes()
    if hashlib.sha256(raw).hexdigest() != EXE_SHA256:
        raise ValueError('Unexpected NORWIND.EXE')
    le, objects = read_le_objects(raw, INNER_MZ)

    def u32(at):
        return struct.unpack_from('<I', raw, le + at)[0]

    size, pages, records = u32(0x28), u32(0x68), le + u32(0x6c)
    out = [bytearray(o['payload']) for o in objects]
    page = 0
    for index, item in enumerate(objects):
        for local in range(len(item['pages'])):
            pos, end = (records + u32(pages + (page + local + k) * 4) for k in (0, 1))
            while pos < end:
                kind, flags, delta, target_object = struct.unpack_from('<BBhB', raw, pos)
                pos += 5
                if kind == 2:
                    continue
                if kind != 7 or flags not in (0, 16):
                    raise ValueError(f'Unexpected fixup at {pos:X}')
                target = struct.unpack_from('<I' if flags else '<H', raw, pos)[0]
                pos += 4 if flags else 2
                source = local * size + delta
                value = struct.pack('<I', bases[target_object - 1] + target)
                for k in range(4):   # an operand across a page border has a fixup on both pages
                    if 0 <= source + k < len(out[index]):
                        out[index][source + k] = value[k]
        page += len(item['pages'])
    return [bytes(o) for o in out]
