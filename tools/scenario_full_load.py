"""C101. Whole 2D9E, real scenario/assets and native callees with LE:3/FS separation."""
import argparse,hashlib,json,struct
from pathlib import Path
from unicorn import UC_HOOK_INTR
from unicorn.x86_const import *
from analyze_executable import INNER_MZ,read_le_objects
from le3_references import references
from verify_campaign_marks import machine,BASE,STOP
from scenario_services import install_services
L3,FS,GDT=0x10000,0xf00000,0xf80000
RANGES=[(0,0xa000),(L3,0xf189),(0x30000,0x4000),(0x200000,0x60000),(0x280000,0x60000),(0x400000,0xa00000),(FS,0x1000)]


def cases():
    result=[dict(map=m,sound=s,seed=s+1,last=s,fail=0,missing='') for m in (*range(1,11),21,22) for s in (0,1)]
    result.extend(dict(map=1,sound=1,seed=1,last=0,fail=f,missing='') for f in range(1,7))
    result.extend(dict(map=1,sound=1,seed=1,last=0,fail=0,missing=name) for name in ('scena_01.scn','map_1.map','map_1_01.obe','army__00.tre','work.spr','work.fx','map_1.fx'))
    return result


def prepare(cpu,c,files):
    def put(a,v):cpu.mem_write(a,struct.pack('<I',v))
    cpu.mem_write(0,b'\xa5'*0x1000000)
    cpu.mem_write(0,bytes((i*37+11)&255 for i in range(0xa000)))
    data=bytearray((i*13+c['seed']*31)&255 for i in range(0xf189))
    struct.pack_into('<II',data,0x18c,60,BASE+0xe65a);data[0x194]=7
    for i in range(60):data[0x195+i]=(i*11+c['seed'])&255
    data[0x908d]=0;data[0x9090]=data[0x9092]=c['sound']
    data[0x6bc6:0x6bc6+9]=b'map_1.fx\0'
    cpu.mem_write(L3,bytes(data))
    for a,name in ((0x168,'work.spr'),(0x190,'scena_01.scn'),(0x1f0,'army__00.tre'),(0x210,'color_00.tab'),(0x254,'work.fx')):cpu.mem_write(a,name.encode()+b'\0')
    put(0x1cad,0);put(0x696,0x30000);put(0x64c,0x33000)
    for a,v in ((0x6c7,6),(0x1ec5,c['map']),(0x1972,files[f'scena_{c["map"]:02}.scn'][0]-1 if c['last'] else 0),(0x19e8,c['seed']&1),(0x19ea,1)):cpu.mem_write(a,bytes([v]))
    for army in range(6):
        base=0x280000+army*0x10000;cpu.mem_write(base,files[f'army__{army:02}.dat']);put(0x6ce+army*86,base+2);cpu.mem_write(0x6ca+army*86+8,bytes([army]))
        for owner in range(16):put(0x6ca+army*86+0x15+owner*4,0x200000+army*0x10000+owner*0x800)
    cpu.mem_write(GDT+8,struct.pack('<HHBBBB',0xfff,FS&65535,(FS>>16)&255,0x93,0x40,FS>>24))
    cpu.mem_write(GDT+16,struct.pack('<HHBBBB',65535,0,0,0x93,0xcf,0));cpu.mem_write(GDT+24,struct.pack('<HHBBBB',65535,0,0,0x9b,0xcf,0))
    cpu.reg_write(UC_X86_REG_GDTR,(0,GDT,31,0))
    for r in (UC_X86_REG_DS,UC_X86_REG_ES,UC_X86_REG_SS):cpu.reg_write(r,0x10)
    cpu.reg_write(UC_X86_REG_CS,0x18);cpu.reg_write(UC_X86_REG_FS,8)


def generate(game,mutation=None,case_list=None):
    files={p.name.lower():p.read_bytes() for p in game.iterdir() if p.suffix.upper() in ('.SCN','.MAP','.SEG','.OBE','.TAB','.TRE','.SPR','.FX','.DAT')}
    used={};rows=[]
    for case in cases() if case_list is None else case_list:
        cpu=machine(game);cpu.mem_map(0x160000,0xea0000)
        raw=(game/'NORWIND.EXE').read_bytes();le,objects=read_le_objects(raw,INNER_MZ)
        # prepare must precede code loading: its patterned memory covers the whole guest.
        code=bytes(cpu.mem_read(BASE,0x40000));prepare(cpu,case,files);cpu.mem_write(BASE,code)
        for target,sites in references(raw,le,objects).items():
            for site in sites:cpu.mem_write(BASE+site,struct.pack('<I',L3+target))
        if mutation:
            site,before,after=mutation
            if cpu.mem_read(BASE+site,1)[0]!=before:raise ValueError('mutation byte')
            cpu.mem_write(BASE+site,bytes([after]))
        state=dict(case=dict(kind='real',fail_alloc=False),files=files,calls=[],open={},next=5,cursor=0x400000,ordinal=0)
        def plan(cpu,n,_):
            if n==0x31 and cpu.reg_read(UC_X86_REG_EAX)&65535==0x501:
                size=((cpu.reg_read(UC_X86_REG_EBX)&65535)<<16)|(cpu.reg_read(UC_X86_REG_ECX)&65535)
                state['ordinal']+=1;state['case']['fail_alloc']=state['ordinal']==case['fail']
                if not state['case']['fail_alloc']:
                    state['cursor']=(state['cursor']+4095)&~4095;state['address']=state['cursor'];state['handle']=0x12340000+state['ordinal'];state['cursor']+=size
        cpu.hook_add(UC_HOOK_INTR,plan)
        def opener(name):
            base,sep,ext=name.partition('.');name=base.rstrip()+sep+ext
            return None if name==case['missing'] else files.get(name)
        state['opener']=opener;install_services(cpu,state,used)
        cpu.mem_write(0x80000,struct.pack('<I',STOP));cpu.reg_write(UC_X86_REG_ESP,0x80000);cpu.reg_write(UC_X86_REG_EFLAGS,2)
        cpu.emu_start(BASE+0x2d9e,STOP,count=5000000)
        if cpu.reg_read(UC_X86_REG_EIP)!=STOP or cpu.reg_read(UC_X86_REG_ESP)!=0x80004:raise ValueError(('return',case))
        normalized=bytearray(cpu.mem_read(L3,0xf189));struct.pack_into('<I',normalized,0x190,0xe65a)
        if cpu.reg_read(UC_X86_REG_EAX)==0 and not cpu.reg_read(UC_X86_REG_EFLAGS)&1:
            end=struct.unpack_from('<I',normalized,0xdce)[0];struct.pack_into('<I',normalized,0xdce,end-L3)
        hashes=[hashlib.sha256(normalized if a==L3 else cpu.mem_read(a,n)).hexdigest() for a,n in RANGES]
        rows.append(dict(case=case,error=cpu.reg_read(UC_X86_REG_EAX),carry=bool(cpu.reg_read(UC_X86_REG_EFLAGS)&1),hashes=hashes,calls=state['calls'],open=len(state['open'])))
    sources={k:hashlib.sha256(v).hexdigest() for k,v in files.items() if any(k==name.split('.')[0].rstrip()+'.'+name.split('.')[1] for name in used) or k.endswith('.dat') and k.startswith('army__')}
    return dict(sources=sources,rows=rows)


if __name__=='__main__':
    p=argparse.ArgumentParser(description=__doc__);p.add_argument('--game',type=Path,required=True);p.add_argument('--fixture',type=Path,required=True)
    a=p.parse_args();a.fixture.write_text(json.dumps(generate(a.game),separators=(',',':'))+'\n')
