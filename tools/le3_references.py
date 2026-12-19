"""Index LE:1 address operands relocated into LE:3 in the original NORWIND.EXE."""
import argparse
from collections import defaultdict
import hashlib
import json
from pathlib import Path
import struct

from analyze_executable import EXE_SHA256, INNER_MZ, read_le_objects


def references(raw, le, objects):
    def u32(at):
        return struct.unpack_from('<I', raw, le+at)[0]

    size, pages, records = u32(0x28), u32(0x68), le+u32(0x6c)
    if size != 4096:
        raise ValueError('Unexpected page size')
    code = objects[0]['payload']
    sites = defaultdict(set)
    for page in range(len(objects[0]['pages'])):
        pos = records+u32(pages+page*4)
        end = records+u32(pages+page*4+4)
        if not records <= pos <= end <= len(raw):
            raise ValueError('Invalid page bounds')
        while pos < end:
            kind, flags, delta, obj = struct.unpack_from('<BBhB', raw, pos)
            if (kind, flags, obj) not in {(2, 0, 2), (7, 0, 1), (7, 16, 1),
                                          (7, 0, 2), (7, 0, 3)}:
                raise ValueError(f'Unexpected fixup at {pos:X}')
            pos += 5
            if kind == 2:
                continue
            target = struct.unpack_from('<I' if flags else '<H', raw, pos)[0]
            pos += 4 if flags else 2
            if obj != 3:
                continue
            source = page*size+delta
            if not -3 <= delta < size or source < 0 or target >= objects[2]['size']:
                raise ValueError('Invalid LE:3 reference')
            if code[source:source+4] != struct.pack('<I', target):
                raise ValueError(f'Operand mismatch at {source:X}')
            if page in sites[source, target]:
                raise ValueError('Duplicate fixup on same page')
            sites[source, target].add(page)
        if pos != end:
            raise ValueError('Truncated fixup')
    result = defaultdict(list)
    for (source, target), found in sorted(sites.items()):
        if found != {source//size, (source+3)//size}:
            raise ValueError('Missing split fixup')
        result[target].append(source)
    return dict(result)


def report(refs, excluded=()):
    yield '# Адресные поправки LE:1 → LE:3'
    yield ''
    yield 'Слева указано смещение в LE:3, справа адреса начала четырёхбайтовых операндов'
    yield 'в LE:1. Повторные записи на границах страниц объединены. Поправка сама по себе'
    yield 'не определяет размер объекта, вид доступа или достижимость кода.'
    yield ''
    yield '| LE:3 | Число | LE:1 |'
    yield '|---|---:|---|'
    for target in sorted(refs.keys()-set(excluded), key=lambda t: (-len(refs[t]), t)):
        sites = refs[target]
        yield f'| {target:04X} | {len(sites)} | '+', '.join(f'{s:05X}' for s in sites)+' |'


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--game', type=Path, required=True)
    parser.add_argument('--unreviewed', action='store_true')
    args = parser.parse_args()
    raw = (args.game/'NORWIND.EXE').read_bytes()
    if hashlib.sha256(raw).hexdigest() != EXE_SHA256:
        raise ValueError('Unexpected NORWIND.EXE')
    refs = references(raw, *read_le_objects(raw, INNER_MZ))
    excluded = set()
    if args.unreviewed:
        path = Path(__file__).resolve().parents[1]/'data/reverse_engineering/annotations.json'
        for row in json.loads(path.read_text())['regions']:
            if row['module'] == 'LE:3' and row['status'] != 'unreviewed':
                excluded.update(range(row['start'], row['end']))
    print('\n'.join(report(refs, excluded)))


if __name__ == '__main__':
    main()
