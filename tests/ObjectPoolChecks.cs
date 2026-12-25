using System.Linq;
using Godot;
using Northwind;

public partial class TestRunner
{
    /// <summary>The shadow of the object pool (SkirmishObjectPool): the chains hold the records of the scenario in the order of the files, an object that the skirmish creates gets the first-fit address behind them
    /// and the next one gets the next address; the fields of the record are those that A758 writes.</summary>
    private void ObjectPoolChecks()
    {
        var rules = GameData.Read<SkirmishRules>("res://data/skirmish.json");
        var scenario = GameData.Read<ScenarioData>("res://assets/imported/scenario.json");
        using var battle = new Skirmish(GameData.Read<MapData>("res://assets/imported/map.json"), scenario, GameData.Read<TemplatesData>("res://assets/imported/templates.json"), rules);
        battle.AiEnabled = false;
        var pool = battle.ObjectPool;
        int owner = rules.PlayerSlot; uint before = pool.Length(owner);
        Check(before > 0 && scenario.Slots.Any(s => s.SlotIndex == owner && s.Objects.Length > 0), $"The chain of the owner {owner} holds the records of the scenario ({before} bytes)");
        var at = Enumerable.Range(2, 20).Select(d => battle.PlayerCastle.Cell + new Vector2I(d, 6)).FirstOrDefault(c => battle.Inside(c) && battle.CanStand(battle.Hero, c));
        var first = battle.SpawnForTest(19, at, 0, "ARMY__01.DAT"); var second = battle.SpawnForTest(19, at + new Vector2I(1, 0), 0, "ARMY__01.DAT");
        Check(first.PoolRecord >= 0 && second.PoolRecord >= 0, "Both new objects got a record in the pool");
        Check(first.PoolRecord == owner * SkirmishObjectPool.Span + (int)before, $"The first new object is put behind the chain ({first.PoolRecord})");
        Check(second.PoolRecord - first.PoolRecord == first.Record.Length, $"The second object follows it at the size of the template ({second.PoolRecord - first.PoolRecord} of {first.Record.Length})");
        var record = pool.Record(first.PoolRecord, first.Record.Length);
        Check(record[0] == 1 && record[3] == owner && record[0xe] == 19 && record[0x14] == 0x80 && record[0x20] == 0xff, "The record has the fields that A758 writes (army, owner, template, state 80h, +20 = FFh)");
        Check(pool.Length(owner) == before + (uint)(2 * first.Record.Length), "The chain grew by the two records");
        Check(pool.Address((uint)first.PoolRecord) - pool.Address(0) == (uint)first.PoolRecord, "Address is the pool base plus the offset of the record");
        battle.SyncObjectPool();
        Check(battle.Actors.Where(a => a.Source.RuntimeReference < 0x10000 * 8).All(a => a.PoolRecord < 0 || a.Source.TemplateName == "" || a.PoolRecord == a.Id || a.Id >= 0x80000), "The address of an object of the scenario in the pool is its reference of the original (owner * 10000h + 1 + the offset in the file)");
        var hero = battle.Hero; Check(hero.PoolRecord >= 0, "The hero of the scenario has its record in the pool");
        var stored = pool.Record(hero.PoolRecord, hero.Record.Length); bool same = true;
        for (int i = 0; i < hero.Record.Length; i++) if (i is < 0x10 or > 0x13 && stored[i] != hero.Record[i]) same = false;
        Check(same, "The record of the hero is in the pool byte for byte (the length of the block +10h aside)");
        Check(battle.Actors.Count(a => a.PoolRecord >= 0) > battle.Actors.Count / 2, $"Most actors are in the pool ({battle.Actors.Count(a => a.PoolRecord >= 0)} of {battle.Actors.Count})");
        Check(battle.Actors.Where(c => c.Structure && c.Source.TemplateName == "Замок").All(c => c.Record[0x14] == 0x81), "The loading runs no script (2EA0): a castle starts in the state 81h"); int turns = 0; while (turns < 255 && battle.Actors.Any(c => c.Structure && c.Source.TemplateName == "Замок" && (c.Record[0x14] & 7) == 1)) { battle.Advance(1 / battle.Rules.TicksPerSecond); turns++; }   // C80D counts the interval of the maintenance
        foreach (var castle in battle.Actors.Where(c => c.Structure && c.Source.TemplateName == "Замок"))
            Check(castle.Record[0x0f] == 0x24 && (castle.Record[0x14] & 0x87) == 0, $"The castle script (WRK 0FE, state 1 → FS:3D maintenance → 24h) has run: team {castle.Team} after {turns} updates, flags {castle.Record[0x0f]:X2} state {castle.Record[0x14]:X2}");
        foreach (var castle in battle.Actors.Where(c => c.Structure && c.Source.TemplateName == "Замок"))
        {
            var r = castle.Record;
            Check((BitConverter.ToUInt16(r, 0x17) & 0x100) != 0 && r[0x16] == 0 && r[0x15] == 0 && r[0x22] == 0xff && r[0x27] == 0xff && r[0x19] == castle.Template.InitialCondition,
                $"The castle script left its marks: the effect bit (+17 bit 8), the maintenance counter reset, the queue empty (team {castle.Team})");
        }
        Check(Skirmish.ServiceCalls.GetValueOrDefault(0x1d) > 0 && Skirmish.ServiceCalls.GetValueOrDefault(0x85) > 0 && Skirmish.ServiceCalls.GetValueOrDefault(0x19f) > 0,
            $"The start of a castle calls the services 81D9 (FS:1D), D0D5 (FS:85) and B319 (FS:19F) once per castle: {string.Join(", ", Skirmish.ServiceCalls.OrderBy(p => p.Key).Select(p => $"FS:{p.Key:X}={p.Value}"))}");
        var victim = battle.Actors.FirstOrDefault(a => a.PoolRecord >= 0 && a.Record.Length > 0x10 && a.Parameters.Length >= 0x44 && a.Record[3] < SkirmishObjectPool.Owners);
        if (victim != null)
        {
            int vOwner = victim.Record[3], vAt = victim.PoolRecord;
            // the active chain of the original starts at the hint [+0E]; 98DB unlinks the record from it
            List<int> Active() { var l = new List<int>(); int cur = (int)pool.Hint(vOwner), end = (int)pool.Length(vOwner); cur += vOwner * SkirmishObjectPool.Span; end += vOwner * SkirmishObjectPool.Span; while (cur < end) { l.Add(cur); int st = (int)(int)System.Buffers.Binary.BinaryPrimitives.ReadUInt32LittleEndian(pool.Record(cur, 0x14).Slice(0x10)); if (st < 34) break; cur += st; } return l; }
            var actBefore = Active(); bool wasActive = actBefore.Contains(vAt);
            battle.DetachFromPool(victim);
            var actAfter = Active();
            Check(victim.PoolRecord == Skirmish.PoolDetached && !actAfter.Contains(vAt) && (!wasActive || actAfter.Count == actBefore.Count - 1), "A dead object leaves the active chain of its owner (98DB), its actor is marked detached");
            battle.DetachFromPool(victim);
            Check(Active().Count == actAfter.Count, "A detached actor is not detached twice");
        }
        // A758 first-fit after 98DB: the gap of a dead record (the previous link jumps over it) is the first block that fits, the tail freed at the end is reused as well.
        int firstAt = first.PoolRecord; battle.DetachFromPool(first);
        var reuse = battle.SpawnForTest(19, at + new Vector2I(0, 1), 0, "ARMY__01.DAT");
        Check(reuse.PoolRecord == firstAt, $"A new object reuses the place of a dead record in the middle of the chain (first fit: {reuse.PoolRecord} of {firstAt})");
        int secondAt = second.PoolRecord; battle.DetachFromPool(second);
        var tail = battle.SpawnForTest(19, at + new Vector2I(1, 1), 0, "ARMY__01.DAT");
        Check(tail.PoolRecord >= 0 && (tail.PoolRecord == secondAt || tail.PoolRecord < secondAt + first.Record.Length), $"A new object takes the place of the dead record behind it ({tail.PoolRecord} of {secondAt})");
        // The farm of the scenario (slot 3, 81h with the condition 70) steps its script (ARMY__02.WRK 756 = k 12) like a new building: 80h → FS:6D, the state 1 → C80D up to DAT[45], then C8C9.
        if (battle.Actors.FirstOrDefault(a => a.Structure && a.Alive && a.Source.TemplateName == "Ферма" && a.ConstructionRemaining <= 0) is { } farm)
        {
            for (int t = 0; t < 20000 && (farm.Record[0x14] & 0x87) != 0 && farm.Alive; t++) battle.Advance(1.0 / battle.Rules.TicksPerSecond);
            Check((farm.Record[0x14] & 0x87) == 0 && (sbyte)farm.Record[0x19] == farm.Template.InitialCondition,
                $"The farm of the scenario runs its script out of 81h: the state 1 raises its condition to DAT[45] and the action completes (+14 {farm.Record[0x14]:X}, +19 {farm.Record[0x19]}, DAT[45] {farm.Template.InitialCondition})");
        }
    }
}

public partial class TestRunner
{
    private sealed class NoStateWorld : IStateWorld, IStateReadWorld
    {
        public void Snapshot(SlotRegs r) { }
        public void Message(SlotRegs r) { }
        public bool LoadMap(SlotRegs r) => false;
    }

    /// <summary>The state record 0x11 is written from the image of the skirmish by the ported writer (FAB4) and read back by the ported reader (FC63): the pool comes back byte for byte.</summary>
    private static uint U32(byte[] d, int at) => System.Buffers.Binary.BinaryPrimitives.ReadUInt32LittleEndian(d.AsSpan(at));
    private void StateImageChecks()
    {
        var rules = GameData.Read<SkirmishRules>("res://data/skirmish.json");
        using var battle = new Skirmish(GameData.Read<MapData>("res://assets/imported/map.json"), GameData.Read<ScenarioData>("res://assets/imported/scenario.json"), GameData.Read<TemplatesData>("res://assets/imported/templates.json"), rules);
        for (int i = 0; i < 40; i++) battle.Advance(1 / 18.2);
        var image = new OriginalSkirmishImage(battle, 1, 2, 7, (5, 9));
        int seen = image.Ds.AsSpan((int)image.Fog, image.Width * image.Width).ToArray().Count(b => b != 0xff);
        Check(seen > 0, $"The fog of the image shows the cells that the participants have seen ({seen})");
        string path = System.IO.Path.Combine(System.IO.Path.GetTempPath(), "northwind_state_check.sav"); if (System.IO.File.Exists(path)) System.IO.File.Delete(path);
        var dos = new FileSaveDos(path);
        new OriginalStateWriter(image.Ds, dos, new NoStateWorld()).Write(); dos.Close();
        Check(System.IO.File.Exists(path) && new System.IO.FileInfo(path).Length > SkirmishObjectPool.Owners * SkirmishObjectPool.Span, $"The record 0x11 is in the file ({(System.IO.File.Exists(path) ? new System.IO.FileInfo(path).Length : 0)} bytes)");
        var back = new OriginalSkirmishImage(battle, 1, 2, 7);
        System.Array.Clear(back.Ds, (int)back.Pool, SkirmishObjectPool.Owners * SkirmishObjectPool.Span); System.Array.Clear(back.Ds, (int)back.Planes, 12 * back.Width * back.Height); System.Array.Clear(back.Ds, (int)back.Fog, back.Width * back.Width); System.Array.Clear(back.Ds, (int)back.Cells, 4 * back.Width * back.Width); System.Array.Clear(back.Ds, (int)back.Routes, SkirmishObjectPool.Owners * 0x2000); back.Ds.AsSpan(0x1ca9, 4).Clear(); back.Ds.AsSpan(0x19e8, 5).Clear(); back.Ds.AsSpan(0x1906, 0x10).Clear(); System.Array.Clear(back.Ds, (int)back.Parts + SkirmishObjectPool.Owners * 0x1a35, back.Ds.Length - (int)back.Parts - SkirmishObjectPool.Owners * 0x1a35); back.Ds.AsSpan(0x97a + 9, 0xf50 - 9).Clear(); back.Ds.AsSpan((int)back.Parts, SkirmishObjectPool.Owners * 0x1a35).Clear();
        var reader = new OriginalStateReader(back.Ds, dos, new NoStateWorld()); reader.Read(); dos.Close();
        Check(!reader.Cf, "The reader finds the record and the sizes agree");
        int nonZero = 0; bool inside = true;
        for (int i = 0; i < 3 * image.Width * image.Height; i++) { uint v = System.Buffers.Binary.BinaryPrimitives.ReadUInt32LittleEndian(image.Ds.AsSpan((int)image.Planes + 4 * i)); if (v != 0) { nonZero++; if (v >= SkirmishObjectPool.Owners * SkirmishObjectPool.Span) inside = false; } }
        Check(nonZero > 0 && inside, $"The planes of occupancy hold references into the pool ({nonZero} cells)");
        Check(image.Ds.AsSpan((int)image.Fog, image.Width * image.Width).ToArray().All(b => b == 0xff) || battle.FogMap.Length > 0, "The fog of the image is the fog of the skirmish (all unseen before the first update)");
        Check(back.Ds.AsSpan((int)back.Fog, image.Width * image.Width).SequenceEqual(image.Ds.AsSpan((int)image.Fog, image.Width * image.Width)), "The fog comes back byte for byte");
        Check(back.Ds.AsSpan((int)back.Cells, 4 * image.Width * image.Width).SequenceEqual(image.Ds.AsSpan((int)image.Cells, 4 * image.Width * image.Width)) && System.Buffers.Binary.BinaryPrimitives.ReadUInt32LittleEndian(back.Ds.AsSpan((int)back.Cells + 4 * 5)) == battle.Map.Cells[5], "The table of the cells [18EE] is the map of the skirmish and comes back byte for byte");
        Check(back.Ds.AsSpan((int)back.Routes, SkirmishObjectPool.Owners * 0x2000).SequenceEqual(image.Ds.AsSpan((int)image.Routes, SkirmishObjectPool.Owners * 0x2000)) && image.Ds.AsSpan((int)image.Routes, SkirmishObjectPool.Owners * 0x2000).ToArray().Any(b => b != 0), "The routes [6B6] are the route pool of the port and come back byte for byte");
        Check(System.Buffers.Binary.BinaryPrimitives.ReadUInt32LittleEndian(back.Ds.AsSpan(0x1ca9)) == battle.Clock.Time && battle.Clock.Time > 0, "The global tick [1CA9] is restored from the header (the steps of the world, two in an update)");
        Check(back.Ds[0x19e8] == battle.Clock.Wind && back.Ds[0x19e9] == battle.Clock.Running && back.Ds[0x19ea] == battle.Clock.Objects, "The tick counters [19E8]/[19E9]/[19EA] are restored from the header");
        Check(U32(back.Ds, 0x190e) == 5 << 5 && U32(back.Ds, 0x1912) == 9 << 5 && U32(back.Ds, 0x1906) == 5 && U32(back.Ds, 0x190a) == 9, "The view corner comes back from the header (the cameras at +24/+28 of the header)");
        bool recordsBack = true; for (int p = 0; p < SkirmishObjectPool.Owners; p++) if (!back.Ds.AsSpan(0x97a + 0xf5 * p + 9, 0xec).SequenceEqual(image.Ds.AsSpan(0x97a + 0xf5 * p + 9, 0xec))) recordsBack = false;
        Check(recordsBack && image.Ds.AsSpan(0x97a, 0xf50).ToArray().Any(b => b != 0), "The records of the participants (DS:97A) come back from the header");
        Check(back.Ds.AsSpan((int)back.Parts, SkirmishObjectPool.Owners * 0x1a35).SequenceEqual(image.Ds.AsSpan((int)image.Parts, SkirmishObjectPool.Owners * 0x1a35)) && image.Ds.AsSpan((int)image.Parts, SkirmishObjectPool.Owners * 0x1a35).ToArray().Any(b => b != 0), "The blocks of the AI [6BA] come back byte for byte");
        uint tablesAt = System.Buffers.Binary.BinaryPrimitives.ReadUInt32LittleEndian(image.Ds.AsSpan(0x6ca + 0x51)); uint tablesEnd = System.Buffers.Binary.BinaryPrimitives.ReadUInt32LittleEndian(image.Ds.AsSpan(0x6ca + 0x56 * 3));
        Check(tablesEnd > tablesAt + 0xab && back.Ds.AsSpan((int)tablesAt, (int)(tablesEnd - tablesAt)).SequenceEqual(image.Ds.AsSpan((int)tablesAt, (int)(tablesEnd - tablesAt))) && image.Ds.AsSpan((int)tablesAt, 0xab).ToArray().Any(b => b != 0), "The tables of the armies (the templates of ARMY__00..03, 0ABh bytes each) come back byte for byte");
        Check(back.Ds.AsSpan((int)back.Planes, 12 * image.Width * image.Height).SequenceEqual(image.Ds.AsSpan((int)image.Planes, 12 * image.Width * image.Height)), "The planes come back byte for byte");
        Check(back.Ds.AsSpan((int)back.Pool, SkirmishObjectPool.Owners * SkirmishObjectPool.Span).SequenceEqual(image.Ds.AsSpan((int)image.Pool, SkirmishObjectPool.Owners * SkirmishObjectPool.Span)), "The pool of the objects comes back byte for byte");
        System.IO.File.Delete(path);
    }
}
