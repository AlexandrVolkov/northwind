"""C81. Real 73F5 with records on the active and adjacent occupancy planes."""
import argparse
import hashlib
import json
from pathlib import Path
import struct

from verify_route_search import SearchOracle, analyze, read_le_objects, INNER_MZ


class Occupied(SearchOracle):
    def guard(self, cpu, address, size, user_data):
        if address == self.CODE + 0x73f5:
            cpu.mem_write(self.DAT + 0x3f, bytes([10]))
            cpu.mem_write(0x98c, struct.pack('<I', 4))
        super().guard(cpu, address, size, user_data)

    def prepare(self, width, height):
        super().prepare(width, height)
        n = width*height
        for k in range(1, 6):
            obj = bytearray(54)
            obj[0], obj[3], obj[14] = 2, 2 if k == 5 else 1, k
            obj[20] = 64 if k == 1 else 0
            obj[45], obj[37] = (32, 6) if k == 2 else (0, 0)
            self.cpu.mem_write(self.POOL+64*k, bytes(obj))
            param = bytearray(171)
            param[64] = 8 if k >= 4 else 0
            self.cpu.mem_write(self.DAT+171*k, bytes(param))
        for plane in range(3):
            self.cpu.mem_write(self.GRID + plane*n*4, struct.pack(f'<{n}I', *(
                k*64 if plane == 1 else 256 for k in self.obstacles)))


def generate(game):
    report, code = analyze(game)
    o = Occupied(code, report['fs_assignments'])
    _, objects = read_le_objects((game/'NORWIND.EXE').read_bytes(), INNER_MZ)
    o.cpu.mem_write(0x19c7, objects[1]['payload'][0x19c7:0x19e0])
    cases = []
    for i in range(120):
        w, h = 12, 10
        fw, fh = 1+(i//4)%2, 1+(i//8)%2
        grid = bytearray(w*h)
        for y in range(1, 9):
            grid[y*w+5] = 1+i%5 if i < 20 else (3*y+i)%6
        if i >= 20:
            for x in range(2, 10):
                grid[((i*11+x*3)%h)*w+x] = 1+(x+i)%5
        o.obstacles = grid
        row = dict(name=f'occupied-{i}', size=[w,h], footprint=[fw,fh],
                   start=[0,4], target=[10,4 if i < 20 else (i//3)%9], blocked=bytes(w*h).hex())
        packed, route, found = o.search(row)
        cases.append([fw, fh, row['target'][1], grid.hex(), route.hex(), hashlib.sha256(packed).hexdigest()])
    return cases


if __name__ == '__main__':
    p = argparse.ArgumentParser()
    p.add_argument('--game', type=Path, required=True)
    p.add_argument('--fixture', type=Path, required=True)
    args = p.parse_args()
    args.fixture.write_text(json.dumps(generate(args.game), separators=(',', ':'))+'\n')
