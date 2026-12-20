"""C101. 2480 with nonempty pools, real technology/template helpers and AI initialization."""
import argparse
import json
from pathlib import Path
import struct
import scenario_initialize as core

RANGES=core.RANGES+[(0x400000,0x100000),(0x520000,0x2000),(0x540000,0x8000)]


def cases():
    result=[dict(players=n,width=48,height=40,player=player,seed=seed,objects=objects,mode=mode)
            for n in (1,3,16) for player in (0,n-1) for seed in (1,2)
            for objects,mode in ((1,0),(2,2),(3,4),(3,1))]
    result.extend(dict(players=7,width=8,height=7,player=player,seed=1,objects=3,mode=3) for player in (0,6))
    for c in result:
        c['timer']=(c['mode']+c['seed'])%2
        c['rng']=(0,3,128,131,255)[c['mode']%5]
    return result


def prepare(cpu,c):
    core.prepare(cpu,c)
    cpu.mem_write(0x19e8,bytes([c['timer']]))
    cpu.mem_write(0x297e,bytes([c['rng']]))
    def put(at,value):cpu.mem_write(at,struct.pack('<I',value))
    for at,n in RANGES[len(core.RANGES):]:cpu.mem_write(at,b'\xa5'*n)
    for army in range(2):
        table=0x520000+army*0x1000;put(0x6ce+army*86,table)
        for kind in range(3):
            data=bytearray(171)
            struct.pack_into('<I',data,0x40,(0x108,0xf00,0x100)[kind])
            data[0x46]=20;struct.pack_into('<I',data,0x78,100+kind*20)
            struct.pack_into('<I',data,0x88,7+kind*3)
            cpu.mem_write(table+kind*171,bytes(data))
        for owner in range(c['players']):
            tree=0x540000+army*0x4000+owner*0x200
            put(0x6ca+army*86+0x15+owner*4,tree)
            data=bytearray(54);data[0]=data[20]=data[36]=1
            data[21]=1;data[37]=2;data[22]=1;data[38]=c['mode']&1;data[15]=2
            data[16:20]=bytes([1,1,1,2]);data[52:54]=b'\xff\xff'
            cpu.mem_write(tree,bytes(data))
    for owner in range(c['players']):
        start=owner*65536+1;p=0x97a+owner*245
        put(p+5,0x400000+start);put(p+9,start+c['objects']*64);put(p+14,start)
        for j in range(c['objects']):
            record=bytearray(64);record[0]=(owner+c['mode'])%2;record[3]=owner
            struct.pack_into('<II',record,4,((owner+j+1)%c['height'])*32+16,((owner+2*j+1)%c['width'])*32+16)
            record[0xe]=(j+(c['mode']&1))%3;record[0x14]=(c['mode']+j)%2
            record[0x19]=(0,20,21,127,128,255)[(c['mode']+j)%6]
            struct.pack_into('<I',record,0x10,64)
            cpu.mem_write(0x400000+start+j*64,bytes(record))


def generate(game,mutation=None):
    return core.generate(game,mutation,cases(),prepare,RANGES)


if __name__=='__main__':
    p=argparse.ArgumentParser(description=__doc__);p.add_argument('--game',type=Path,required=True);p.add_argument('--fixture',type=Path,required=True)
    a=p.parse_args();a.fixture.write_text(json.dumps(generate(a.game),separators=(',',':'))+'\n')
