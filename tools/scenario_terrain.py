"""C101. Full 37F5 map/segment reads with live files and uninitialized tails."""
import argparse
import hashlib
import json
from pathlib import Path
import struct

from unicorn.x86_const import (UC_X86_REG_EAX, UC_X86_REG_EFLAGS, UC_X86_REG_ECX,
    UC_X86_REG_EDX, UC_X86_REG_EDI, UC_X86_REG_EBP)
from verify_campaign_marks import BASE, machine, run
from scenario_services import install_services
from scenario_objects import pattern


def cases():
    result = [dict(kind='real', map=m, moved=bool(m % 2), missing='', fail_alloc=False)
              for m in [1,2,3,4,5,6,7,8,9,10,21,22]]
    for i in range(16):
        result.append(dict(kind='synthetic', map=i+1, moved=bool(i % 2),
            width=(0,1,16,128,255,300)[i % 6], height=(1,7,128,255)[i % 4],
            segments=(0,1,7,255)[i % 4], map_cut=(0,1,3,33)[i % 4],
            segment_cut=(0,1,17,900)[i % 4], missing='', fail_alloc=False))
    for missing, fail in [('unit.map',False),('unit.seg',False),('',True)]:
        result.append(dict(kind='synthetic', map=21, moved=False, width=16,
            height=16, segments=7, map_cut=0, segment_cut=0, missing=missing, fail_alloc=fail))
    return result


def files(case, game):
    if case['kind'] == 'real':
        scn = (game/f'SCENA_{case["map"]:02}.SCN').read_bytes()
        name = scn[2:15].split(b'\0',1)[0].decode().lower()
        result = {p.name.lower():p.read_bytes() for p in game.iterdir() if p.suffix.upper() in ('.MAP','.SEG')}
        base, extension = name.split('.')
        result[name] = result[base.rstrip()+'.'+extension]
        return scn, result
    scn = bytearray(20)
    scn[0:2] = bytes([1,5]); scn[2:15] = b'unit.map\0'.ljust(13,b'\0')
    w,h,n = case['width'],case['height'],case['segments']
    mp = bytearray(pattern(25+4*(w & 255)*(h & 255),case['map']))
    mp[4:17] = b'unit.seg\0'.ljust(13,b'\0')
    struct.pack_into('<II',mp,17,w,h)
    seg = bytearray(pattern(21+n*1033,case['map']+11))
    struct.pack_into('<I',seg,4,n)
    if case['map_cut']: del mp[max(25,len(mp)-case['map_cut']):]
    if case['segment_cut']: del seg[max(21,len(seg)-case['segment_cut']):]
    result = {'unit.map':bytes(mp),'unit.seg':bytes(seg)}
    result.pop(case['missing'],None)
    return bytes(scn),result


def generate(game):
    cpu = machine(game)
    cpu.mem_map(0x160000,0x4a0000)
    state, used = {},{}
    install_services(cpu,state,used)
    initial = bytes((i*37+11)&255 for i in range(0x4000))
    rows=[]
    for case in cases():
        header=0x38000 if case['moved'] else 0x30000
        ranges=[(0,0x4000),(header,0x1200),(0x400000,0x180000)]
        for at,length in ranges: cpu.mem_write(at,b'\xa5'*length)
        cpu.mem_write(0,initial)
        cpu.mem_write(0x696,struct.pack('<I',header))
        scn, sources = files(case,game)
        cpu.mem_write(header,scn[:1024])
        if case['kind']=='real': used[f'scena_{case["map"]:02}.scn']=hashlib.sha256(scn).hexdigest()
        state.update(case=case,files=sources,calls=[],open={},next=5,
            address=0x440000 if case['moved'] else 0x400000)
        for reg in (UC_X86_REG_ECX,UC_X86_REG_EDX,UC_X86_REG_EDI,UC_X86_REG_EBP): cpu.reg_write(reg,0)
        run(cpu,0x37f5,0,0,0)
        rows.append(dict(case=case,error=cpu.reg_read(UC_X86_REG_EAX),
            carry=bool(cpu.reg_read(UC_X86_REG_EFLAGS)&1),calls=state['calls'],
            hashes=[hashlib.sha256(cpu.mem_read(a,n)).hexdigest() for a,n in ranges]))
    return dict(rows=rows,sources=dict(sorted(used.items())))


if __name__=='__main__':
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--game',type=Path,required=True)
    parser.add_argument('--fixture',type=Path,required=True)
    args=parser.parse_args()
    args.fixture.write_text(json.dumps(generate(args.game),separators=(',',':'))+'\n')
