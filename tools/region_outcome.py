"""C99. Snapshot the live chains with 1ECA0, then check victory at 110C8."""
import argparse
import hashlib
import itertools
import json
from pathlib import Path
import struct
from analyze_executable import INNER_MZ, read_le_objects
from le3_references import references
from verify_campaign_marks import BASE, STOP, machine
from unicorn.x86_const import UC_X86_REG_ESP, UC_X86_REG_EIP


def run(cpu, entry, *_):
    cpu.mem_write(0x80000,struct.pack('<I',STOP))
    cpu.reg_write(UC_X86_REG_ESP,0x80000)
    cpu.emu_start(BASE+entry,STOP,count=30000)
    if cpu.reg_read(UC_X86_REG_EIP)!=STOP or cpu.reg_read(UC_X86_REG_ESP)!=0x80004:
        raise ValueError(f'Incomplete return from {entry:X}')


def generate(game, expanded=False):
    cpu = machine(game)
    w = cpu.mem_write
    raw = (game/'NORWIND.EXE').read_bytes()
    le, objects = read_le_objects(raw, INNER_MZ)
    shift = objects[2]['preferred_base']-objects[1]['preferred_base']
    def put(at, value):
        w(at, struct.pack('<I',value))
    for target, sites in references(raw,le,objects).items():
        for site in sites:
            if 0x10ca0 <= site < 0x11150:
                put(BASE+site,shift+target)
    table, states, pool, dat = (0x60000, 0x90000, 0x50000, 0x9000) if expanded else (0x50000, 0x60000, 0x70000, 0x9000)
    put(shift+0x3e87,table)
    put(0x6ba,states)
    put(0x6aa,pool)
    w(0x6c6,b'\x03')
    w(0x6c9,b'\x09')
    w(0x1cc5,b'\x03')
    w(0x1cc7,b'\x01\x01')
    for army in range(3):
        put(0x6ce+86*army,dat+512*army)
        for obj in range(3):
            template=dat+512*army+171*obj
            put(template+64,0xf08 if obj==1 else 0xf00)
            w(template+70,b'\x14')
    digest = hashlib.sha256()
    cases = wins = 0
    inputs = itertools.product(range(3),(0,20,21,127,128),range(3),(6,7,8),(1999,2000,0xffffffff))
    inputs = list(inputs)
    for armies, layout, (row,column), (player, hp, mode, clear, third) in itertools.product(
            (3,7,16) if expanded else (3,), range(4) if expanded else (0,),
            ((0,1),(1,0),(2,2)) if expanded else ((1,1),), inputs):
        w(0x1cc7,bytes([column,row]))
        w(0x6c6,bytes([armies]))
        region=bytearray(9*0x841)
        for r in range(clear):
            region[r*0x841]=1
        struct.pack_into('<I',region,2*0x841+1+23,third)
        w(table,bytes(region))
        w(states,bytes(armies*0x1a35))
        for army in range(armies):
            state=states+army*0x1a35
            w(state,bytes([army]))
            put(state+0x19f1,2000)
            w(0x97a+245*army+185,bytes([3,4,2]+[0]*13))
            strides = (48,80,64) if layout==1 else (64,64,64)
            start = 64+army*320
            end = start+sum(strides)
            put(0x988+245*army,end if layout==2 else start)
            put(0x983+245*army,end)
            offset = start
            for index, stride in enumerate(strides):
                j = 2-index if layout==3 else index
                at=pool+offset
                w(at,bytes(48))
                w(at,bytes([army%3]))
                w(at+3,bytes([army]))
                put(at+4,0x12345+100*j)
                put(at+8,0xffff+200*j)
                put(at+16,stride)
                w(at+14,bytes([j]))
                w(at+20,bytes([mode]))
                w(at+25,bytes([hp if j==0 else (127 if j==1 else (21 if mode!=2 else 0))]))
                offset += stride
        w(0x1972,bytes([player]))
        w(0x1ec6,b'\x02')
        run(cpu,0x10ca0,0,0,0)
        run(cpu,0x110c8,0,0,0)
        digest.update(cpu.mem_read(table,9*0x841))
        state=bytes(cpu.mem_read(0x1ec6,1))
        digest.update(state)
        wins += state==b'\x03'
        cases += 1
    return dict(cases=cases,wins=wins,sha256=digest.hexdigest())


if __name__=='__main__':
    parser=argparse.ArgumentParser()
    parser.add_argument('--game',type=Path,required=True)
    parser.add_argument('--expanded',action='store_true')
    args=parser.parse_args()
    print(json.dumps(generate(args.game,args.expanded),indent=2))
