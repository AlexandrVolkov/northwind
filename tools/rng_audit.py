"""C96. Cross-check decoded calls against raw targets, then trace the C93 settlement."""
import argparse
import json
from pathlib import Path
import sqlite3
import struct
from unicorn import UC_HOOK_CODE
from unicorn.x86_const import UC_X86_REG_ESP
from make_world_step_oracle import generate, BASE

ROOT = Path(__file__).resolve().parents[1]
TARGETS = (0x9e41, 0x9e55, 0x9e69)
OP = {**{hex(a):a for a in TARGETS}, 'dword ptr fs:[0x109]':TARGETS[0],
      'dword ptr fs:[0x10d]':TARGETS[1]}


def scan(db, directory):
    regions = json.loads((ROOT/'data/reverse_engineering/annotations.json').read_text())['regions']
    lines = ['# C96. Вызовы генераторов случайных чисел', '',
             '9E41, 9E55 и 9E69 читают по одному байту DS:297E через индексы 19EB, 19EC и 19ED.',
             'Инкремент байтовый, после FF следует 00. 2B15 и 2B1F связывают FS:109 и FS:10D с первыми двумя входами.',
             '2559, 255E и 2563 задают начальные индексы. FB56, FB5E читают первые два, FD1C и FD24 восстанавливают их.',
             'Эти обращения не расходуют случайных чисел.', '',
             'Каждая строка расходует один байт при достижении CALL. Для повторов расход равен числу проходов.',
             'Указаны прямые входы в базовый блок CALL и условие прохода по порядку инструкций.',
             'Условие со знаком перехода относится к входу в блок, «иначе» означает проход мимо перехода.',
             'Это не полный набор условий от начала кадра. Звёздочка обозначает адрес только линейного разбора.',
             'Проверка байтов ищет E8 rel32 и вызовы через постоянные смещения FS. Динамические копии указателей не исключены.']
    sites = set()
    for module in ['LE:1']+[f'ARMY__0{i}.WRK' for i in range(6)]:
        blob = (directory/(module.replace(':','_')+'.bin')).read_bytes()
        rows = {}
        for a,n,m,o,v in db.execute('SELECT address,size,mnemonic,operands,view FROM instructions WHERE module=? ORDER BY view DESC', (module,)):
            rows[a] = (n,m,o,v)
        calls = {(a,OP[o]) for a,(_,m,o,_) in rows.items() if m == 'call' and o in OP}
        if module == 'LE:1':
            raw = {(i,i+5+struct.unpack_from('<i',blob,i+1)[0]) for i in range(len(blob)-4) if blob[i]==232}
            raw = {(i,t) for i,t in raw if t in TARGETS}
        else:
            raw = {(i,t) for i in range(len(blob)-5) for t,slot in zip(TARGETS,(9,13))
                   if blob[i:i+6]==bytes((0x64,0x67,0xff,0x16,slot,1))}
        if calls != raw:
            raise ValueError((module, calls ^ raw))
        lines.extend(['', f'## {module} ({len(calls)})', '',
                      '| CALL | Вход | Байт | Участок | Локальный путь |',
                      '|---|---|---|---|---|'])
        jumps = {}
        for pc,(_,m,o,_) in rows.items():
            if m.startswith(('j','loop')) and o.startswith('0x'):
                jumps.setdefault(int(o,16), []).append(f'{pc:X} {m}')
        for a,t in sorted(calls):
            sites.add((module,a,t))
            region = min((r for r in regions if r['module']==module and r['start']<=a<r['end']),
                         key=lambda r:r['end']-r['start'])
            start = region['start']
            paths = []
            cursor = a
            v = rows[a][3]
            for pc in sorted((k for k in rows if start <= k < a), reverse=True):
                n,m,o,view = rows[pc]
                if pc+n != cursor or view != v:
                    break
                if m.startswith(('j','loop','ret')):
                    if not m.startswith('ret') and m != 'jmp':
                        paths.append(f'{pc:X} {m} {o}, иначе')
                    break
                if cursor in jumps:
                    paths.append(f'по порядку от {pc:X}')
                    break
                cursor = pc
            paths.extend(f'{j} → {cursor:X}' for j in jumps.get(cursor,[]))
            path = ' / '.join(paths) or f'вход {cursor:X}'
            if module == 'LE:1' and a in (0x911f,0x9192,0x23d43):
                path = {0x911f:'живой объект, DAT+40h & 10h = 0 (90EF, 90FF)',
                        0x9192:'счётчик [19EA] равен нулю (9189)',
                        0x23d43:'заявка типа 2, найдена запись дерева и +2 ≠ 0 (23D3D)'}[a]
            label = region['name'].replace('|','/')
            mark = '*' if v.startswith('linear') else ''
            lines.append(f'| `{a:X}{mark}` | {t:X} | 1 | {label} | {path} |')
    return sites, lines


def trace(game, sites):
    frames = []
    def log(cpu, pc, *_):
        t = pc-BASE
        reg = 0x19eb+TARGETS.index(t)
        index = cpu.mem_read(reg,1)[0]
        ret = int.from_bytes(cpu.mem_read(cpu.reg_read(UC_X86_REG_ESP),4),'little')
        module, caller = ('LE:1',ret-BASE-5) if ret>=BASE else ('ARMY__02.WRK',ret-0x40000-6)
        if (module, caller, t) not in sites:
            raise ValueError((module, caller, t))
        frames[-1].append([module, caller, t, index, cpu.mem_read(0x297e+index,1)[0]])
    def observe(cpu, frame):
        frames.append([])
        if frame == 0:
            for t in TARGETS:
                cpu.hook_add(UC_HOOK_CODE, log, begin=BASE+t, end=BASE+t)
    actual = generate(game, settlement=True, observe=observe)
    if actual != json.loads((ROOT/'tests/fixtures/world-step-settlement.json').read_text()):
        raise ValueError('C93 settlement mismatch')
    return frames


if __name__ == '__main__':
    p = argparse.ArgumentParser()
    for option in ('game','db','fixture','report'):
        p.add_argument('--'+option, type=Path, required=True)
    args = p.parse_args()
    with sqlite3.connect(args.db.resolve().as_uri()+'?mode=ro', uri=True) as db:
        sites, lines = scan(db, args.db.parent)
    frames = trace(args.game, sites)
    counts = [sum(call[2]==t for frame in frames for call in frame) for t in TARGETS]
    lines[2:2] = [f'Всего мест вызова — {len(sites)}. В 256 кадрах C93 с поселением расходы по входам составили {counts}.',
                  'В tests/fixtures/rng-sequence.json каждый кадр содержит вызовы в порядке исполнения.',
                  'Поля записи — модуль, адрес CALL, вход LE:1, индекс до чтения и результат. Адреса в JSON десятичные.', '']
    args.report.write_text('\n'.join(lines)+'\n')
    args.fixture.write_text(json.dumps(frames, separators=(',', ':'))+'\n')
