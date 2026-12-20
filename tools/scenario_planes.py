"""C101. 420D plane allocation; byte MUL with preserved upper EAX bits."""
import argparse
import hashlib
import json
from pathlib import Path
import struct
from unicorn.x86_const import UC_X86_REG_EAX,UC_X86_REG_EFLAGS
from verify_campaign_marks import BASE,machine,run
from scenario_services import install_services


def generate(game):
    cpu=machine(game);state={};install_services(cpu,state,{})
    initial=bytes((i*37+11)&255 for i in range(0x4000))
    digest=hashlib.sha256();cases=requests=failures=0
    for width in range(256):
        for height in (0,1,128,255,300,65536):
            for fail in (False,True):
                for moved in (False,True):
                    cpu.mem_write(0,initial)
                    cpu.mem_write(0x18de,bytes([width]));cpu.mem_write(0x18e2,struct.pack('<I',height))
                    state.update(case=dict(kind='synthetic',fail_alloc=fail),calls=[],
                        address=0x440000 if moved else 0x400000,
                        handle=0xfedcba98 if moved else 0x76543210)
                    run(cpu,0x420d,0,0,0)
                    if len(state['calls'])!=1:raise ValueError('allocation calls')
                    size=int(state['calls'][0][2:]);carry=bool(cpu.reg_read(UC_X86_REG_EFLAGS)&1)
                    digest.update(cpu.mem_read(0,0x4000))
                    digest.update(struct.pack('<IBI',cpu.reg_read(UC_X86_REG_EAX),carry,size))
                    cases+=1;requests+=1;failures+=carry
    return dict(cases=cases,requests=requests,failures=failures,sha256=digest.hexdigest())


if __name__=='__main__':
    p=argparse.ArgumentParser(description=__doc__);p.add_argument('--game',type=Path,required=True);p.add_argument('--fixture',type=Path,required=True)
    a=p.parse_args();a.fixture.write_text(json.dumps(generate(a.game))+'\n')
