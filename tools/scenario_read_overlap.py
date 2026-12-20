"""C101. A DOS read overwrites an earlier filename-digit instruction write."""
import argparse
import hashlib
import json
from pathlib import Path
import struct
from unicorn.x86_const import UC_X86_REG_EAX,UC_X86_REG_EFLAGS
from verify_campaign_marks import BASE,machine,run
from scenario_objects import globals_for,pattern,RANGES
from scenario_services import install_services


def files():
    scn=bytearray(256);scn[:2]=bytes([1,5])
    scn[22:30]=b'p00.obe\0';scn[0x60:0x6d]=b'army__00.tre\0'
    scn[0x80:0x8d]=b'color_00.tab\0'
    return {'scena_01.scn':bytes(scn),'p00.obe':pattern(63,60),
        'color_00.tab':b'','army__00.tre':pattern(18,90)}


def generate(game):
    cpu=machine(game);cpu.mem_map(0x160000,0x4a0000)
    state=dict(case=dict(kind='synthetic',fail_alloc=False),files=files(),calls=[],open={},next=5)
    install_services(cpu,state,{})
    for at,n in RANGES:cpu.mem_write(at,b'\xa5'*n)
    cpu.mem_write(0,bytes(globals_for(dict(map=1,armies=1))))
    cpu.mem_write(0x696,struct.pack('<I',0x190))
    run(cpu,0x2df8,0,0,0)
    if state['open']:raise ValueError('unclosed files')
    return dict(error=cpu.reg_read(UC_X86_REG_EAX),carry=bool(cpu.reg_read(UC_X86_REG_EFLAGS)&1),
        calls=state['calls'],hashes=[hashlib.sha256(cpu.mem_read(a,n)).hexdigest() for a,n in RANGES])


if __name__=='__main__':
    p=argparse.ArgumentParser(description=__doc__);p.add_argument('--game',type=Path,required=True);p.add_argument('--fixture',type=Path,required=True)
    a=p.parse_args();a.fixture.write_text(json.dumps(generate(a.game))+'\n')
