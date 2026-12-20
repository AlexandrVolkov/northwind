"""C101. 14771 -> real 15501/36F0/14ADE, diagnostic drawing disabled."""
import argparse
import hashlib
import json
from pathlib import Path
from unicorn.x86_const import (UC_X86_REG_EAX,UC_X86_REG_EFLAGS,UC_X86_REG_ECX,
    UC_X86_REG_EDX,UC_X86_REG_EDI,UC_X86_REG_EBP)
from verify_campaign_marks import BASE,machine,run
from scenario_services import install_services
from scenario_objects import pattern


def cases():
    result=[]
    for i in range(34):
        result.append(dict(kind='real' if i<2 else 'synthetic',seed=i,
            sound=1 if i<2 else (0,1,255)[i%3],ambient=1 if i<2 else (0,1,255)[i//3%3],
            size=(0,1,65535,65536,65537,100000)[i%6],moved=bool(i%2),
            offset=(0,1,15,16,31)[i%5],missing=False,vanish=False,fail_alloc=False,fail_lock=False))
    for mode in range(8):
        result.append(dict(kind='synthetic',seed=41,sound=0 if mode in (4,6) else 1,
            ambient=0 if mode==5 else 1,size=0 if mode==7 else 65537,moved=True,
            offset=15,missing=mode in (0,4,5),vanish=mode==3,
            fail_alloc=mode in (1,6),fail_lock=mode in (2,7)))
    return result


def generate(game):
    cpu=machine(game);cpu.mem_map(0x160000,0x6a0000)
    state,used={},{};install_services(cpu,state,used)
    initial=bytes((i*37+11)&255 for i in range(0xa000))
    ranges=[(0,0xa000),(0x400000,0x300000)];rows=[]
    for case in cases():
        for at,length in ranges:cpu.mem_write(at,b'\xa5'*length)
        cpu.mem_write(0,initial);cpu.mem_write(0x908d,b'\0')
        cpu.mem_write(0x9090,bytes([case['sound']]));cpu.mem_write(0x9092,bytes([case['ambient']]))
        name='map_1.fx' if case['kind']=='real' else 'ambient.fx'
        cpu.mem_write(0x6bc6,name.encode()+b'\0')
        data=(game/'MAP_1.FX').read_bytes() if case['kind']=='real' else pattern(case['size'],case['seed'])
        seen=0
        def opener(requested):
            nonlocal seen
            seen+=1
            return None if case['missing'] or (case['vanish'] and seen>1) or requested!=name else data
        state.update(case=case,opener=opener,files={},open={},next=5,calls=[],
            address=(0x440000 if case['moved'] else 0x400000)+case['offset'],
            handle=0xfedcba98 if case['moved'] else 0x76543210)
        for reg in (UC_X86_REG_ECX,UC_X86_REG_EDX,UC_X86_REG_EDI,UC_X86_REG_EBP):cpu.reg_write(reg,0)
        cpu.reg_write(UC_X86_REG_EFLAGS,2)
        run(cpu,0x14771,0,0,0)
        if state['open']:raise ValueError('unclosed ambient file')
        rows.append(dict(case=case,error=cpu.reg_read(UC_X86_REG_EAX),
            carry=bool(cpu.reg_read(UC_X86_REG_EFLAGS)&1),calls=state['calls'],
            hashes=[hashlib.sha256(cpu.mem_read(a,n)).hexdigest() for a,n in ranges]))
    return dict(rows=rows,sources=dict(sorted(used.items())))


if __name__=='__main__':
    p=argparse.ArgumentParser(description=__doc__);p.add_argument('--game',type=Path,required=True);p.add_argument('--fixture',type=Path,required=True)
    a=p.parse_args();a.fixture.write_text(json.dumps(generate(a.game),separators=(',',':'))+'\n')
