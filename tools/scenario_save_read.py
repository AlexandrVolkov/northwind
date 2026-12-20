"""C101. Real FC63 -> 2D9E readback with a shared container/map DOS context."""
import argparse,hashlib,json,struct
from pathlib import Path
from unicorn import UC_HOOK_INTR
from unicorn.x86_const import *
import scenario_full_load as full
from analyze_executable import INNER_MZ,read_le_objects
from le3_references import references
from scenario_services import install_services
from verify_campaign_marks import machine,BASE,STOP


def cases():
    result=[dict(c,read_fail=0,read_missing='',spoil='',cut=0) for c in full.cases()[:24]]
    result.extend(dict(full.cases()[1],read_fail=fail,read_missing=missing,spoil=spoil,cut=0) for fail,missing,spoil in [(0,'save',''),(0,'','key'),(0,'','width'),(0,'map_1.map',''),(2,'','')])
    result.extend(dict(result[1],cut=n) for n in (4,48,-1))
    return result


def make_save(read,actual_armies=False):
    def U(a):return struct.unpack('<I',read(a,4))[0]
    header=bytearray(0xf9d);header[:19]=read(full.L3+0x9099,19);header[19]=255;header[20:33]=read(0x180,13);header[0x4d:]=read(0x97a,0xf50)
    header[0x21]=read(0x1ec5,1)[0];header[0x22]=U(0x18de);header[0x23]=U(0x18e2)
    for to,fr in [(0x24,0x190e),(0x28,0x1912),(0x2f,0x1ca9),(0x33,full.L3+0x3cda)]:struct.pack_into('<I',header,to,U(fr))
    header[0x2c:0x2f]=read(0x6c6,3);header[0x37:0x3c]=read(0x19e8,5);header[0x3c:0x45]=read(0x1c8e,9);header[0x45:0x4d]=read(0x1c97,8)
    n=U(0x18de)**2
    blocks=[(U(0x18da),n),(U(0x18ee),4*n),(U(0x18ce),12*n),(U(0x6aa),read(0x6c6,1)[0]*65536),(U(0x6b6),read(0x6c6,1)[0]*8192),(U(0x6b2),0x8000),(U(0x6ba),read(0x6c8,1)[0]*0x1a35)]
    if actual_armies:
        blocks.extend((U(0x6ca+army*86+0x51),U(0x6ca+army*86)-U(0x6ca+army*86+0x51)) for army in range(read(0x6c7,1)[0]))
    else:blocks.extend((0x200000+army*0x10000,0x8000) for army in range(6))
    header[0x24]^=0x20;header[0x4d+0x18]^=3
    payload=bytearray(header)
    for a,n in blocks:
        data=bytearray(read(a,n))
        if data:data[-1]^=0x5a
        payload.extend(data)
    return bytearray(struct.pack('<III',1,len(payload),0x02010011)+payload)


def generate(game,mutation=None,case_list=None):
    files={p.name.lower():p.read_bytes() for p in game.iterdir() if p.suffix.upper() in ('.SCN','.MAP','.SEG','.OBE','.TAB','.TRE','.SPR','.FX','.DAT')}
    rows=[]
    for case in cases() if case_list is None else case_list:
        cpu=machine(game);cpu.mem_map(0x160000,0xea0000);code=bytes(cpu.mem_read(BASE,0x40000));full.prepare(cpu,case,files);cpu.mem_write(BASE,code)
        raw=(game/'NORWIND.EXE').read_bytes();le,objects=read_le_objects(raw,INNER_MZ)
        for target,sites in references(raw,le,objects).items():
            for site in sites:cpu.mem_write(BASE+site,struct.pack('<I',full.L3+target))
        state=dict(case=dict(kind='real',fail_alloc=False),files=files,calls=[],open={},next=5,cursor=0x400000,ordinal=0,writable=True,readback=False)
        def plan(cpu,n,_):
            if n==0x31 and cpu.reg_read(UC_X86_REG_EAX)&65535==0x501:
                size=((cpu.reg_read(UC_X86_REG_EBX)&65535)<<16)|(cpu.reg_read(UC_X86_REG_ECX)&65535)
                state['ordinal']+=1;state['case']['fail_alloc']=state['readback'] and state['ordinal']==case['read_fail']
                if not state['case']['fail_alloc']:
                    state['cursor']=(state['cursor']+4095)&~4095;state['address']=state['cursor'];state['handle']=0x12340000+state['ordinal'];state['cursor']+=size
        cpu.hook_add(UC_HOOK_INTR,plan)
        def opener(name):
            base,sep,ext=name.partition('.');name=base.rstrip()+sep+ext
            if state['readback'] and name==case['read_missing']:return None
            return files.get(name)
        state['opener']=opener;install_services(cpu,state,{})
        def run(entry):
            cpu.mem_write(0x80000,struct.pack('<I',STOP))
            for r in (UC_X86_REG_EAX,UC_X86_REG_EBX,UC_X86_REG_ECX,UC_X86_REG_EDX,UC_X86_REG_ESI,UC_X86_REG_EDI,UC_X86_REG_EBP):cpu.reg_write(r,0)
            cpu.reg_write(UC_X86_REG_ESP,0x80000);cpu.reg_write(UC_X86_REG_EFLAGS,2);cpu.emu_start(BASE+entry,STOP,count=5000000)
            if cpu.reg_read(UC_X86_REG_EIP)!=STOP or cpu.reg_read(UC_X86_REG_ESP)!=0x80004:raise ValueError(('return',case))
        run(0x2d9e)
        if cpu.reg_read(UC_X86_REG_EAX) or cpu.reg_read(UC_X86_REG_EFLAGS)&1:raise ValueError('initial map load')
        for army in range(6):
            start=0x200000+army*0x10000;cpu.mem_write(0x6ca+army*86,struct.pack('<I',start+0x8000));cpu.mem_write(0x6ca+army*86+0x51,struct.pack('<I',start))
        cpu.mem_write(0x2b8,b'save\0');cpu.mem_write(0x1cc7,b'\x01\x02')
        saved=make_save(lambda a,n:bytes(cpu.mem_read(a,n)))
        if case['spoil']=='key':saved[8]^=1
        if case['spoil']=='width':saved[12+0x22]^=1
        if case['cut']>0:del saved[case['cut']:]
        elif case['cut']<0:del saved[case['cut']:]
        files['save']=saved
        state.update(cursor=0x900000,ordinal=0,next=5,readback=True);state['calls'].clear()
        if mutation:
            site,before,after=mutation
            if cpu.mem_read(BASE+site,1)[0]!=before:raise ValueError('mutation byte')
            cpu.mem_write(BASE+site,bytes([after]))
        run(0xfc63)
        normalized=bytearray(cpu.mem_read(full.L3,0xf189));struct.pack_into('<I',normalized,0x190,0xe65a)
        end=struct.unpack_from('<I',normalized,0xdce)[0];struct.pack_into('<I',normalized,0xdce,end-full.L3)
        hashes=[hashlib.sha256(normalized if a==full.L3 else cpu.mem_read(a,n)).hexdigest() for a,n in full.RANGES]
        rows.append(dict(case=case,error=cpu.reg_read(UC_X86_REG_EAX),carry=bool(cpu.reg_read(UC_X86_REG_EFLAGS)&1),hashes=hashes,calls=state['calls'],open=len(state['open']),save=hashlib.sha256(saved).hexdigest()))
    return rows


if __name__=='__main__':
    p=argparse.ArgumentParser(description=__doc__);p.add_argument('--game',type=Path,required=True);p.add_argument('--fixture',type=Path,required=True)
    a=p.parse_args();a.fixture.write_text(json.dumps(generate(a.game),separators=(',',':'))+'\n')
