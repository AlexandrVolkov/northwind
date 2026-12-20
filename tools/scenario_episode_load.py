"""C101. Whole 3396 episode/army preparation with real files and native 36F0/14CD7."""
import argparse,hashlib,json,struct
from pathlib import Path
from unicorn.x86_const import *
from verify_campaign_marks import machine,BASE,STOP
from analyze_executable import INNER_MZ,read_le_objects
from le3_references import references
from scenario_services import install_services
L3=0x10000
RANGES=[(0,0xa000),(L3,0xf189),(0x400000,0x1c00000)]


def cases():
    out=[dict(episode=epi,sound=s,address=a,handle=h,diagnostics=a==0x500000,fail_alloc=False,missing='') for epi in ('game.epi','demo.epi','demo2.epi') for s in (0,1) for a,h in ((0x400000,0x76543210),(0x500000,0xfedcba98))]
    out.extend(dict(episode='custom.epi',sound=s,address=0x400000,handle=0x76543210,diagnostics=False,fail_alloc=False,missing='') for s in (0,1))
    out.extend(dict(out[2],missing=name) for name in ('game.epi','army__00.dat','army__00.spr','army__00.tre','army__00.fx','army__00.wrk'))
    out.append(dict(out[2],fail_alloc=True))
    return out


def custom_episode():
    data=bytearray((i*23+9)&255 for i in range(512));data[0]=4;data[1]=3;data[4]=6;data[0x172:0x178]=bytes(range(6));return bytes(data)


def prepare(cpu,c):
    cpu.mem_write(0,bytes((i*37+11)&255 for i in range(0xa000)))
    data=bytearray((i*13+31)&255 for i in range(0xf189));data[0x908d]=255 if c['diagnostics'] else 0;data[0x9090]=c['sound'];cpu.mem_write(L3,bytes(data));cpu.mem_write(0x1cad,(b'\xff' if c['diagnostics'] else b'\0')*4)
    cpu.mem_write(0x400000,b'\xa5'*0x1c00000)
    for a,name in ((0x180,c['episode']),(0x1a0,'army__00.spr'),(0x1b0,'army__00.dat'),(0x1c0,'army__00.wrk'),(0x1e0,'army__00.fx'),(0x1f0,'army__00.tre')):cpu.mem_write(a,name.encode()+b'\0')


def generate(game,mutation=None,case_list=None):
    files={p.name.lower():p.read_bytes() for p in game.iterdir() if p.suffix.upper() in ('.EPI','.DAT','.WRK','.SPR','.TRE','.FX')};files['custom.epi']=custom_episode()
    rows=[];used={}
    for case in cases() if case_list is None else case_list:
        cpu=machine(game);cpu.mem_map(0x160000,0x1ea0000);prepare(cpu,case)
        raw=(game/'NORWIND.EXE').read_bytes();le,objects=read_le_objects(raw,INNER_MZ)
        for target,sites in references(raw,le,objects).items():
            for site in sites:cpu.mem_write(BASE+site,struct.pack('<I',L3+target))
        if mutation:
            site,before,after=mutation
            if cpu.mem_read(BASE+site,1)[0]!=before:raise ValueError('mutation byte')
            cpu.mem_write(BASE+site,bytes([after]))
        state=dict(case=dict(kind='real',fail_alloc=case['fail_alloc']),files=files,calls=[],open={},next=5,address=case['address'],handle=case['handle'])
        state['opener']=lambda name:None if name==case['missing'] else files.get(name)
        install_services(cpu,state,used)
        cpu.mem_write(0x80000,struct.pack('<I',STOP));cpu.reg_write(UC_X86_REG_ESP,0x80000);cpu.reg_write(UC_X86_REG_EFLAGS,2);cpu.emu_start(BASE+0x3396,STOP,count=5000000)
        if cpu.reg_read(UC_X86_REG_EIP)!=STOP or cpu.reg_read(UC_X86_REG_ESP)!=0x80004:raise ValueError(('return',case))
        rows.append(dict(case=case,error=cpu.reg_read(UC_X86_REG_EAX),carry=bool(cpu.reg_read(UC_X86_REG_EFLAGS)&1),open=len(state['open']),calls=state['calls'],hashes=[hashlib.sha256(cpu.mem_read(a,n)).hexdigest() for a,n in RANGES]))
    used.pop('custom.epi',None)
    return dict(sources=used,rows=rows)


if __name__=='__main__':
    p=argparse.ArgumentParser(description=__doc__);p.add_argument('--game',type=Path,required=True);p.add_argument('--fixture',type=Path,required=True)
    a=p.parse_args();a.fixture.write_text(json.dumps(generate(a.game),separators=(',',':'))+'\n')
