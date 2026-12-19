using System.Collections.Generic;
using System.Linq;
using System.Security.Cryptography;
using Northwind;

public partial class TestRunner
{
    private void WaitingVisitorChecks()
    {
        var hashes = GameData.Read<string[]>("res://tests/fixtures/waiting-visitor.json");
        using var digest = IncrementalHash.CreateHash(HashAlgorithmName.SHA256);
        for (int mode = 0; mode < 4; mode++)
        {
            for (int i = 0; i < 256; i++)
            {
                var map = new OriginalOccupancyMap(8, 8);
                byte[] r = new byte[64], t = new byte[171];
                r[4] = (byte)(i%8*32+13);
                r[8] = (byte)(i/8%8*32+3);
                r[13] = (byte)(128+i%3);
                t[3] = (byte)(1+i%5); t[4] = (byte)(1+i/5%5);
                if (mode > 0) t[0x40] = 8;
                if (mode == 2) { t[0x53] = 224; t[0x54] = 35; }
                if (mode == 3) { t[0x53] = 61; t[0x54] = 194; }
                for (int j = 0; j < 192; j++)
                    if ((j+i)%4 != 0) map.SetCell(j, (uint)(64*(1+j)));
                byte[] Lookup(uint offset)
                {
                    digest.AppendData(BitConverter.GetBytes(offset));
                    int j = (int)(offset/64)-1;
                    var obj = new byte[64];
                    if ((j+i)%(3+mode*6) == 1) obj[23] = 64;
                    return obj;
                }
                uint found = OriginalWaitingVisitor.Find(map, r, t, Lookup);
                digest.AppendData(BitConverter.GetBytes(found));
            }
            Check(Convert.ToHexStringLower(digest.GetHashAndReset()) == hashes[mode],
                $"C4CD probe order and visitor match 256 maps, mode {mode}");
        }
        // The same 8 × 8 maps through the C4CD of the unit actions (OriginalUnitActions.FC4CD, used by FS:BD = CB77 and the building scripts): C591 bounds the cell by the map's [18DE], [18E2].
        for (int mode = 0; mode < 4; mode++)
        {
            for (int i = 0; i < 256; i++)
            {
                var world = new VisitorWorld(i, mode);
                var g = new ActionRegs { Esi = 0x20000 };
                OriginalUnitActions.FC4CD(world, g, world.Record);
                bool found = g.Al != 0;
                if (found && (world.Probes.Count == 0 || g.Edx != 0x50000)) { Check(false, $"FC4CD gives the template of the visitor (case {i}, mode {mode})"); return; }
                foreach (uint offset in found ? world.Probes.Take(world.Probes.Count - 1) : world.Probes) digest.AppendData(BitConverter.GetBytes(offset));
                digest.AppendData(BitConverter.GetBytes(found ? g.Edi - 0x40000 : 0));
            }
            Check(Convert.ToHexStringLower(digest.GetHashAndReset()) == hashes[mode],
                $"FC4CD (unit actions) probe order and visitor match the 256 maps of 8 × 8 cells, mode {mode}");
        }
    }

    private sealed class VisitorWorld : StubActionWorld
    {
        private readonly int _i, _mode;
        private readonly byte[] _ds = new byte[0x10000], _template = new byte[171];
        public readonly byte[] Record = new byte[64];
        public readonly List<uint> Probes = [];
        public VisitorWorld(int i, int mode) : base("C4CD")
        {
            _i = i; _mode = mode;
            _ds[0x18de] = 8; _ds[0x18e2] = 8;
            Record[4] = (byte)(i%8*32+13); Record[8] = (byte)(i/8%8*32+3); Record[13] = (byte)(128+i%3);
            _template[3] = (byte)(1+i%5); _template[4] = (byte)(1+i/5%5);
            if (mode > 0) _template[0x40] = 8;
            if (mode == 2) { _template[0x53] = 224; _template[0x54] = 35; }
            if (mode == 3) { _template[0x53] = 61; _template[0x54] = 194; }
        }
        public override byte[] Ds => _ds;
        public override byte[] Template => _template;
        public override uint PoolBase => 0x40000;
        public override uint ArmyTable(byte army) => army == 0 ? 0x50000u : 0;
        public override uint PlanePointer(uint k) => 0x30000 + 0x100 * k;
        // the planes overlap as in the Unicorn image: 192 dwords from 30000h, 0 beyond
        public override uint PlaneRead(uint address) { int j = (int)(address - 0x30000) / 4; return j < 192 && (j+_i)%4 != 0 ? (uint)(64*(1+j)) : 0; }
        public override byte[] ObjectAt(uint pointer)
        {
            uint offset = pointer - 0x40000; Probes.Add(offset);
            var obj = new byte[64]; int j = (int)(offset/64)-1;
            if ((j+_i)%(3+_mode*6) == 1) obj[23] = 64;
            return obj;
        }
    }
}
