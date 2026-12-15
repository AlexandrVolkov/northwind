"""C81. List conservative LE:1 gaps after merging overlapping claims."""
import hashlib
import json
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]


def report(root=ROOT):
    summary = json.loads((root / 'docs/assembly-coverage.json').read_bytes())
    raw = (root / 'data/reverse_engineering/annotations.json').read_bytes()
    if hashlib.sha256(raw).hexdigest() != summary['annotation_sha256']:
        raise ValueError('Run assembly_database.py sync first')
    claims = {r['id']: r for r in json.loads(raw)['regions']}
    module = next(m for m in summary['modules'] if m['module'] == 'LE:1')
    gaps = [r for r in module['regions'] if r['status'] in ('partial', 'unreviewed')]
    size = sum(r['end'] - r['start'] for r in gaps)
    expected = sum(module['byte_status'].get(k, 0) for k in ('partial', 'unreviewed'))
    if size != expected:
        raise ValueError('Incomplete LE:1 partition')
    yield '# C81. Остаток LE:1'
    yield ''
    yield f'Всего {len(gaps)} диапазонов, {size} байт. Правая граница исключена.'
    yield 'Статус отражает наименее полную запись. Пересечение с ported требует проверки ограничений обеих записей до изменения статуса.'
    yield ''
    yield 'Воспроизведение через `python tools/le1_remaining.py > docs/c81-le1.md` после sync.'
    yield ''
    yield '| LE:1 | Байт | Статус | Запись | Перекрытие ported |'
    yield '|---|---:|---|---|---|'
    for r in sorted(gaps, key=lambda r: (r['start'] - r['end'], r['start'])):
        def ids(status):
            return ', '.join(f'`{key}`' for key in r['claims'] if claims[key]['status'] == status) or '—'
        a, b = r['start'], r['end']
        yield f"| {a:X}..{b:X} | {b-a} | {r['status']} | {ids('partial')} | {ids('ported')} |"
    yield ''
    yield '## Ограничения по реестру'
    for key in dict.fromkeys(k for r in gaps for k in r['claims'] if claims[k]['status'] == 'partial'):
        yield ''
        yield f"- **{key}**. {claims[key]['limitations']}"


if __name__ == '__main__':
    print('\n'.join(report()))
