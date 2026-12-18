"""C87. Compare every exported stock against 2F03..2F1B executed in Unicorn."""
import argparse
import json
from pathlib import Path
import struct
from unicorn.x86_const import UC_X86_REG_ESI, UC_X86_REG_EDI, UC_X86_REG_EIP
from verify_campaign_marks import machine, BASE
from campaign_missions import ROOT, STOCKS


def check(game, data):
    cpu = machine(game)
    count = 0
    for source, mission in data['scenarios'].items():
        cpu.mem_write(0x20000, (game/source).read_bytes())
        for p in mission['participants']:
            cpu.reg_write(UC_X86_REG_ESI, 0x20000+p['offset'])
            cpu.reg_write(UC_X86_REG_EDI, 0x30000)
            cpu.mem_write(0x30018, b'\xcc'*16)
            cpu.emu_start(BASE+0x2f03, BASE+0x2f1b, count=10)
            if cpu.reg_read(UC_X86_REG_EIP) != BASE+0x2f1b:
                raise ValueError('Unexpected control flow')
            actual = struct.unpack('<4I', cpu.mem_read(0x30018, 16))
            if actual != tuple(p['stocks'][key] for key in STOCKS):
                raise ValueError((source, p['slot']))
            count += 1
    return count


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--game', type=Path, required=True)
    args = parser.parse_args()
    data = json.loads((ROOT/'data/campaign_missions.json').read_bytes())
    print(check(args.game, data), 'slots')
    data['scenarios']['SCENA_01.SCN']['participants'][0]['stocks']['gold'] ^= 1
    try:
        check(args.game, data)
    except ValueError as error:
        if error.args[0] != ('SCENA_01.SCN', 0):
            raise
    else:
        raise ValueError('Undetected gold mutation')
