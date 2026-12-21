"""C109: current effective partial bytes, annotation limitations, three dynamic closures.

Read-only inputs; writes only its own explicitly requested JSON/Markdown outputs.
Does not rewrite the older Gemini reports or infer that overlapping ported claims
make an unverified callback or external contract complete.
"""
import argparse
import hashlib
import json
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
CLOSED_IDS = ['cx-c76-01-b01', 'cx-c76-01-bcb', 'cx-c76-01-c98']
FIXTURE = ROOT / 'tests/fixtures/partial-after21.json'
DOC = ROOT / 'docs/partial-after21.md'


def collect(coverage=None, annotation_bytes=None):
    coverage = coverage if coverage is not None else json.loads((ROOT / 'docs/assembly-coverage.json').read_text())
    annotation_bytes = annotation_bytes if annotation_bytes is not None else (ROOT / 'data/reverse_engineering/annotations.json').read_bytes()
    digest = hashlib.sha256(annotation_bytes).hexdigest()
    if coverage['annotation_sha256'] != digest:
        raise ValueError('Coverage is stale: synchronize annotations before generating C109')
    annotations = {r['id']: r for r in json.loads(annotation_bytes)['regions']}
    rows, totals, limitations = [], [], {}
    for module in coverage['modules']:
        name = module['module']
        if name != 'LE:1' and not name.endswith('.WRK'): continue
        count = 0
        for region in module['regions']:
            if region['status'] != 'partial': continue
            ids = [key for key in region['claims'] if annotations[key]['status'] == 'partial']
            if not ids: raise ValueError(f'Partial region without partial evidence: {name}:{region["start"]:X}')
            size = region['end'] - region['start']; count += size
            labels = set()
            for key in ids:
                a = annotations[key]
                text = str(a.get('limitations', '')).lower()
                if key.startswith(('cx-c75-', 'cx-c76-')): labels.add('не сверена динамика косвенной передачи')
                elif any(word in text for word in ['адаптер', 'adapter', 'bridge', 'stub', 'заглуш', 'контракт', 'contract']):
                    labels.add('адаптер / внешний контракт в пометке')
                elif any(word in text for word in ['не подключ', 'не вызыва', 'not wired', 'not called']):
                    labels.add('нет подключения по пометке')
                else: labels.add('не закрыто ограничение пометки')
                limitations[key] = dict(module=a['module'], start=a['start'], end=a['end'],
                                        text=a.get('limitations') or a['name'], implementation=a.get('implementation', []))
            rows.append(dict(module=name, start=region['start'], end=region['end'], size=size,
                             classification=region['classification'], partial_claims=ids, reasons=sorted(labels)))
        if count != module['byte_status'].get('partial', 0): raise ValueError(f'Partial byte accounting mismatch: {name}')
        totals.append(dict(module=name, size=module['size'], partial=count, ported=module['byte_status'].get('ported', 0)))
    rows.sort(key=lambda r: (r['module'], r['start']))
    closed = [dict(id=key, module=annotations[key]['module'], start=annotations[key]['start'], end=annotations[key]['end'],
                   status=annotations[key]['status']) for key in CLOSED_IDS]
    return dict(format_version=1, annotation_sha256=digest, totals=totals, regions=rows,
                limitations=limitations, closed=closed, partial_bytes=sum(r['size'] for r in rows))


def render(data):
    def text(value): return str(value).replace('|', '\\|').replace('\n', ' ')
    lines = ['# C109. Остаток partial после 21.12', '',
             'Источник — актуальные `docs/assembly-coverage.json` и `annotations.json`, а не сумма перекрывающихся заявок. '
             'Генератор: [partial_after21_audit.py](../tools/partial_after21_audit.py), '
             '[снимок](../tests/fixtures/partial-after21.json), [тест](../tests/test_partial_after21_audit.py).', '',
             f'Хеш реестра: `{data["annotation_sha256"]}`. Нормализованных partial-диапазонов: **{len(data["regions"])}**, '
             f'байтов: **{data["partial_bytes"]}**.', '',
             'Категории ниже описывают действующие ограничения пометок, а не новую проверку всех реализаций. '
             'Наложение ported не доказывает, что закрыт внешний контракт. Исторические пометки не снимаются автоматически. '
             'Код, данные и unknown показаны отдельно; строки не являются списком неперенесённых целиком функций.', '',
             '## Сводка', '', '| Модуль | Размер | ported | partial |', '|---|---:|---:|---:|']
    for row in data['totals']:
        lines.append(f'| {row["module"]} | {row["size"]} | {row["ported"]} | {row["partial"]} |')
    lines += ['', '## Три динамически сверенных коротких перехода', '',
              '[Оракул](../tools/verify_wrk_tail_calls.py), [384 входа](../tests/fixtures/wrk-tail-calls.json), '
              '[C#](../tests/WrkTailCallChecks.cs), [Python / шесть поломок](../tests/test_wrk_tail_calls.py).', '',
              '| Собственная пометка | Модуль | Диапазон | Статус |', '|---|---|---|---|']
    for row in data['closed']:
        lines.append(f'| {row["id"]} | {row["module"]} | {row["start"]:X}..{row["end"]:X} | {row["status"]} |')
    lines += ['', 'Это три 6-байтных FS:E9-перехода состояния 1 рабочего A77, носильщика дерева B4F и носильщика руды C1C. '
              'Более короткие 2–3-байтные исторические точки runtime/UI не объявляются готовыми без их контекста. '
              'Выбрана короткая игровая группа с уже перенесёнными вызывающим кодом и целевой процедурой.', '',
              'Unicorn исполняет настоящие AH=1 и 8227, inline-таблицы AE6/BB0/C7D и JMP FS:[E9]. '
              'FS имеет ненулевую сегментную базу; исходный вектор E9 установлен из загрузчика в 8273. '
              'Сверены целевой адрес, AL/BL/ESI на входе в лист, все 80 байтов записи и [50E], баланс стека. '
              'Входы: три скрипта, восемь запрошенных состояний, бит 40h, два результата ZF листа, два счётчика и два положительных здоровья.', '',
              'C# вызывает существующие OriginalUnitScript.Worker и OriginalUnitActions.F8227. '
              'Семантическая цель берётся из текущих Skirmish.HordeWorkerHandlers/HordeCarrierHandlers/HordeOreCarrierHandlers, '
              'а физические адреса таблиц — из проверенной фикстуры. Это проверяет соответствие действующих таблиц порта, а не только ожидаемой константы в новом тесте.', '',
              '90E9 и тело листа 8273 записаны как внешние службы; ответ листа ZF задаётся входом. '
              'Тело движения проверено прежними сверками и не объявляется заново сверенным здесь. '
              'Замена FS-префикса на DS и слота E9 на F1 в каждой из трёх точек обнаружена без падения: '
              'DS:E9 специально ведёт в другой допустимый записанный лист. Область статуса ported — ровно три JMP '
              'при штатном векторе загрузчика, а не весь FS/скрипт/движение. Остальные пометки, в том числе Gemini, не меняются.', '',
              '## Все оставшиеся диапазоны', '',
              '| Модуль | Начало..конец | Б | Класс | Что удерживает partial | Пометки |', '|---|---|---:|---|---|---|']
    for row in data['regions']:
        lines.append(f'| {row["module"]} | {row["start"]:X}..{row["end"]:X} | {row["size"]} | {row["classification"]} | '
                     f'{text("; ".join(row["reasons"]))} | {text(", ".join(row["partial_claims"]))} |')
    lines += ['', '## Ограничения из пометок', '']
    for key, row in sorted(data['limitations'].items()):
        lines.append(f'- **{key}** ({row["module"]} {row["start"]:X}..{row["end"]:X}): {text(row["text"])}')
    lines += ['', '## Что сделать Claude', '',
              'Продолжать по перечисленным контрактам, сначала игровой цикл/движение и загрузка кампании. '
              'Не снимать partial лишь потому, что байты перекрыты сгенерированным C# или другой ported-пометкой. '
              'Три исправленных cx-c76 принадлежат Codex; исходные ограничения остальных владельцев сохранены. '
              'Защищённый assembly-progress.md и снимки отчётов Gemini не перезаписаны. '
              'Этот отчёт не означает завершения всей логики или готовности кампании.', '',
              'Проверка актуальности: `python tools/partial_after21_audit.py --check`. '
              'Для новой версии сначала синхронизировать coverage, затем `--write`.', '']
    return '\n'.join(lines)


if __name__ == '__main__':
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument('--write', action='store_true'); p.add_argument('--check', action='store_true')
    a = p.parse_args(); data = collect(); raw = json.dumps(data, ensure_ascii=False, indent=2) + '\n'; doc = render(data)
    if a.write: FIXTURE.write_text(raw, encoding='utf-8'); DOC.write_text(doc, encoding='utf-8')
    if a.check and (FIXTURE.read_text() != raw or DOC.read_text() != doc): raise SystemExit('C109 report is stale')
    print(json.dumps(dict(regions=len(data['regions']), partial_bytes=data['partial_bytes'], closed=len(data['closed']))))
