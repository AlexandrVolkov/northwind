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
