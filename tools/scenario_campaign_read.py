"""C101. 3396 -> 2D9E -> FC63 with original episode army mappings and block bounds."""
import argparse,hashlib,json,struct
from pathlib import Path
from unicorn import UC_HOOK_INTR
from unicorn.x86_const import *
import scenario_full_load as full
from scenario_save_read import make_save
from scenario_services import install_services
from analyze_executable import INNER_MZ,read_le_objects
from le3_references import references
from verify_campaign_marks import machine,BASE,STOP
FS,GDT=0x3f00000,0x3f80000
RANGES=[(0,0xa000),(full.L3,0xf189),(0x30000,0x4000),(0x400000,0x3800000),(FS,0x1000)]


def cases():
    return [dict(c,episode='game.epi' if c['map']<20 else 'demo.epi' if c['map']==21 else 'demo2.epi') for c in full.cases()[:24]]


def generate(game,mutation=None,case_list=None,writer=False):
    files={p.name.lower():p.read_bytes() for p in game.iterdir() if p.suffix.upper() in ('.EPI','.DAT','.WRK','.SCN','.MAP','.SEG','.OBE','.TAB','.TRE','.SPR','.FX')};rows=[]
    for case in cases() if case_list is None else case_list:
        cpu=machine(game);cpu.mem_map(0x160000,0x3ea0000);code=bytes(cpu.mem_read(BASE,0x40000));cpu.mem_write(0x1000000,b'\xa5'*0x3000000)
        previous=full.FS,full.GDT;full.FS,full.GDT=FS,GDT
        try:full.prepare(cpu,case,files)
        finally:full.FS,full.GDT=previous
        cpu.mem_write(BASE,code);cpu.mem_write(0x200000,b'\xa5'*0xe0000)
        cpu.mem_write(0x6ca,bytes((i*37+11)&255 for i in range(0x6ca,0x6ca+6*86)))
        for a,name in ((0x180,case['episode']),(0x1a0,'army__00.spr'),(0x1b0,'army__00.dat'),(0x1c0,'army__00.wrk'),(0x1e0,'army__00.fx'),(0x1f0,'army__00.tre')):cpu.mem_write(a,name.encode()+b'\0')
        raw=(game/'NORWIND.EXE').read_bytes();le,objects=read_le_objects(raw,INNER_MZ)
        for target,sites in references(raw,le,objects).items():
            for site in sites:cpu.mem_write(BASE+site,struct.pack('<I',full.L3+target))
        state=dict(case=dict(kind='real',fail_alloc=False),files=files,calls=[],open={},next=5,cursor=0x400000,ordinal=0,writable=True)
        def plan(cpu,n,_):
            if n==0x31 and cpu.reg_read(UC_X86_REG_EAX)&65535==0x501:
                size=((cpu.reg_read(UC_X86_REG_EBX)&65535)<<16)|(cpu.reg_read(UC_X86_REG_ECX)&65535)
                state['ordinal']+=1;state['cursor']=(state['cursor']+4095)&~4095;state['address']=state['cursor'];state['handle']=0x12340000+state['ordinal'];state['cursor']+=size
        cpu.hook_add(UC_HOOK_INTR,plan)
        def opener(name):
            base,sep,ext=name.partition('.');return files.get(base.rstrip()+sep+ext)
        state['opener']=opener;install_services(cpu,state,{})
        def run(entry):
            cpu.mem_write(0x80000,struct.pack('<I',STOP))
            for r in (UC_X86_REG_EAX,UC_X86_REG_EBX,UC_X86_REG_ECX,UC_X86_REG_EDX,UC_X86_REG_ESI,UC_X86_REG_EDI,UC_X86_REG_EBP):cpu.reg_write(r,0)
            cpu.reg_write(UC_X86_REG_ESP,0x80000);cpu.reg_write(UC_X86_REG_EFLAGS,2);cpu.emu_start(BASE+entry,STOP,count=5000000)
            if cpu.reg_read(UC_X86_REG_EIP)!=STOP or cpu.reg_read(UC_X86_REG_ESP)!=0x80004 or cpu.reg_read(UC_X86_REG_EFLAGS)&1:raise ValueError(('return',hex(entry),case))
        if mutation:
            site,before,after=mutation
            if cpu.mem_read(BASE+site,1)[0]!=before:raise ValueError('mutation byte')
            cpu.mem_write(BASE+site,bytes([after]))
        run(0x3396);state.update(cursor=0x2000000,ordinal=0,next=5);run(0x2d9e)
        cpu.mem_write(0x2b8,b'save\0');cpu.mem_write(0x1cc7,b'\x01\x02')
        if writer:
            epi=files[case['episode']];cell=list(epi[0x166:0x166+epi[0]*epi[1]]).index(case['map']);cpu.mem_write(0x1cc7,bytes([cell%epi[0],cell//epi[0]]))
            def U(a):return struct.unpack('<I',bytes(cpu.mem_read(a,4)))[0]
            cells=U(0x18de)**2
            blocks=[(U(0x18da),cells),(U(0x18ee),4*cells),(U(0x18ce),12*cells),(U(0x6aa),cpu.mem_read(0x6c6,1)[0]*65536),(U(0x6b6),cpu.mem_read(0x6c6,1)[0]*8192),(U(0x6b2),0x8000),(U(0x6ba),cpu.mem_read(0x6c8,1)[0]*0x1a35)]
            blocks.extend((U(0x6ca+a*86+0x51),U(0x6ca+a*86)-U(0x6ca+a*86+0x51)) for a in range(cpu.mem_read(0x6c7,1)[0]))
            for a,n in blocks:
                if n:cpu.mem_write(a+n-1,bytes([cpu.mem_read(a+n-1,1)[0]^0x5a]))
            for a,value in ((0x190e,0x20),(0x97a+0x18,3)):cpu.mem_write(a,bytes([cpu.mem_read(a,1)[0]^value]))
            files.pop('save',None);state['next']=5;run(0xfab4);saved=files['save']
        else:
            saved=make_save(lambda a,n:bytes(cpu.mem_read(a,n)),True);files['save']=saved
        state.update(cursor=0x3000000,ordinal=0,next=5);run(0xfc63)
        normalized=bytearray(cpu.mem_read(full.L3,0xf189));struct.pack_into('<I',normalized,0x190,0xe65a)
        end=struct.unpack_from('<I',normalized,0xdce)[0];struct.pack_into('<I',normalized,0xdce,end-full.L3)
        hashes=[hashlib.sha256(normalized if a==full.L3 else cpu.mem_read(a,n)).hexdigest() for a,n in RANGES]
        rows.append(dict(case=case,hashes=hashes,calls=state['calls'],open=len(state['open']),save=hashlib.sha256(saved).hexdigest()))
    return rows


if __name__=='__main__':
    p=argparse.ArgumentParser(description=__doc__);p.add_argument('--game',type=Path,required=True);p.add_argument('--fixture',type=Path,required=True)
    a=p.parse_args();a.fixture.write_text(json.dumps(generate(a.game),separators=(',',':'))+'\n')
