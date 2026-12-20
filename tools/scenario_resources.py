"""C101. WORK resources via 3B23 -> 36F0/14CD7, including vanishing files."""
import argparse
import hashlib
import json
from pathlib import Path
from unicorn.x86_const import UC_X86_REG_EAX, UC_X86_REG_EFLAGS, UC_X86_REG_EDI, UC_X86_REG_ECX, UC_X86_REG_EDX, UC_X86_REG_EBP
from verify_campaign_marks import BASE, machine, run
from scenario_services import install_services
from scenario_objects import pattern


def cases():
    result=[]
    for i in range(20):
        result.append(dict(kind='real' if i<2 else 'synthetic',seed=i,
            sound=(0,1,255)[i%3],moved=bool(i%2),
            sprite_size=(0,1,65535,65536,65537,100000)[i%6],
            sound_size=(0,1,3,65535,65536,65537)[i%6],
            missing='',vanish='',fail_alloc=False,fail_lock=False))
    for missing,vanish,fa,fl in [('work.spr','',False,False),('work.fx','',False,False),
            ('','',True,False),('','',False,True),('','work.spr',False,False),
            ('','work.fx',False,False),('work.fx','',False,False)]:
        result.append(dict(kind='synthetic',seed=21,sound=0 if len(result)==26 else 1,
            moved=False,sprite_size=65537,sound_size=65536,missing=missing,vanish=vanish,
            fail_alloc=fa,fail_lock=fl))
    return result


def generate(game):
    cpu=machine(game);cpu.mem_map(0x160000,0x6a0000)
    state,used={},{}
    install_services(cpu,state,used)
    initial=bytes((i*37+11)&255 for i in range(0xa000))
    ranges=[(0,0xa000),(0x400000,0x300000)]
    rows=[]
    for case in cases():
        for at,length in ranges: cpu.mem_write(at,b'\xa5'*length)
        cpu.mem_write(0,initial)
        cpu.mem_write(0x168,b'work.spr\0');cpu.mem_write(0x254,b'work.fx\0')
        cpu.mem_write(0x9090,bytes([case['sound']]))
        data={name:(game/name.upper()).read_bytes() if case['kind']=='real' else
            pattern(case['sprite_size' if name=='work.spr' else 'sound_size'],case['seed']+(0 if name=='work.spr' else 11))
            for name in ('work.spr','work.fx')}
        data.pop(case['missing'],None)
        seen={}
        def opener(name):
            seen[name]=seen.get(name,0)+1
            return None if name==case['vanish'] and seen[name]>1 else data.get(name)
        state.update(case=case,files=data,opener=opener,calls=[],open={},next=5,
            address=0x440000 if case['moved'] else 0x400000)
        for reg in (UC_X86_REG_EDI,UC_X86_REG_ECX,UC_X86_REG_EDX,UC_X86_REG_EBP):cpu.reg_write(reg,0)
        run(cpu,0x3b23,0,0,0)
        if state['open']:raise ValueError('unclosed resource file')
        rows.append(dict(case=case,error=cpu.reg_read(UC_X86_REG_EAX),
            carry=bool(cpu.reg_read(UC_X86_REG_EFLAGS)&1),calls=state['calls'],
            hashes=[hashlib.sha256(cpu.mem_read(a,n)).hexdigest() for a,n in ranges]))
    return dict(rows=rows,sources=dict(sorted(used.items())))


if __name__=='__main__':
    p=argparse.ArgumentParser(description=__doc__);p.add_argument('--game',type=Path,required=True);p.add_argument('--fixture',type=Path,required=True)
    a=p.parse_args();a.fixture.write_text(json.dumps(generate(a.game),separators=(',',':'))+'\n')
