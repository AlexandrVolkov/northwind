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


def index(data=ROOT / 'data'):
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
    return dict(format_version=1, encoding='cp866', scope=['episode names', 'victory scroll', 'DAT names and command labels'],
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
    parser.add_argument('--game', type=Path)
    parser.add_argument('--output', type=Path, default=ROOT/'data/strings.json')
    args = parser.parse_args()
    result = index()
    if args.game:
        verify(args.game, result)
    args.output.write_text(json.dumps(result, ensure_ascii=False, indent=2)+'\n', encoding='utf8')
