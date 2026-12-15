"""C85. Index known CP866 fields by source and byte offset."""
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
    for record in victory['records']:
        add('LE:3', record['text_le3'], record['text'].encode('cp866'))
    return dict(format_version=1, encoding='cp866', scope=['episode names', 'victory scroll'],
                strings=[rows[key] for key in sorted(rows)])


if __name__ == '__main__':
    (ROOT / 'data/strings.json').write_text(json.dumps(index(), ensure_ascii=False, indent=2)+'\n', encoding='utf8')
