using System.Text.Json;
using Northwind;

public partial class TestRunner
{
    /// <summary>The effect tables of the armies (data/original_effect_types.json): the types the effect scripts of OriginalArmy00..02Effects set their own kind from have the entries of their scripts.</summary>
    private void OriginalEffectTypesChecks()
    {
        using var reference = GameData.Read<JsonDocument>("res://data/original_effect_types.json");
        var types = OriginalEffectTypes.Load(reference.RootElement);
        // ARMY__01: the entries 10ED, 114C, 117B, 11A2, 11AC, 11B6, 11C0, 11CA, 120E, 1258, 12E5 are the scripts 0..10 of OriginalArmy01Effects (the kinds 9, 0Ah, 16h..1Ah, 1Bh, 1Ch, 1Dh, 1Eh)
        int[] army1Types = [9, 0xa, 0x16, 0x17, 0x18, 0x19, 0x1a, 0x1b, 0x1c, 0x1d, 0x1e];
        uint[] army1Scripts = [0x10ed, 0x114c, 0x117b, 0x11a2, 0x11ac, 0x11b6, 0x11c0, 0x11ca, 0x120e, 0x1258, 0x12e5];
        Check(army1Types.Select((t, i) => types.Script(1, t) == army1Scripts[i]).All(x => x), "The effect table of ARMY__01 starts the scripts 0..10 of the dust and the fragments at their types");
        // ARMY__02: 16DD, 170C, 1775, 1795 ... (0..16) at the types 7, 9, 16h, 17h ...
        Check(types.Script(2, 7) == 0x16dd && types.Script(2, 9) == 0x170c && types.Script(2, 0x16) == 0x1775 && types.Script(2, 0x17) == 0x1795 && types.Script(2, 0x18) == 0x1828, "The effect table of ARMY__02 holds the scripts 0..4 at their types");
        // ARMY__00: 1267, 129D, 12EC, 13A3, 13F9, 143D, 1481, 14CE are the scripts 0..7 (types 27, 28, 29, 30, 31, 32, 33, 34)
        uint[] army0Scripts = [0x1267, 0x129d, 0x12ec, 0x13a3, 0x13f9, 0x143d, 0x1481, 0x14ce];
        Check(army0Scripts.Select((s, i) => types.Script(0, 27 + i) == s).All(x => x), "The effect table of ARMY__00 holds the scripts 0..7 at the types 27..34");
        // the pool of the skirmish: the dust of the dropped cargo (ARMY__02 type 1Ah, the frame animation 18B8) lives in a record of the pool and goes out after its frames
        var fx = new SkirmishEffects(types, 0x4000, 0x4000, new PoolWorld());
        var parent = new byte[0x40]; parent[0x25] = 3;
        bool made = fx.Create(2, 0x1a, 1, 0x100, 0x200, parent, 0xa00);
        var made0 = fx.Record(0);
        Check(made && fx.Live == 1 && made0[0] == 0x1a && made0[1] == 2 && BitConverter.ToUInt32(made0, 7) == 0x100 && BitConverter.ToUInt32(made0, 0xc) == 0x200 && BitConverter.ToUInt16(made0, 3) == 0x608 + (3 << 3), $"An effect of the dropped cargo stands in the pool (type {made0[0]:X}, frame {BitConverter.ToUInt16(made0, 3):X})");
        int ticks = 0; for (; ticks < 1000 && fx.Live > 0; ticks++) fx.Update();
        Check(fx.Live == 0 && ticks is > 7 and < 600, $"and goes out after its frames ({ticks} updates)");
        Check(!fx.Create(2, 0x1a, 1, 0x4000, 0x200, parent, 0xa00) && !fx.Create(2, 0x00, 1, 0x100, 0x200, parent, 0xa00) && fx.Live == 0, "an effect beyond the limits of the map or of a type the pool does not run is refused");
        var stepped = new System.Collections.Generic.List<byte>(); var stoneStore = new EffectRecords(); var stoneFx = new SkirmishEffects(types, 0x4000, 0x4000, new PoolWorld(), stoneStore, r => stepped.Add(r[0]));
        var stoneRecord = new byte[0x22]; stoneRecord[0] = 8; stoneRecord[1] = 0; stoneStore.Add(stoneRecord); var arrowRecord = new byte[0x22]; arrowRecord[0] = 2; stoneStore.Add(arrowRecord);
        stoneFx.Update();
        Check(!stoneFx.Create(0, 8, 1, 0x100, 0x200, parent, 0xa00) && stoneStore.Count == 2 && stepped.SequenceEqual(new byte[] { 8, 2 }) && !stoneFx.Drawn(stoneRecord) && stoneFx.Drives(arrowRecord),
            "the pool steps the stones and arrows slot by slot (96CD) but does not make them itself (their AH = 0 is the skirmish's) and leaves their drawing to it");
        // the dust that follows its creator (ARMY__02 type 7, script 16DD): stands while the creator has health, goes out when it has none
        var creator = new byte[0x50]; creator[0x19] = 50; PoolWorld.Creator = creator;
        Check(fx.Create(2, 7, 1, 0x100, 0x200, parent, 0xa00) && fx.Live == 1, "a dust that follows its creator is made");
        for (int t = 0; t < 20; t++) fx.Update();
        bool stays = fx.Live == 1; creator[0x19] = 0; fx.Update();
        Check(stays && fx.Live == 0, "stays while the creator has health and goes out when it has none");
        // the sparks of ARMY__00 (types 4, 5; scripts 6FE, 735): 8 frames of 2 updates, the first one by the random bit 8 (62h/6Ah) or 7Dh
        PoolWorld.Rand = 8;
        bool s4 = fx.Create(0, 4, 1, 0x100, 0x200, parent, 0xa00); ushort f4 = BitConverter.ToUInt16(fx.Record(0), 3);
        bool s5 = fx.Create(0, 5, 1, 0x140, 0x200, parent, 0xa00); ushort f5 = BitConverter.ToUInt16(fx.Record(1), 3);
        Check(s4 && s5 && f4 == 0x6a && f5 == 0x7d && fx.Live == 2, $"the sparks stand in the pool (frames {f4:X}, {f5:X})");
        int spark = 0; for (; spark < 100 && fx.Live > 0; spark++) fx.Update();
        Check(fx.Live == 0 && spark == 16, $"and burn out after 8 frames of 2 updates ({spark})");
        var made4 = new byte[0x22]; made4[3] = 0x62; made4[0x16] = 2; made4[0x17] = 8;
        Check(fx.Adopt(0, 4, 1, 0x100, 0x200, made4) && fx.Records(0, 4, 5).Count == 1 && fx.Records(0, 4, 5)[0][3] == 0x62, "a spark made elsewhere is adopted by the pool");
        for (int u = 0; u < 4; u++) fx.Update();
        Check(fx.Records(0, 4)[0][3] == 0x64, "and its frame goes on every 2 updates");
        for (int u = 0; u < 12; u++) fx.Update();
        Check(fx.Live == 0, "and goes out after 16 updates");
        Check(!fx.Create(0, 6, 1, 0x100, 0x200, parent, 0xa00), "the other types of ARMY__00 are not run in the pool yet");
        // the effects driven by the skirmish itself (stones, fire, smoke) keep the order of the pool: the lowest free slot, a freed slot again, 963 at most
        var records = new EffectRecords(); byte[] a = new byte[0x22], b = new byte[0x22], c = new byte[0x22], d2 = new byte[0x22];
        records.Add(a); records.Add(b); records.Add(c); records.Remove(b); records.Add(d2);
        Check(records.SlotOf(a) == 0 && records.SlotOf(d2) == 1 && records.SlotOf(c) == 2 && records.Count == 3 && records.ToArray().SequenceEqual(new[] { a, d2, c }), "The effect records go to the lowest free slot and are walked by slot");
        records.Clear(); int stored = 0; for (int i = 0; i < 2000; i++) if (records.Add(new byte[0x22])) stored++;
        Check(stored == EffectRecords.Slots && records.Count == stored && EffectRecords.Slots == 963, $"The pool of the skirmish effects holds {stored} records and refuses the next");
        // the effects of the skirmish and the effects of the scripts share the 963 slots of one pool
        var shared = new EffectRecords(); var fx2 = new SkirmishEffects(types, 0x4000, 0x4000, new PoolWorld(), shared);
        var foreign = new byte[0x22]; foreign[0] = 8; shared.Add(foreign);
        Check(fx2.Create(2, 0x1a, 1, 0x100, 0x200, parent, 0xa00) && shared.SlotOf(foreign) == 0 && fx2.Live == 1 && shared.Count == 2 && !fx2.Drives(foreign), "an effect of the scripts goes to the next slot of the pool of the skirmish and does not claim the others");
        for (int i = 0; i < 2000 && fx2.Create(2, 0x1a, 1, 0x100, 0x200, parent, 0xa00); i++) { }
        Check(shared.Count == EffectRecords.Slots && fx2.Live == EffectRecords.Slots - 1 && !shared.Add(new byte[0x22]), "the effects of both kinds fill the 963 slots together");
        // the placing of an effect (Place) against 9727 (the army and the point of the record are compared: the script of the type then rewrites the type, the frame, the layer and the counters) (OriginalEffectPool.Create, verified against the x86 by tools/verify_effect_pool.py) on generated inputs
        var gen = new Random(97); int agree = 0, total = 0, withFlag = 0, refused = 0;
        PoolWorld.Creator[0x19] = 1;   // a living building keeps the flags 1Ch (C55) its scripts raise, so the placed record stays to be compared
        for (int n = 0; n < 30000; n++)
        {
            byte army = (byte)gen.Next(3), type = (byte)gen.Next(0x40), layer = (byte)gen.Next(4);
            if (gen.Next(5) == 0) type |= 0x80;
            uint x = (uint)(gen.Next(5) == 0 ? gen.Next(0x3f00, 0x4100) : gen.Next(0x3f00)), y = (uint)(gen.Next(5) == 0 ? gen.Next(0x3f00, 0x4100) : gen.Next(0x3f00));
            bool full = gen.Next(6) == 0;
            byte realArmy = (type & 0x80) != 0 ? (byte)0 : army, realType = (byte)(type & 0x7f);
            if (types.Script(realArmy, realType) == 0 && fx.Kind(realArmy, realType) < 0) { }   // unknown types are refused by the skirmish only (it has no script for them)
            if (fx.Kind(realArmy, realType) < 0) continue;
            var memory = new EffectMemory { LimitX = 0x4000, LimitY = 0x4000 }; Array.Fill(memory.Pool, (byte)0xff, 0, 0x8100);
            if (full) for (int o = 0; o <= 0x7fde; o += 0x22) memory.Pool[o] = 1;
            var g = new ActionRegs { Eax = army, Ebx = (uint)(type | layer << 8), Ecx = x, Edx = y };
            OriginalEffectPool.Create(memory, g, [0, 0, 0], (a, b, c, d, e, f) => { });
            bool original = g.Ah != 0xff;
            var store = new EffectRecords(); var fxn = new SkirmishEffects(types, 0x4000, 0x4000, new PoolWorld(), store);
            if (full) for (int i = 0; i < EffectRecords.Slots; i++) store.Add(new byte[0x22]);
            PoolWorld.Rand = 8;
            bool ours = fxn.Create(army, type, layer, x, y, parent, 0xa00);
            total++; if ((type & 0x80) != 0) withFlag++; if (!original) refused++;
            bool same = original == ours;
            if (same && original) { var rec = fxn.Record(0); same = rec[1] == memory.Pool[1] && rec.AsSpan(7, 4).SequenceEqual(memory.Pool.AsSpan(7, 4)) && rec.AsSpan(0xc, 4).SequenceEqual(memory.Pool.AsSpan(0xc, 4)); }
            if (same) agree++;;
        }
        PoolWorld.Creator[0x19] = 0;
        Check(total > 500 && agree == total && withFlag > 50 && refused > 50, $"Place agrees with 9727 on {agree} of {total} generated effects ({withFlag} with the army flag, {refused} refused)");
        int placed = 0; for (int i = 0; i < 2000 && fx.Create(2, 0x1a, 1, 0x100, 0x200, parent, 0xa00); i++) placed++;
        Check(placed is > 900 and < 1000 && fx.Live == placed, $"the pool is full after {placed} effects");
        Check(types.Script(1, 0) == 0 && types.Script(1, 200) == 0 && types.Count(1) >= 31 && types.Count(2) >= 40, "A type without a script or beyond the table has none");
    }

    private sealed class PoolWorld : IArmy01EffectWorld
    {
        private static T No<T>() => throw new InvalidOperationException("no service");
        public void Service(int slot, BuildingRegs g) { if (slot == 0xa1) g.Zf = true; else if (slot != 0xad) No<int>(); }   // A1: nothing under the red lightning 1Eh;   // AD: the sparks of the flags (C55) set their frame counters
        public static byte[] Creator = new byte[0x50];
        public byte[] ObjectAt(uint rel) => Creator;
        public byte[] Template71(uint rel) => new byte[0x80];
        public byte StateByte() => 0;   // the wind of the flags 1Ch (C55), which are pure scripts since 14.12
        public void Sound35(uint eax) { }   // the lightnings 1Eh..20h ask for the sound 14h
        public static byte Rand = 0;
        public byte Random() => Rand;
        public byte Random10D() => No<byte>();
        public byte[] Found => No<byte[]>();
        public byte[] TemplateRaw => No<byte[]>();
        public uint Limit0 => 0x4000;
        public uint Limit4 => 0x4000;
        public bool Effect19(uint eax, uint ebx, uint ecx, uint edx, uint a, uint b, uint c) => No<bool>();
        public (byte[] Part, uint Ptr) Part6D() => No<(byte[], uint)>();
        public byte[] Service1B7(byte al) => No<byte[]>();
        public byte Tick => 0;
        public void Jump(uint target, uint eax, uint ebx) => No<int>();
    }
}
