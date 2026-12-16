"""C85. Index known CP866 fields by source and byte offset."""
import argparse
import hashlib
import json
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]


def episode_bytes(episode):
    raw = bytearray([episode['width'], episode['height'], *episode['header_tail']])
    for p in episode['people']:
        raw.extend(p['name'].encode('cp866').ljust(20, b'\xff'))
        raw.extend(p['start_area'])
    for row in episode['area_ids']:
        raw.extend(row)
    raw.extend(episode['preload_ids'])
    if hashlib.sha256(raw).hexdigest() != episode['source_sha256']:
        raise ValueError('EPI reconstruction differs from original')
    return bytes(raw)


def field(raw):
    text = bytearray()
    styles = []
    pos = 0
    while pos < len(raw):
        if raw[pos] == 0x7e:
            if pos + 1 == len(raw):
                raise ValueError('Incomplete style pair')
            styles.append(dict(offset=pos, value=raw[pos+1]))
            pos += 2
        else:
            text.append(raw[pos])
            pos += 1
    return dict(length=len(raw), text=text.decode('cp866'), styles=styles)


def encode_field(row):
    raw = bytearray(row['text'].encode('cp866'))
    previous = -2
    for style in row['styles']:
        pos = style['offset']
        if pos < previous + 2 or pos > len(raw):
            raise ValueError('Invalid style offset')
        raw[pos:pos] = bytes([0x7e, style['value']])
        previous = pos
    if len(raw) != row['length']:
        raise ValueError('Invalid text length')
    return bytes(raw)


def armies(root=ROOT):
    return json.loads((root / 'assets/imported/templates.json').read_bytes())['armies']


def terminated(data, start, end, terminator):
    """Bounded records. A style value can equal the terminator."""
    p = start
    while p < end:
        if data[p] == terminator:
            if p != start:
                yield start, data[start:p]
            start = p + 1
        p += 2 if data[p] == 0x7e else 1
    if start != end:
        raise ValueError(f'Unterminated string at {start:X}')


def executable_strings(exe):
    from analyze_executable import INNER_MZ, EXE_SHA256, read_le_objects
    if hashlib.sha256(exe).hexdigest() != EXE_SHA256:
        raise ValueError('Unknown EXE')
    code, _, ds = (o['payload'] for o in read_le_objects(exe, INNER_MZ)[1])
    yield 'LE:1', 0x1ce, code[0x1ce:code.index(b'\x8d', 0x1ce)]
    for addr in (0x242, 0x14ab, 0x1547):
        yield 'LE:1', addr, code[addr:code.index(0, addr)]
    # Diplomacy: count byte at the start of each group, not part of the text.
    # Some extra strings between groups have no direct type pointer.
    for addr, text in terminated(ds, 0x1a56, 0x3b27, 255):
        if 1 <= text[0] <= 4:
            addr += 1
            text = text[1:]
        yield 'LE:3', addr, text
    for a, b in [(0x438, 0x44b), (0x4b7, 0x4f0), (0x3b4e, 0x3b5d), (0x3b84, 0x3b94),
                 (0x3bbb, 0x3bcc), (0x3bf3, 0x3c01), (0x4515, 0x466e), (0x6a49, 0x6a76), (0x9fe5, 0xa01e),
                 (0xb673, 0xb70b), (0xb8bb, 0xb8c4), (0xc953, 0xc9cd), (0xc9fd, 0xca0e),
                 (0xd062, 0xd949), (0xdc3a, 0xdc9c), (0xe776, 0xe78e)]:
        for addr, text in terminated(ds, a, b, 255):
            yield 'LE:3', addr, text
    for a, b in [(0x911e, 0x9135), (0x9fa9, 0x9fbf), (0xa01e, 0xa06c), (0xec8f, 0xecfc)]:
        for addr, text in terminated(ds, a, b, 0):
            yield 'LE:3', addr, text
    yield "LE:3", 0x6a76, ds[0x6a76:0x6a86]  # 13BC5 indexes a 16-byte alphabet.
    for a in [0x7a3, 0x416a, 0x488a, 0x4cd6, 0x539e, 0x57ea, 0x5e69, 0x62b5,
              0x6bc6, 0x9932, 0xb8cd]:
        yield 'LE:3', a, ds[a:ds.index(0, a)]


def index(data=ROOT / 'data', exe=None):
    episodes = json.loads((data / 'original_episodes.json').read_bytes())['episodes']
    victory = json.loads((data / 'original_victory_scroll.json').read_bytes())
    rows = {}

    def add(source, offset, raw):
        item = dict(source=source, offset=offset, **field(raw))
        if rows.setdefault((source, offset), item) != item:
            raise ValueError('Conflicting fields at the same address')

    for name, episode in episodes.items():
        raw = episode_bytes(episode)
        for start in range(6, 358, 22):
            value = raw[start:start+20].split(b'\xff', 1)[0]
            if value:
                add(name, start, value)
    for name, army in armies(data.parent).items():
        for template in army['templates']:
            add(name, template['name_offset'], template['name'].encode('cp866'))
            for cmd in template['commands']:
                if not cmd['present']:
                    continue
                raw = bytes.fromhex(cmd['raw_tooltip_hex'])
                if raw[-1] != 255 or field(raw[2:-1])['text'] != cmd['label']:
                    raise ValueError('Invalid tooltip')
                add(name, cmd['tooltip_offset']+2, raw[2:-1])
    for record in victory['records']:
        add('LE:3', record['text_le3'], record['text'].encode('cp866'))
    if exe is not None:
        for name, address, raw in executable_strings(exe):
            add(name, address, raw)
    return dict(format_version=1, encoding='cp866', scope=['episode names', 'victory scroll', 'DAT names and command labels'] + (['LE:1 runtime', 'LE:3 dialogue, interface and resources'] if exe is not None else []),
                strings=[rows[key] for key in sorted(rows)])


def verify(game, result):
    from analyze_executable import INNER_MZ, EXE_SHA256, read_le_objects
    from import_game import decode_templates
    exe = (game / 'NORWIND.EXE').read_bytes()
    if hashlib.sha256(exe).hexdigest() != EXE_SHA256:
        raise ValueError('Unknown EXE')
    sources = {f'LE:{i}': o['payload'] for i, o in enumerate(read_le_objects(exe, INNER_MZ)[1], 1)}
    for name, army in armies().items():
        raw = sources[name] = (game / name).read_bytes()
        expected = [{k: v for k, v in t.items() if k != 'preview'} for t in army['templates']]
        if decode_templates(raw)['templates'] != expected:
            raise ValueError(name)
    for row in result['strings']:
        name = row['source']
        if name not in sources:
            sources[name] = (game / name).read_bytes()
        raw = encode_field(row)
        start = row['offset']
        if sources[name][start:start+len(raw)] != raw:
            raise ValueError((name, start))


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--game', type=Path, required=True)
    parser.add_argument('--output', type=Path, default=ROOT/'data/strings.json')
    args = parser.parse_args()
    result = index(exe=(args.game/'NORWIND.EXE').read_bytes())
    verify(args.game, result)
    args.output.write_text(json.dumps(result, ensure_ascii=False, indent=2)+'\n', encoding='utf8')
