using System;
using System.Collections.Generic;
using System.Linq;
using Northwind;

public partial class TestRunner
{
    private sealed class FitWorld(byte mapWidth, byte mapHeight) : IParticipantStatsWorld
    {
        public (ushort Center, ushort Size) FitTerritory(uint center, uint size)   // 219C3
        {
            var (left, top, right, bottom) = OriginalTargetRules.Clip((byte)center, (byte)(center >> 8), (byte)size, (byte)(size >> 8), mapWidth, mapHeight);
            return ((ushort)(left | (top << 8)), (ushort)(right | (bottom << 8)));
        }
        public void Notice() { }
        public void Pulse() { }
    }

    /// <summary>The two ports of the same original code, the statistics of D3E5 (<see cref="OriginalParticipantStats"/>, the fixture participant-stats.json) and the recount D453 of the skirmish
    /// (<see cref="OriginalPopulationRules"/>, population.json), must give the same totals and the same territory on any set of objects: the skirmish keeps one of them, the campaign the other.</summary>
    private void OriginalStatsPopulationChecks()
    {
        var rng = new Random(0xd453);
        uint[] flagSet = [0x108, 0x8, 0x48, 0x68, 0x100, 0x1108, 0x408, 0xf08, 0x1, 0x28];
        int bad = 0, territories = 0; string first = "";
        for (int n = 0; n < 3000; n++)
        {
            byte mapWidth = (byte)rng.Next(8, 256), mapHeight = (byte)rng.Next(8, 256);
            var objects = new List<(byte[] Unit, byte[] Template)>(); var plain = new List<PopulationObject>();
            int count = rng.Next(0, 24);
            for (int i = 0; i < count; i++)
            {
                var unit = new byte[0x40]; var template = new byte[0x90];
                unit[0x19] = (byte)rng.Next(256); template[0x46] = (byte)rng.Next(256);
                uint flags = flagSet[rng.Next(flagSet.Length)]; BitConverter.TryWriteBytes(template.AsSpan(0x40), flags);
                uint demand = (uint)rng.Next(0, 12), support = (uint)rng.Next(0, 40); BitConverter.TryWriteBytes(template.AsSpan(0x88), demand); BitConverter.TryWriteBytes(template.AsSpan(0x78), support);
                uint x = (uint)rng.Next(0, mapWidth * 32 + 64), y = (uint)rng.Next(0, mapHeight * 32 + 64); BitConverter.TryWriteBytes(unit.AsSpan(4), x); BitConverter.TryWriteBytes(unit.AsSpan(8), y);
                objects.Add((unit, template)); plain.Add(new(unit[0x19], template[0x46], flags, demand, support, x, y));
            }
            var p = new byte[0xf5];
            OriginalParticipantStats.Recompute([p], _ => objects, new OriginalParticipantStats.Box(), new FitWorld(mapWidth, mapHeight));
            var t = OriginalPopulationRules.Recount(mapWidth, mapHeight, plain);
            bool same = BitConverter.ToUInt32(p, 0x28) == t.Used && BitConverter.ToUInt32(p, 0x2c) == t.FarmSupport && BitConverter.ToUInt32(p, 0x30) == t.Limit;
            if (t.Limit != 0 || t.Right != 0 || t.Bottom != 0) { territories++; same &= p[0xc9] == t.Left && p[0xca] == t.Top && p[0xcb] == t.Right && p[0xcc] == t.Bottom; }
            if (!same && bad++ == 0) first = $"case {n}: stats {BitConverter.ToUInt32(p, 0x28)}/{BitConverter.ToUInt32(p, 0x2c)}/{BitConverter.ToUInt32(p, 0x30)} [{p[0xc9]},{p[0xca]},{p[0xcb]},{p[0xcc]}] population {t}";
        }
        Check(bad == 0 && territories > 500, $"D3E5 (participant statistics) and D453 (population recount) agree on 3000 random sets of objects ({territories} with a territory; {bad} differ: {first})");
    }
}
