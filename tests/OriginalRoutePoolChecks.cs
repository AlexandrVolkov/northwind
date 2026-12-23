using System.Buffers.Binary;
using System.Security.Cryptography;
using System.Text.Json;
using Godot;
using Northwind;

public partial class TestRunner
{
    private void OriginalRoutePoolChecks()
    {
        using var doc = GameData.Read<JsonDocument>("res://tests/fixtures/route-pool.json"); var f = doc.RootElement;
        int[] Values(string key) => f.GetProperty(key).EnumerateArray().Select(v => v.GetInt32()).ToArray();
        using var hash = IncrementalHash.CreateHash(HashAlgorithmName.SHA256); int count = 0;
        void Verify(string name)
        {
            var expected = f.GetProperty("results").GetProperty(name);
            Check(count == expected.GetProperty("case_count").GetInt32(), $"Route pool {name} coverage");
            Check(Convert.ToHexStringLower(hash.GetHashAndReset()) == expected.GetProperty("sha256").GetString(), $"Route pool {name} matches original x86"); count = 0;
        }
        Check(f.GetProperty("format_version").GetInt32() == 1, "Route pool fixture schema");
        var pool = new OriginalRoutePool(); var bytes = new byte[32 * OriginalRoutePool.OwnerBytes]; var raw = new byte[49];
        foreach (int seed in Values("seeds")) foreach (int owner in Values("owners"))
        foreach (int occupied in Values("occupied")) foreach (int length in Values("lengths"))
        {
            int start = owner * 8192;
            for (int i = 0; i < 8192; i++) bytes[start + i] = (byte)(i * 37 + seed);
            for (int block = 0; block < 128; block++) bytes[start + block * 64] = block < occupied ? (byte)0 : (byte)255;
            pool.LoadBytes(bytes); Array.Clear(raw); raw[3] = (byte)owner; raw[0x25] = (byte)seed;
            OriginalRoutePool.SetCursor(raw, OriginalRoutePool.NoRoute);
            var directions = new byte[length + 5];
            for (int i = 0; i < length; i++) directions[i] = (byte)((i * 3 + seed) & 7);
            directions[length] = 8;
            hash.AppendData(new byte[] { pool.Allocate(raw, directions) ? (byte)1 : (byte)0 });
            hash.AppendData(raw.AsSpan(0x28, 4)); hash.AppendData(pool.Bytes.Slice(start, 8192)); count++;
        }
        Verify("allocation");
        foreach (int owner in Values("owners")) foreach (int offset in new[] { 0, 1, 62, 63 })
        for (int value = 0; value < 256; value++) for (int high = 0; high < 2; high++) for (int reached = 0; reached < 2; reached++)
        {
            int start = owner * 8192; Array.Clear(bytes, start, 8192); bytes[start + 64] = 2; bytes[start + 64 + offset] = (byte)value;
            pool.LoadBytes(bytes); Array.Clear(raw); raw[3] = (byte)owner;
            OriginalRoutePool.SetCursor(raw, (uint)((start + 64 + offset) * 2 + high));
            byte nibble = pool.Peek(raw), status = 0;
            if ((nibble & 8) != 0) { pool.Release(raw); status = reached == 1 ? (byte)2 : (byte)1; nibble = 255; }
            hash.AppendData(new byte[] { status, nibble }); hash.AppendData(raw.AsSpan(0x28, 4)); hash.AppendData(pool.Bytes.Slice(start + 64, 64)); count++;
        }
        Verify("read_release");
        foreach (int owner in Values("owners"))
        for (int index = -1; index < 16384; index++)
        {
            int start = owner * 8192;
            for (int i = 0; i < 8192; i++) bytes[start + i] = (byte)(i * 37 + 7);
            pool.LoadBytes(bytes); Array.Clear(raw); raw[3] = (byte)owner;
            OriginalRoutePool.SetCursor(raw, index == -1 ? uint.MaxValue : (uint)(owner * 16384 + index));
            pool.Release(raw); hash.AppendData(raw.AsSpan(0x28, 4)); hash.AppendData(pool.Bytes.Slice(start, 8192)); count++;
        }
        Verify("release");
    }
    private void PackedRouteIntegrationChecks()
    {
        var pool = new OriginalRoutePool(2);
        var first = new SkirmishRoute(); var second = new SkirmishRoute(); var other = new SkirmishRoute();
        var a = new byte[49]; var b = new byte[49]; var c = new byte[49]; c[3] = 1;
        first.Attach(pool, a); second.Attach(pool, b); other.Attach(pool, c);
        Vector2I[] path = [new(10,10),new(11,10),new(11,11),new(10,12),new(9,11)];
        Check(first.Set(path) && second.Set(path) && other.Set(path) && OriginalRoutePool.Cursor(a) == 0 && OriginalRoutePool.Cursor(b) == 128 && OriginalRoutePool.Cursor(c) == 16384,
            "Live routes share a pool, use first free block, and separate owners");
        Check(first.SequenceEqual(path.Skip(1)) && first.Peek() == path[1], "Packed route enumeration and peek preserve all eight direction encoding");
        Check(first.Dequeue() == path[1] && OriginalRoutePool.Cursor(a) == 1 && first.SequenceEqual(path.Skip(2)), "Step consumption advances native cursor and preview without changing the other route");
        first.Clear(); Check(OriginalRoutePool.Cursor(a) == uint.MaxValue && second.Count == 4 && second.Peek() == path[1], "Cancellation frees only the caller's route");
        Check(first.Set(path) && OriginalRoutePool.Cursor(a) == 0, "Cancelled route block can be reused");
        while (first.Count > 0) first.Dequeue();
        Check(OriginalRoutePool.Cursor(a) == uint.MaxValue && pool.Bytes[0] == 255, "Prototype releases a route after its last admitted step");
        var longPath = Enumerable.Range(0, 201).Select(x => new Vector2I(x, 10)).ToArray();
        Check(first.Set(longPath) && first.Count == 125 && first.Last() == longPath[125], "Long AStar paths use a safe terminated prefix, retaining the external destination for replanning");
        first.Clear(); second.Clear(); other.Clear();
        BinaryPrimitives.WriteUInt32LittleEndian(a.AsSpan(0x28), 0x0a100b30);
        first.Clear(); Check(OriginalRoutePool.Cursor(a) == 0x0a100b30 && first.Set(path),
            "Idle route cancellation preserves the worker's tree-coordinate union; the next route can reuse that field");
        first.Clear();
        // +28 overwritten while the mirror is live (the swing 93AD writes coordinates there; 20.12 a horde worker had +28 = 0): a value outside the owner's region is not its cursor, Clear releases nothing
        Check(first.Set(path) && other.Set(path) && OriginalRoutePool.Cursor(a) == 0, "Two owners hold live routes");
        BinaryPrimitives.WriteUInt32LittleEndian(c.AsSpan(0x28), 0);
        other.Clear(); Check(pool.Bytes[0] != 255 && first.Count == 4 && first.Peek() == path[1] && other.Count == 0 && OriginalRoutePool.Cursor(c) == 0,
            "A mirror whose +28 lies in another owner's region forgets its route and leaves that owner's block alone");
        first.Clear(); Check(pool.Bytes[16384 / 2] != 255, "The overwritten owner's block stays taken, as in the original (nothing releases it)");
        OriginalRoutePool.SetCursor(c, 16384); pool.Release(c);   // tidy up for the arena checks below
        // The same owner (G9, docs/record28-writers.md): the swing 93DF writes the coordinates of a vanished target as 0 into +28 of a walker of participant 0; cursor 0 is the block 0 of that owner
        Check(first.Set(path) && second.Set(path) && OriginalRoutePool.Cursor(a) == 0 && OriginalRoutePool.Cursor(b) == 128, "Two walkers of one owner hold blocks 0 and 1");
        BinaryPrimitives.WriteUInt32LittleEndian(b.AsSpan(0x28), 0);
        second.Clear(); Check(pool.Bytes[0] != 255 && first.Count == 4 && first.Peek() == path[1] && second.Count == 0 && pool.Bytes[64] != 255,
            "A mirror whose +28 left its own block releases nothing: the other walker's block 0 is kept, its own block stays taken as in the original");
        OriginalRoutePool.SetCursor(b, 128); pool.Release(b); first.Clear();
        var leases = new List<SkirmishRoute>();
        for (int i = 0; i < 128; i++) { var r = new SkirmishRoute(); r.Attach(pool, new byte[49]); if (r.Set(path)) leases.Add(r); }
        Check(leases.Count == 128 && !first.Set(path) && first.Count == 0, "Full owner arena rejects a route without overwriting other actors");
        leases[37].Clear(); Check(first.Set(path) && OriginalRoutePool.Cursor(a) == 37 * 128, "A released interior block resolves arena exhaustion");
        first.Clear(); foreach (var route in leases) route.Clear();
        Check(Enumerable.Range(0,256).All(i => pool.Bytes[i * 64] == 255), "Stop and completion leave all per-owner route blocks free");
        LongPackedMoveChecks(); RouteReleaseChecks(); EarlyRouteChecks(); StruckDownChecks();
    }
    /// <summary>72D3 → 8120: the end of a walk gives the block back. An owner has 128 blocks; before 23.12 the end of a walk released nothing, the swing (93C6) or the next walk (70EF) wrote over +28,
    /// and after some 128 such walks the whole settlement stood still for good. A battle with chases and blows: every taken block must belong to a unit whose cursor stands in it.</summary>
    private void RouteReleaseChecks()
    {
        using var battle = CreateSkirmish(); var pool = battle.RoutePool; int taken = 0, walks = 0, swings = 0; var lost = new HashSet<int>();
        var men = battle.Actors.Where(a => a.Alive && !a.Structure && !a.Worker && a.Team == 0).Select(a => a.Id).ToArray();
        for (int tick = 0; tick < 3000; tick++)
        {
            if (tick % 200 == 0 && battle.Actors.Where(a => a.Alive && !a.Structure && a.Team == 1).OrderBy(a => a.Cell.DistanceSquaredTo(battle.Hero.Cell)).FirstOrDefault() is { } foe) battle.Attack(men, foe.Id);
            battle.Advance(1 / 18.2);
            var held = new HashSet<int>();
            foreach (var a in battle.Actors)
            {
                if (a.Structure || a.Record.Length < 0x2d) continue;
                if ((a.Record[0x2d] & 15) == 2) walks++; if ((a.Record[0x2d] & 15) == 3) swings++;
                if (OriginalRoutePool.Cursor(a.Record) is var c && c / 2 < pool.Bytes.Length) held.Add((int)(c / 2) / OriginalRoutePool.BlockBytes);
            }
            for (int k = 0; k < pool.Bytes.Length / OriginalRoutePool.BlockBytes; k++) if (pool.Bytes[k * OriginalRoutePool.BlockBytes] != 255) { taken++; if (!held.Contains(k)) lost.Add(k); }
        }
        Check(taken > 1000 && walks > 1000 && swings > 100, $"The battle walks and strikes: {taken} taken blocks, {walks} steps, {swings} swings");
        Check(lost.Count == 0, $"Every taken block of the route pool belongs to a walking unit: {lost.Count} blocks lost");
    }
    /// <summary>70EF: the walk that the motion automaton starts itself writes over the cursor +28; a route the planner of the port stored before it goes back to the pool first (23.12: lost blocks on the maps 1 and 9 after half an hour).</summary>
    private void EarlyRouteChecks()
    {
        using var battle = CreateSkirmish(); var pool = battle.RoutePool;
        var man = battle.Actors.First(a => a.Alive && !a.Structure && !a.Worker && a.Team == 0 && a != battle.Hero);
        for (int i = 0; i < 40 && (man.Record[0x2d] & 15) != 0; i++) battle.Advance(1 / 18.2);
        Check(man.Route.Set([man.Cell, man.Cell + new Vector2I(0, 1), man.Cell + new Vector2I(0, 2)]), "The planner stores a route before the walk");
        int block = (int)(OriginalRoutePool.Cursor(man.Record) / 2) / OriginalRoutePool.BlockBytes; var goal = man.Cell + new Vector2I(0, 3);
        man.Record[0x22] = (byte)goal.X; man.Record[0x23] = (byte)goal.Y; man.Record[0x24] = 0; man.Record[0x14] = 1; man.Record[0x2d] = 0x20;
        bool walked = false;
        for (int i = 0; i < 200; i++) { battle.Advance(1 / 18.2); walked |= (man.Record[0x2d] & 15) == 2; }
        var held = battle.Actors.Where(a => !a.Structure && a.Record.Length > 0x2c).Select(a => (int)(OriginalRoutePool.Cursor(a.Record) / 2) / OriginalRoutePool.BlockBytes).ToHashSet();
        Check(walked && (pool.Bytes[block * OriginalRoutePool.BlockBytes] == 255 || held.Contains(block)), $"A walk that starts from the state 0 gives the early route back (walked {walked}, block {block} taken by nobody)");
    }
    /// <summary>80C4: the contact blow of a rider writes 0 into +19 of the unit in front; that unit dies at its own turn (90EF → 95D3), its footprint and its route are given back.</summary>
    private void StruckDownChecks()
    {
        using var battle = CreateSkirmish(); var hero = battle.Hero;
        var victim = battle.Actors.First(a => a.Alive && !a.Structure && !a.Worker && a != hero && a.Record[3] == hero.Record[3]);
        battle.Move([victim.Id], victim.Cell + new Vector2I(4, 0)); for (int i = 0; i < 12; i++) battle.Advance(1 / 18.2);
        Check(battle.Occupancy.Cells.ToArray().Contains(victim.Id), "The unit stands on the plane");
        victim.Record[0x19] = 0; victim.Record[0x17] = (byte)(victim.Record[0x17] & 0xe0 | 0x11);   // 80C4..80CC
        for (int i = 0; i < 4; i++) battle.Advance(1 / 18.2);
        Check(victim.Removed && !battle.Occupancy.Cells.ToArray().Contains(victim.Id) && OriginalRoutePool.Cursor(victim.Record) == OriginalRoutePool.NoRoute,
            $"The unit struck down in a contact dies: its cell and its route are free (removed {victim.Removed}, cursor {OriginalRoutePool.Cursor(victim.Record):X})");
        for (int i = 0; i < 400 && victim.Dying; i++) battle.Advance(1 / 18.2);
        Check(!victim.Dying, "Its death runs to the end");
    }
    private void LongPackedMoveChecks()
    {
        using var battle = CreateSkirmish(); var hero = battle.Hero;
        // An open arena exercises repeated original search windows on a distant order.
        int width = battle.Map.Width;
        var properties = Convert.FromHexString(battle.Map.SegmentPropertiesHex);
        uint ground = (uint)Enumerable.Range(0, properties.Length / 8).First(i => properties[i * 8] == 0 && battle.Map.Terrain[i] == "ground");
        Array.Fill(battle.Map.Cells, ground); battle.Occupancy.LoadCells(new uint[3 * width * battle.Map.Height]);
        foreach (var actor in battle.Actors.Where(a => a != hero)) actor.Health = 0;
        // Keep the objective alive so this movement scenario does not finish the battle.
        battle.Objective.Health = 100;
        BinaryPrimitives.WriteUInt32LittleEndian(hero.Record.AsSpan(4), 10 * 32 + 16);
        BinaryPrimitives.WriteUInt32LittleEndian(hero.Record.AsSpan(8), 10 * 32 + 16);
        battle.Occupancy.WriteFootprint(1, 1, hero.Record[0x0d], 10 * 32 + 16, 10 * 32 + 16, hero.Id);
        var goal = new Vector2I(110,50);
        // the adapter plans the first prefix at once (16 cells); under the original brain the order is the point +22/+23 and 48h in +14 (4749..4759), 7FA7 searches when the walk starts
        Check(battle.Move([hero.Id],goal) == 1 && (battle.IsBrainLed(hero) ? (hero.Record[0x14] & 0x78) == 0x48 && hero.Record[0x22] == goal.X && hero.Record[0x23] == goal.Y : hero.Route.Count == 16) && hero.Goal == goal, "Ordinary long move keeps its goal beyond the native 16-cell search window");
        for (int i = 0; i < 3000 && (hero.Cell != goal || hero.Stepping); i++) battle.Advance(.1);
        Check(hero.Cell == goal && !hero.Stepping && hero.Route.Count == 0 && OriginalRoutePool.Cursor(hero.Record) == uint.MaxValue,
            $"Ordinary movement replans after each native prefix and reaches its final destination: {hero.Cell}");
        Check(battle.Occupancy.Cells.ToArray().Count(v => v == hero.Id) == 1, "Long packed movement leaves no stale occupancy");
    }
}
