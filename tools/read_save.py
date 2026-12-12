#!/usr/bin/env python3
"""Reader of the save container of the original game (docs/save-format.md, LE:1 F8E1..FA88).

The file is: dword N, then N records of (dword size, dword key, size bytes of data). The key is a dword: the low word is the record type
(0x11 the game state, 0x99 the slot header), the high word two bytes of DS:1CC7/1CC8.
The game state record (type 0x11) is the nine blocks of docs/save-format.md; their sizes depend on the header of the record.
"""
import argparse
import struct
import sys
from pathlib import Path

TYPE_STATE = 0x11
TYPE_SLOT_HEADER = 0x99
TYPE_PORT_SKIRMISH = 0x7001  # the skirmish of the port by replay (scripts/SkirmishReplay.cs, docs/port-saves.md)
STATE_HEADER_BYTES = 0xf9d  # block 1: header and participants (DS:[696])


def read_records(data):
    """The records of a container: a list of (key, offset of the data, data)."""
    if len(data) < 4:
        raise ValueError('The file is shorter than the count of records')
    (count,) = struct.unpack_from('<I', data, 0)
    pos, records = 4, []
    for index in range(count):
        if pos + 8 > len(data):
            raise ValueError(f'Record {index}: the header is cut off')
        size, key = struct.unpack_from('<II', data, pos)
        pos += 8
        if pos + size > len(data):
            raise ValueError(f'Record {index}: {size} bytes of data run past the end of the file')
        records.append((key, pos, data[pos:pos + size]))
        pos += size
    return records


def write_records(records):
    """The container of (key, data) records (the inverse of read_records)."""
    out = bytearray(struct.pack('<I', len(records)))
    for key, body in records:
        out += struct.pack('<II', len(body), key)
        out += body
    return bytes(out)


def split_state(body):
    """The nine blocks of the game state record by the sizes of docs/save-format.md; returns a dict of the blocks and the sizes found in the header."""
    if len(body) < 0x4d:
        raise ValueError('The state record is shorter than its header (4Dh bytes)')
    width, height = body[0x22], body[0x23]
    segments, armies, participants = body[0x2c], body[0x2d], body[0x2e]
    sizes = [('header', STATE_HEADER_BYTES), ('fog', width * width), ('cells', 4 * width * width), ('planes', 12 * width * width),
             ('pool', segments * 0x10000), ('routes', segments * 0x2000), ('storage', 0x8000), ('participants', participants * 0x1a35)]
    blocks, pos = {}, 0
    for name, size in sizes:
        blocks[name] = body[pos:pos + size]
        pos += size
    blocks['armies'] = body[pos:]
    return {'width': width, 'height': height, 'segments': segments, 'army_tables': armies, 'participants': participants, 'blocks': blocks,
            'complete': all(len(blocks[n]) == s for n, s in sizes)}


def split_slot_header(body, trees=None):
    """The slot header (type 0x99): the 19h-byte header at DS:1F45, 200h bytes of text and [6C9] copies of the development tree of 841h bytes."""
    if len(body) < 0x19 + 0x200:
        raise ValueError('The slot header record is shorter than 219h bytes')
    header, text, rest = body[:0x19], body[0x19:0x219], body[0x219:]
    count = trees if trees is not None else len(rest) // 0x841
    return {'participant': header[0], 'dword_1cad': struct.unpack_from('<i', header, 1)[0], 'dword_1cb1': struct.unpack_from('<I', header, 5)[0],
            'bytes_1cb5': header[9:0x19], 'text': text, 'trees': [rest[i * 0x841:(i + 1) * 0x841] for i in range(count)], 'trailing': len(rest) - count * 0x841}


def describe(path):
    data = Path(path).read_bytes()
    lines = []
    for key, offset, body in read_records(data):
        kind = key & 0xffff
        label = {TYPE_STATE: 'game state', TYPE_SLOT_HEADER: 'slot header', TYPE_PORT_SKIRMISH: 'port skirmish (replay journal)'}.get(kind, 'unknown')
        lines.append(f'key {key:08x} (type {kind:02x}, {label}) at {offset:#x}: {len(body)} bytes')
        if kind == TYPE_SLOT_HEADER:
            slot = split_slot_header(body)
            lines.append(f"  participant {slot['participant']}, trees {len(slot['trees'])}, text {slot['text'].rstrip(bytes(1)).decode('cp866', 'replace')!r}")
        if kind == TYPE_STATE:
            info = split_state(body)
            lines.append(f"  map {info['width']}x{info['height']}, segments {info['segments']}, army tables {info['army_tables']}, "
                         f"participants {info['participants']}, complete {info['complete']}")
    return lines


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('save', type=Path)
    args = parser.parse_args(argv)
    print('\n'.join(describe(args.save)))
    return 0


if __name__ == '__main__':
    sys.exit(main())
