"""C101. Correct 1E4F0 entry, all byte participant counts and DPMI outcomes."""
import argparse
import hashlib
import json
from pathlib import Path
import struct

from unicorn.x86_const import UC_X86_REG_EAX, UC_X86_REG_EFLAGS
from verify_campaign_marks import BASE, machine, run
from scenario_services import install_services


def generate(game):
    cpu = machine(game)
    state = {}
    install_services(cpu, state, {})
    initial = bytes((i*37+11) & 255 for i in range(0x4000))
    digest = hashlib.sha256()
    requests = failures = cases = 0
    for count in range(256):
        for fail in (False, True):
            for moved in (False, True):
                cpu.mem_write(0, initial)
                cpu.mem_write(0x6c6, bytes([count]))
                state.update(case=dict(kind='synthetic', fail_alloc=fail), calls=[],
                    address=0x420000 if moved else 0x400000,
                    handle=0xfedcba98 if moved else 0x76543210)
                run(cpu, 0x1e4f0, 0, 0, 0)
                carry = bool(cpu.reg_read(UC_X86_REG_EFLAGS) & 1)
                error = cpu.reg_read(UC_X86_REG_EAX)
                requested = 0 if not state['calls'] else int(state['calls'][0][2:])
                if len(state['calls']) > 1: raise ValueError('allocation calls')
                digest.update(cpu.mem_read(0, 0x4000))
                digest.update(struct.pack('<IBI', error, carry, requested))
                cases += 1; requests += len(state['calls']); failures += carry
    return dict(cases=cases, requests=requests, failures=failures, sha256=digest.hexdigest())


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--game', type=Path, required=True)
    parser.add_argument('--fixture', type=Path, required=True)
    args = parser.parse_args()
    args.fixture.write_text(json.dumps(generate(args.game))+'\n')
