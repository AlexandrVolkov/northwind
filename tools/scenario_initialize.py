"""C101. Entire 2480 initialization with separate LE:2/LE:3/FS, empty object chains."""
import argparse
import hashlib
import json
from pathlib import Path
import struct
from unicorn.x86_const import *
from analyze_executable import INNER_MZ,read_le_objects
from le3_references import references
from verify_campaign_marks import BASE,STOP,machine

L3,FS,GDT=0x10000,0x900000,0x980000
RANGES=[(0,0xa000),(L3,0xf189),(0x600000,0x20000),(0x700000,0x20000),
        (0x740000,0x8000),(0x780000,0x4b0),(0x800000,0x40000),(FS,0x1000)]


def cases():
    return [dict(players=n,width=w,height=h,player=player,seed=seed)
            for n in (1,2,7,16) for w,h in ((8,7),(48,40),(128,128))
            for player in (0,n-1) for seed in (1,2)]


def prepare(cpu,c):
    def put(at,value):cpu.mem_write(at,struct.pack('<I',value))
    for at,size in RANGES:cpu.mem_write(at,b'\xa5'*size)
    cpu.mem_write(0,bytes((i*37+11)&255 for i in range(0xa000)))
    data=bytearray((i*13+c['seed']*31)&255 for i in range(0xf189))
    struct.pack_into('<II',data,0x18c,60,BASE+0xe65a);data[0x194]=7
    for i in range(60):data[0x195+i]=(i*11+c['seed'])&255
    data[0x9090]=c['seed']&1
    cpu.mem_write(L3,bytes(data))
    put(0x6aa,0x400000);put(0x6ba,0x600000);put(0x6b6,0x700000);put(0x6b2,0x740000);put(0x64c,0x780000)
    cpu.mem_write(0x6c6,bytes([c['players']]))
    cpu.mem_write(0x1971,bytes([c['players']-1]));cpu.mem_write(0x1972,bytes([c['player']]))
    put(0x18de,c['height']);put(0x18e2,c['width']);put(0x18e6,c['height']*32);put(0x18ea,c['width']*32)
    cells=c['width']*c['height']
    for k in range(3):put(0x18ce+4*k,0x800000+cells*4*k)
    put(0x18da,0x800000+cells*12)
    cpu.mem_write(0x19e8,b'\x01');cpu.mem_write(0x19ea,b'\x01')
    put(0x1c97,3*c['seed']);put(0x1c9b,0x100000000-2*c['seed'])
    for owner in range(c['players']):
        p=0x97a+owner*245
        put(p+9,owner*65536+1);put(p+14,owner*65536+1)
        cpu.mem_write(p+0x16,bytes([(owner+c['seed'])%9]))


def generate(game,mutation=None,case_list=None,setup=None,ranges=None):
    cpu=machine(game);cpu.mem_map(0x160000,0x8a0000)
    raw=(game/'NORWIND.EXE').read_bytes();le,objects=read_le_objects(raw,INNER_MZ)
    for target,sites in references(raw,le,objects).items():
        for site in sites:cpu.mem_write(BASE+site,struct.pack('<I',L3+target))
    cpu.mem_write(GDT+8,struct.pack('<HHBBBB',0xfff,FS&65535,(FS>>16)&255,0x93,0x40,FS>>24))
    cpu.mem_write(GDT+16,struct.pack('<HHBBBB',65535,0,0,0x93,0xcf,0))
    cpu.mem_write(GDT+24,struct.pack('<HHBBBB',65535,0,0,0x9b,0xcf,0))
    cpu.reg_write(UC_X86_REG_GDTR,(0,GDT,31,0))
    for reg in (UC_X86_REG_DS,UC_X86_REG_ES,UC_X86_REG_SS):cpu.reg_write(reg,0x10)
    cpu.reg_write(UC_X86_REG_CS,0x18);cpu.reg_write(UC_X86_REG_FS,8)
    if mutation:
        site,before,after=mutation
        if cpu.mem_read(BASE+site,1)[0]!=before:raise ValueError('mutation byte')
        cpu.mem_write(BASE+site,bytes([after]))
    rows=[];ranges=RANGES if ranges is None else ranges
    for c in cases() if case_list is None else case_list:
        (prepare if setup is None else setup)(cpu,c)
        cpu.mem_write(0x80000,struct.pack('<I',STOP))
        for reg in (UC_X86_REG_EAX,UC_X86_REG_EBX,UC_X86_REG_ECX,UC_X86_REG_EDX,UC_X86_REG_ESI,UC_X86_REG_EDI,UC_X86_REG_EBP):cpu.reg_write(reg,0)
        cpu.reg_write(UC_X86_REG_ESP,0x80000);cpu.reg_write(UC_X86_REG_EFLAGS,0x402)
        cpu.emu_start(BASE+0x2480,STOP,count=2000000)
        if cpu.reg_read(UC_X86_REG_EIP)!=STOP or cpu.reg_read(UC_X86_REG_ESP)!=0x80004:raise ValueError(('return',c))
        normalized=bytearray(cpu.mem_read(L3,0xf189))
        struct.pack_into('<I',normalized,0x190,0xe65a)
        end=struct.unpack_from('<I',normalized,0xdce)[0]
        struct.pack_into('<I',normalized,0xdce,end-L3)
        hashes=[hashlib.sha256(normalized if a==L3 else cpu.mem_read(a,n)).hexdigest() for a,n in ranges]
        rows.append(dict(case=c,hashes=hashes,df=bool(cpu.reg_read(UC_X86_REG_EFLAGS)&0x400)))
    return rows


if __name__=='__main__':
    p=argparse.ArgumentParser(description=__doc__);p.add_argument('--game',type=Path,required=True);p.add_argument('--fixture',type=Path,required=True)
    a=p.parse_args();a.fixture.write_text(json.dumps(generate(a.game),separators=(',',':'))+'\n')
