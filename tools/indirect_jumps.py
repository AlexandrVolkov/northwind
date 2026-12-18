"""C34/C75/C76. Resolve the indirect sites from the local, unmodified assembly database."""
import argparse
import hashlib
from pathlib import Path
import sqlite3
import struct

from analyze_executable import EXE_SHA256, INNER_MZ, read_le_objects, decode_templates


def word(data, offset):
    return struct.unpack_from('<I', data, offset)[0]


def table(data, offset, count, stride=4):
    return [word(data, offset + i * stride) for i in range(count)]


def widgets(data, start, stride, field):
    while word(data, start) != 0xffffffff:
        size = stride or word(data, start)
        if size < field + 4 or start + size > len(data):
            raise ValueError(f'Broken widget at {start:X}')
        yield word(data, start + field)
        start += size


def actions(db, files, target):
    rows = db.execute("""SELECT e.module,e.address+i.size FROM edges e JOIN instructions i USING(module,address)
        WHERE i.view='flow-candidate' AND e.target_module='LE:1' AND e.target=? ORDER BY 1,2""", (target,))
    for module, base in rows:
        data = files[module]
        values = [base + x for x in struct.unpack_from('<6i', data, base)]
        if not all(0 <= v < len(data) for v in values):
            raise ValueError(f'Invalid {module} table at {base:X}')
        yield module, base, values


def audio_targets(code):
    # MOV dword ptr [7003 + 4*index], immediate, in all three audio initializers.
    result = []
    for start in (0x13329, 0x133a2, 0x1341b):
        for j in range(4):
            pos = start+10*j
            if code[pos:pos+2] != b'\xc7\x05' or word(code, pos+2) != 0x7003+4*j:
                raise ValueError(f'Unexpected mixer selector write at {pos:X}')
            result.append(word(code, pos+6))
    return result


def wrk_sites(db, files, code):
    """Find the real instruction boundary from the six-entry relative action tables."""
    services = {}
    for pos in (0x2ac5, 0x2c23):
        if code[pos:pos+4] != bytes.fromhex('6467c706'):
            raise ValueError(f'Unexpected FS assignment at {pos:X}')
        services[struct.unpack_from('<H', code, pos+4)[0]] = word(code, pos+6)
    unresolved = set(db.execute("SELECT module,address FROM edges WHERE module LIKE 'ARMY%' AND kind='unresolved-indirect'"))
    # Keep the original addresses when corrected annotation roots change a later flow decode.
    unresolved.update(db.execute("SELECT module,start+1 FROM annotations WHERE id LIKE 'cx-c76-%'"))
    found = {}
    for name, base, targets in actions(db, files, 0x8227):
        data = files[name]
        for site in targets:
            if data[site:site+4] != bytes.fromhex('6467ff26'):
                continue
            slot = struct.unpack_from('<H', data, site+4)[0]
            if slot not in services:
                continue
            found[name, site+1] = (base, site, slot, services[slot])
    if not unresolved <= found.keys():
        raise ValueError(f'Unidentified WRK transfers {unresolved-found.keys()}')
    return sorted((name, off, *found[name, off]) for name, off in unresolved)


def report(db):
    files = dict(db.execute('SELECT name,payload FROM sources'))
    exe = files['NORWIND.EXE']
    if hashlib.sha256(exe).hexdigest() != EXE_SHA256:
        raise ValueError('Unexpected executable')
    code, runtime, data = [o['payload'] for o in read_le_objects(exe, INNER_MZ)[1]]
    sites = {a for a, in db.execute("SELECT address FROM edges WHERE module='LE:1' AND kind='unresolved-indirect'")}
    # Databases seeded before the timer callback was annotated contain only 62 edges.
    for site, operand in [(0x1422c, 'ff1d2b700000'), (0x1430d, 'ff148503700000')]:
        if not code.startswith(bytes.fromhex(operand), site):
            raise ValueError(f'Unexpected audio transfer at {site:X}')
        sites.add(site)
    seen = set()
    lines = ['# Косвенные переходы LE:1', '',
             f'Косвенных инструкций LE:1 в разборе C75 — {len(sites)}. Каждая входит в одну строку таблицы.',
             'Число означает разные ненулевые адреса в указанных таблицах, включая начальные значения.',
             'Это статические кандидаты, достижимость всех сочетаний не проверялась.',
             'Смещения указаны в шестнадцатеричном виде. По умолчанию таблицы находятся в LE:3, цели в LE:1.',
             'Генератор читает локальную базу без изменения исходных рёбер.',
             '', '`python tools/indirect_jumps.py --db build/assembly/assembly.sqlite --output docs/indirect-jumps.md`',
             '', '| Инструкции | Источник | Число | Цели | Доказательство |', '|---|---|---:|---|---|']
    extra = []

    def add(addresses, source, values, proof, label=None):
        group = set(int(s, 16) for s in addresses.split())
        if not group <= sites or seen & group:
            raise ValueError(f'Unexpected or repeated sites {addresses}')
        seen.update(group)
        targets = sorted(set(values) - {0})
        if label is None and (not targets or targets[-1] >= len(code)):
            raise ValueError(f'Invalid LE:1 target at {addresses}')
        dest = label or ' '.join(f'{v:X}' for v in targets)
        lines.append(f'| {addresses} | {source} | {len(targets) or "?"} | {dest} | {proof} |')

    add('5E7', 'LE:2 2DCC', table(runtime, 0x2dce, 2, 6), '5B1..5DD, две записи по 6, адрес +2')
    add('637', 'LE:2 2DD8', [word(runtime, 0x2dda)], '5FD..62D, одна запись приоритета')
    add('824 8E6 8FF 91D 948 97B 99C 9BB 9F4', 'ESP+44', [word(code, 0x517)],
        '516 → 51D вызывает 785, 78E сохраняет ECX для вывода символа')
    add('D17', 'LE:2 2D50', [word(runtime, 0x2d50)], 'Исходный указатель среды выполнения')
    add('1256 125C 126E 1274', 'LE:2 2D38/3C/40', table(runtime, 0x2d38, 3), 'Все три указателя ведут на RET')
    add('41DE', '1C42:1C46', [], '41A5 и 41AC сохраняют ES:EBX до установки 41C6', 'Прежний вектор INT 08h зависит от DOS')
    scripts = []
    for name in sorted(n for n in files if n.endswith('.WRK')):
        entries = sorted({t['wrk_entry_offset'] for t in decode_templates(files[name[:-3]+'DAT'])['templates']})
        if not all(0 <= v < len(files[name]) for v in entries):
            raise ValueError(name)
        scripts.extend((name, v) for v in entries)
        extra.append(f'* {name} — ' + ' '.join(f'{v:X}' for v in entries))
    add('4346 970A 97A6 A866 AF7D D196 D1B4 D3D2 123F9 1242A', '19C3', scripts,
        '433A..433D и аналогичные записи. База WRK + шаблон DAT[3B]', 'См. входы WRK')
    add('4930', '14 + 4×[2]', table(data, 20, 14), '4929, после 14 указателей начинается панель 4E с префиксом')
    for site, entry in [('8255', 0x8227), ('C8C1', 0xc88c)]:
        rows = list(actions(db, files, entry))
        add(site, '50E', [(m, v) for m, _, vs in rows for v in vs],
            f'{entry:X} берёт адрес возврата, пропускает 18h байт. Индекс +14 AND 7, значения 6 и 7 вне таблицы',
            f'Таблицы WRK ниже ({len(rows)})')
        extra.extend(f'* {m} {base:X} ({site}) — ' + ' '.join(f'{v:X}' for v in vs) for m, base, vs in rows)

    panels = [0x4e, 0x147, 0x18c, 0x1d1, 0x216, 0x297, 0x2dc, 0x37b, 0x44b, 0x490,
              0x3b27, 0x3b5d, 0x3b94, 0x3bcc, 0x3e8f, 0x466e, 0x46b3, 0x46da, 0x475b]
    add('DF1E', 'ESI+4', [word(data, a+4) for a in panels], 'DEE4, заголовок 9 байт, выборка панелей ниже')
    add('E561', 'ESI+C', [v for a in panels for v in table(data, a+9+12, word(data, a)//30, 30)],
        'DF03 копирует записи в 7F2, E565 шаг 1E до [DCE]. Выборка панелей ниже')
    add('EE2A', 'EFB + 13h×DL + 8', table(data, 0xf03, 145, 19), 'EDFE..EE05, граница 91h в E9E2. Только ненулевые кандидаты')
    add('123B6 12462 12542', '4195 + 19h×код', table(data, 0x4195+25, 35, 25),
        '123A2, 1244F, 12522. Предметы 1..35, AH=1/2/3')
    add('12FCE', '6A3D + 4×EBX', table(data, 0x6a3d, 3), 'Три установщика звуковых служб')
    for j, group in enumerate(['112DE 134CB', '134BC', '134EC']):
        slot = 0x69e9 + j*4
        writes = [a+j*10 for a in (0x13301, 0x1337a, 0x133f3)]
        add(group, f'{slot:X}', [word(data, slot)] + [word(code, a+6) for a in writes],
            'Начальное значение и записи ' + ' '.join(f'{a:X}' for a in writes))
    add('1422C', '702B:702F', [], '1357A..1358B сохраняет ES:EBX через INT 21h AX=3508h, 13597 устанавливает 14223',
        'Прежний вектор INT 08h зависит от среды DOS')
    add('1430D', '7003 + 4×EAX', audio_targets(code),
        '14307..1430A берёт два младших бита +1A. Записи 13329, 133A2 и 1341B')
    add('1449A', '7013 + 4×EAX', table(code, 0x13351+6, 4, 10), '1448C маска 3, записи 13351/133CA/13443')
    add('16A84 1771A 17744 17797 177BD', 'EAX → 9F71', [word(code, 0x16a75)], '16A74 и 16A79, продолжение декодера')
    add('176BE', '9F6D', [word(code, 0x16a70)], 'Запись 16A6A')
    add('1774F 1775D 1776B 17779', '9F69', [word(code, 0x16a66)], 'Запись 16A60')
    masks = table(data, 0x9b69, 256)
    if max(masks) >= 0x176be or min(masks) < 0x16a8e:
        raise ValueError('Mask table')
    add('176D5 176F3', '9B69 + 4×EAX', masks, 'Индекс байтовой маски, конец у 9F69', 'См. маски ниже')
    menus = (0xadbc, 0xb8e5, 0xdc9c)
    add('18ECB', 'EDI+6', [v for a in menus for v in widgets(data, a, 0, 6)],
        '187BA, 1A0CC, 1C4EF. 18ECE прибавляет длину до FFFFFFFF')
    add('1905B', 'EDI+A', [v for a in menus[:2] for v in widgets(data, a, 0, 10)],
        'Действия 18F16 в ADBC и B8E5')
    add('1C6EF', 'EDI+A', widgets(data, 0xdc9c, 0, 10), 'Действия 1C5D0 в DC9C')
    add('1A8BF 1A8CC', 'ESI+14', [0x1aa12, 0x1a901, 0x1a8d1],
        'Заполнение 1A553, 1A60A, 1A69B. Обход с шагом 58h или выбор [C94F]')
    add('1B5A3', 'EDI+11', [v for a in (0xb1c4, 0xb3c9) for v in widgets(data, a, 27, 17)],
        '1B588, две таблицы из campaign_screens.py')
    add('1ED5F', 'F06A + 4×EAX', table(data, 0xf06a, 6), '1ED26, шесть шагов отряда')
    add('1F0B3', 'F083 + 4×EAX', table(data, 0xf083, 11), '1F078, одиннадцать состояний отряда')
    if sites != seen:
        raise ValueError(f'Uncovered sites {sites - seen}')
    lines += ['', '## Проверка C75',
              '',
              'База с ранними точками входа содержала 62 перехода. Обработчик таймера 14223 добавляет 1422C и 1430D.',
              'Векторы 41DE и 1422C устанавливает среда DOS. Адрес до установки обработчика нельзя вычислить из EXE.',
              'Для 1430D первые два установщика записывают одинаковую четвёрку, третий выбирает 1459B..1459E.',
              'Нулевые значения LE:3 до инициализации звука не являются целями вызова.',
              '', '## Панели', '', 'Проверенные заголовки LE:3 — ' + ' '.join(f'{a:X}' for a in panels),
              'Список не гарантирует полноту для динамически сформированных панелей.',
              '', '## Входы WRK и таблицы действий', '',
              'Для каждой таблицы после адреса первого элемента перечислены шесть целей в порядке индекса.',
              'Повторы сохранены. Все смещения относительно начала соответствующего WRK.', '', *extra,
              '', '## Маски декодера', '', 'Слева первый индекс строки. Адреса в порядке байтовой маски.', '', '```']
    for i in range(0, 256, 16):
        lines.append(f'{i:02X}  ' + ' '.join(f'{v:X}' for v in masks[i:i+16]))
    lines += ['```', '',
              '## Косвенные переходы WRK (C76)',
              '',
              'У всех 16 кандидатов в исходной базе потерян префикс FS. Таблица действий указывает на байт FS, а кандидат базы начинается со следующего байта.',
              'Смещение обработчика вычислено от начала таблицы за вызовом 8227. По этому адресу начинается JMP FS:[слот].',
              'Загрузчик в LE:1 по 2AC5 заполняет E9 адресом 8273, по 2C23 заполняет 177 адресом 12B29.',
              '',
              '| Модуль | Кандидат базы | Таблица | Начало JMP | Слот FS | Цель LE:1 |',
              '|---|---|---|---|---|---|']
    for name, off, base, site, slot, dest in wrk_sites(db, files, code):
        lines.append(f'| {name} | {off:X} | {base:X} | {site:X} | {slot:X} | {dest:X} |')
    return '\n'.join(lines + [''])


if __name__ == '__main__':
    parser = argparse.ArgumentParser()
    parser.add_argument('--db', type=Path, required=True)
    parser.add_argument('--output', type=Path, required=True)
    args = parser.parse_args()
    with sqlite3.connect(args.db.resolve().as_uri() + '?mode=ro', uri=True) as database:
        args.output.write_text(report(database), encoding='utf-8')
