"""C80. Export known incoming sound edges without disassembly or raw bytes."""
import argparse
from pathlib import Path
import sqlite3

DEST = {
    0xa416: ('армия объекта', 'ненулевой EAX'),
    0xa444: ('армия объекта', 'порог +19, маски BL и BH, затем A416'),
    0xa47e: ('армия эффекта', 'ноль допустим'),
    0xa4a9: ('WORK.FX', 'ненулевой EAX'),
    0xa4c2: ('WORK.FX', 'позиция отряда +20/+21'),
    0x1416b: ('ESI', 'вход микшера'),
    0x5593: ('—', 'открытие инвентаря'),
}
MIX = {0xa43c: 'A416', 0xa4a1: 'A47E', 0xa4ba: 'A4A9', 0xa4d7: 'A4C2',
       0x1cc14: 'MENU.FX, смена [9FC9]', 0x1cc47: 'MENU.FX, щелчок'}
AMBIENT = dict(zip((0x148ed, 0x14902, 0x14917, 0x1492c, 0x14941, 0x14956), (3, 1, 0, 4, 5, 2)))


# Conditions only describe the local path into the FS call.
WRK = {
    0: {
        0x521: 'FS:119 вернул ZF = 0, бит 10h шаблона +40 сброшен',
        0x535: 'FS:119 вернул ZF = 0, бит 10h шаблона +40 установлен',
        0x575: 'создание эффекта 01h',
        0x5d3: 'после выбора кадра и удвоения AL в +17',
        0x653: 'после изменения +17, установлен бит 2 в CL',
        0x7c4: 'записаны +19 и младшие биты +17',
        0x7eb: 'ветвь CL = 1',
        0x887: 'после FS:25 и FS:29 с BL = 9',
        0x938: 'кадр уменьшен на 9, FS:A5 вернул ZF = 1',
        0x955: 'ноль после последнего DEC AL',
        0x9a7: 'инициализация +16 = 2, +17 = 12h, +11 = 20h',
        0xa65: 'создание эффекта 0Ch',
        0xa82: 'создание эффекта 0Dh с кадром 97h',
        0xaca: 'создание эффекта 0Eh с кадром A9h',
        0xb8d: 'создание эффекта 10h со сдвигом (+1,+11)',
        0xbe6: 'кадр +3 увеличен на результат FS:39',
        0xc76: 'AH = 0 перед переходом к FA4',
        0xd5e: 'координата +0C получена из [ECX+8] + 1',
        0xe02: 'младшие четыре бита +6 равны нулю',
        0xf2f: 'начало фазы +6 = 5Ah, +0B = 36h',
        0xff4: 'эффект 17h с таймером 700',
        0x10dc: 'FS:119 вернул ZF = 0, бит 10h +40 сброшен',
        0x10f0: 'FS:119 вернул ZF = 0, бит 10h +40 установлен',
    },
    1: {0x3cc: 'BX=031F', 0x47f: 'BX=011F', 0x920: '+19 > DAT[46] и BX=000F', 0xa3e: 'BX=011F'},
    2: {0x3de: '+19 > DAT[46] и BX=000F', 0x692: 'после FS:65, BX=000F',
        0x7ce: 'BX=031F', 0xf0d: 'BX=011F', 0x12e5: 'BX=071F', 0x1366: 'BX=000F', 0x13c2: 'BX=00FF'},
    3: {
        0x20b: 'после FS:19, младшие 5 бит +26 нулевые',
        0x367: 'после FS:19, младшие 5 бит +26 нулевые',
        0x39d: 'после увеличения +2A стало 10',
        0x281f: 'EAX ненулевой, увеличен +15 и сброшен бит 80h в +17',
        0x290b: 'после FS:19 со сдвигом (−67,+74)',
        0x2934: 'переход в состояние +15 = 4',
        0x29ce: 'после декремента знаковый +19 ≤ −6',
        0x2d3a: 'FS:1BF вернул ZF = 0, +15 = 1, затем FS:6D',
        0x2dd1: 'счётчик +0F достиг 10, затем FS:6D',
        0x2f31: 'возврат из FS:19 для ESI',
        0x3447: 'возврат из FS:19 после ESI = EDI',
    },
    5: {0x31: 'BX=07FF'},
}


def preceding(db, module, site):
    # Do not cross a block boundary or another transfer to infer a constant.
    for _ in range(3):
        if db.execute("SELECT 1 FROM edges WHERE target_module=? AND target=? LIMIT 1",
                      (module, site)).fetchone():
            break
        rows = db.execute("""SELECT address,mnemonic,operands FROM instructions
            WHERE module=? AND view='flow-candidate' AND address BETWEEN ? AND ?
            AND address+size=?""", (module, site-15, site-1, site)).fetchall()
        if len(rows) != 1:
            break
        site, op, args = rows[0]
        if op == 'mov' and args.startswith('eax, '):
            value = args[5:]
            return str(int(value, 0)) if value.startswith('0x') or value.isdigit() else value.replace('dword ptr ', '')
        if op == 'push' and args == 'ebx':
            continue
        if op != 'mov' or not args.startswith(('ebx, ', 'esi, ', 'edi, ')):
            break
    return 'EAX'


def table(db):
    yield '| Модуль | Адрес | Вход | Банк | Номер или источник | Условие |'
    yield '|---|---:|---:|---|---|---|'
    for mod, a, dst in db.execute("""SELECT module,address,target FROM edges
            WHERE target_module='LE:1' ORDER BY module,address"""):
        if dst not in DEST:
            continue
        bank, condition = DEST[dst]
        if mod.endswith('.WRK'):
            condition = WRK[int(mod[6:8])][a] + ', ' + condition
        number = preceding(db, mod, a)
        if dst == 0x5593:
            number = '—'
        elif dst == 0x1416b:
            if a in AMBIENT:
                bank, number, condition = '[6BF9]', AMBIENT[a], 'фон, BX=3'
            else:
                condition = MIX[a]
                number = '1' if a == 0x1cc47 else 'EAX'
        yield f'| {mod} | {a:X} | {dst:X} | {bank} | {number} | {condition} |'


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--db', type=Path, required=True)
    args = parser.parse_args()
    with sqlite3.connect(args.db.resolve().as_uri()+'?mode=ro', uri=True) as db:
        print('\n'.join(table(db)))
