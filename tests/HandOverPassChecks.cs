using System.Buffers.Binary;
using System.Text.Json;
using Godot;
using Northwind;

public partial class TestRunner
{
    /// <summary>The old record after D1BA, update by update, against NORWIND.EXE (tools/make_handover_pass_oracle.py, docs/handover-pass.md): every byte of the record except its place and layer on the map, its owner, its stride and +1C (the
    /// addresses of the port are other numbers), the effects asked for at its point, the turn of 98DB, the losses +19F5/+19F9 of the one who had it, and the copy.</summary>
    private void HandOverPassChecks()
    {
        using var file = JsonDocument.Parse(Godot.FileAccess.GetFileAsString("res://tests/fixtures/handover-pass.json"));
        foreach (var c in file.RootElement.GetProperty("cases").EnumerateArray()) HandOverPassCase(c);
        CapturedStoresCheck(); MovedSelectionCheck();
    }
    private static bool Masked(int at) => at is 3 or (>= 4 and < 0x0c) or 0x0d or (>= 0x10 and < 0x14) or (>= 0x1c and < 0x20);
    private void HandOverPassCase(JsonElement c)
    {
        string name = c.GetProperty("name").GetString()!, kind = c.GetProperty("kind").GetString()!; int template = c.GetProperty("template").GetInt32();
        using var battle = CreateFundedSkirmish(); battle.AiEnabled = false;
        byte low = (byte)Math.Min(battle.Rules.PlayerSlot, battle.Rules.EnemySlot), high = (byte)Math.Max(battle.Rules.PlayerSlot, battle.Rules.EnemySlot);
        byte from = c.GetProperty("old_owner").GetInt32() == 0 ? low : high, to = c.GetProperty("new_owner").GetInt32() == 0 ? low : high; int Team(byte slot) => slot == battle.Rules.PlayerSlot ? 0 : 1;
        var before = Convert.FromHexString(c.GetProperty("before").GetString()!); var rows = c.GetProperty("rows").EnumerateArray().ToArray();
        // The map holds nobody else, as in the oracle: B319 of a castle would hand the far building over again, a tower would see its enemies.
        battle.LocalVictory = false; var home = battle.Hero.Cell; var spot = (from x in Enumerable.Range(8, battle.Map.Width - 16) from y in Enumerable.Range(8, battle.Map.Height - 16) let at = new Vector2I(x, y)
            where Math.Max(Math.Abs(x - home.X), Math.Abs(y - home.Y)) > 24 && battle.ProbeMill(at).Status == ConstructionPlacementStatus.Clear && battle.ProbeMill(at + new Vector2I(-3, 0)).Status == ConstructionPlacementStatus.Clear select at).First();
        foreach (var other in battle.Actors.Where(a => a != battle.Hero).ToArray()) { battle.Occupancy.ClearReference(other.Id); battle.DetachFromPool(other); battle.Actors.Remove(other); }
        battle.SetAiResources((byte)battle.Rules.EnemySlot, new ResourceQuad(0, 0, 500, 500)); battle.SetResources(new ResourceQuad(0, 0, 500, 500));   // the stores of the oracle
        var actor = battle.SpawnForTest(template, spot, Team(from), c.GetProperty("army").GetInt32() == 1 ? "ARMY__01.DAT" : "ARMY__02.DAT");
        SkirmishActor? man = null; bool own = kind != "given"; byte army = actor.Record[0];
        if (own) { man = battle.SpawnForTest(1, spot + new Vector2I(-6, 0), Team(to)); }
        for (int k = 0; k < before.Length; k++) if (k != 0 && !Masked(k)) actor.Record[k] = before[k];
        if (kind == "capture") { man!.Record[0x17] |= 0x80; battle.Occupancy.ClearReference(man.Id); BinaryPrimitives.WriteUInt32LittleEndian(actor.Record.AsSpan(0x1c), man.Id); }
        if (kind == "crew") { var gate = actor.Cell + new Vector2I(1, 0); Teleport(battle, man!, (uint)gate.X * 32 + 16, (uint)gate.Y * 32 + 16); man!.Record[0x17] |= 0x40; }
        if (name.StartsWith("given mine visited"))
        {
            int ex = (sbyte)actor.Parameters[0x53], ey = (sbyte)actor.Parameters[0x54]; if (ex == 0 && ey == 0) ex = -(actor.Parameters[3] * 16 + 16);
            battle.SpawnForTest(1, new Vector2I(((int)actor.Position.X + ex) >> 5, ((int)actor.Position.Y + ey) >> 5), Team(from));
        }
        int first = c.GetProperty("first_pass").GetInt32(), place = actor.PoolRecord;
        battle.TakeClock(new WorldClock(0, 0, 0, (byte)(first - 1)));
        uint[] Losses() => [.. new[] { 0x19f5, 0x19f9 }.Select(at => BinaryPrimitives.ReadUInt32LittleEndian(battle.AiBlock(from)[at..]))];
        var lost = Losses(); var asked = new List<string>(); int pass = first - 1; uint px = (uint)actor.Position.X, py = (uint)actor.Position.Y;
        battle.Fx.Asked = (a, type, x, y) => { if (x == px && y == py) asked.Add($"{pass}:{a}:{type:X2}"); };
        var wrong = new List<string>(); int row = 0; byte[]? old = null;
        if (!own) { battle.HandOver(actor, to); old = battle.OldRecords.GetValueOrDefault(place)?.Record; Compare(); }
        for (; row < rows.Length;)
        {
            pass++; battle.Advance(1 / 18.2); old ??= battle.OldRecords.GetValueOrDefault(place)?.Record;
            if (old == null) { wrong.Add($"no old record at the pass {pass}"); break; }
            Compare();
        }
        // The oracle has no tree of the laboratory (CCCB picks an empty line) and its own random byte +2E of the worker made anew by A9B; its army of the crew (+32) is 0, here 2.
        bool Own(int at) => name.StartsWith("given house") && at is >= 0x24 and <= 0x28 || name.StartsWith("given worker") && at == 0x2e || kind == "crew" && at == 0x32;
        void Compare()
        {
            var want = Convert.FromHexString(rows[row].GetProperty("old").GetString()!); bool there = rows[row].GetProperty("in_chain").GetBoolean(); var stats = rows[row].GetProperty("stats").EnumerateArray().Select(v => v.GetUInt32()).ToArray();
            for (int k = 1; k < want.Length; k++) if (!Masked(k) && !Own(k) && old![k] != want[k] && !(template == 20 && k == 0x0f && (old[k] ^ want[k]) == 0x10))   /* 89F1, as in FirstTurnCase */ wrong.Add($"{pass}: +{k:X2} {old[k]:X2} for {want[k]:X2}");
            if (battle.OldRecords.ContainsKey(place) != there || battle.ObjectPool.Chain(from).Contains(place) != there) wrong.Add($"{pass}: in the chain {battle.OldRecords.ContainsKey(place)}/{battle.ObjectPool.Chain(from).Contains(place)} for {there}");
            if (!name.StartsWith("given mine visited")) { var now = Losses(); for (int k = 0; k < 2; k++) if (now[k] - lost[k] != stats[k]) wrong.Add($"{pass}: losses {k} {now[k] - lost[k]} for {stats[k]}"); }
            row++;
        }
        int oldPlace = c.GetProperty("old_place").GetInt32();
        var expected = c.GetProperty("effects").EnumerateArray().Where(e => e[5].GetInt32() == oldPlace).Select(e => $"{e[0].GetInt32()}:{(army == 0 ? 0 : e[1].GetInt32() == 1 ? 1 : 2)}:{e[2].GetInt32() & 0xff:X2}").ToArray();
        var made = asked.Where(a => expected.Any(e => e[(e.LastIndexOf(':') + 1)..] == a[(a.LastIndexOf(':') + 1)..])).ToArray(); int copies = c.GetProperty("effects").EnumerateArray().Count(e => e[5].GetInt32() != oldPlace);
        if (copies == 0 && (made.Length != expected.Length || made.Zip(expected).Any(p => p.First.Split(':')[0] != p.Second.Split(':')[0] || p.First.Split(':')[2] != p.Second.Split(':')[2]))) wrong.Add($"effects {string.Join(' ', asked)} for {string.Join(' ', expected)}");
        Check(wrong.Count == 0 && actor.Record[3] == to && actor.Team == Team(to) && actor.PoolRecord != place && (actor.Alive || name.Contains("demolished")), $"{name}: the old record {rows.Length} updates as the original; {string.Join("; ", wrong.Take(12))} (owner {actor.Record[3]}, alive {actor.Alive})");
    }
    /// <summary>The stores of the player stay his when an enemy takes his sawmill (until 25.12 they became those of the enemy).</summary>
    private void CapturedStoresCheck()
    {
        using var battle = CreateFundedSkirmish(); battle.AiEnabled = false; byte foeSlot = (byte)battle.Rules.EnemySlot;
        var mill = battle.SpawnForTest(4, battle.PlayerCastle.Cell + new Vector2I(9, 9), 0); var man = battle.SpawnForTest(1, battle.PlayerCastle.Cell + new Vector2I(3, 9), 1);
        man.Record[0x17] |= 0x80; battle.Occupancy.ClearReference(man.Id); BinaryPrimitives.WriteUInt32LittleEndian(mill.Record.AsSpan(0x1c), man.Id); mill.Record[0x22] = 0x31; mill.Record[0x14] = 0;
        battle.SetAiResources(foeSlot, new ResourceQuad(7777, 8888, 9999, 55)); var was = battle.Resources; battle.Advance(1 / 18.2);
        Check(mill.Record[3] == foeSlot && battle.Resources == was && battle.AiResources(foeSlot).First == 7777, $"An enemy takes the sawmill: the stores of the player {was} -> {battle.Resources}, owner {mill.Record[3]}");
    }
    /// <summary>[1969] keeps the old record: a selected object that changes hands leaves the selection.</summary>
    private void MovedSelectionCheck()
    {
        using var battle = CreateFundedSkirmish(); battle.AiEnabled = false;
        var man = battle.SpawnForTest(1, battle.PlayerCastle.Cell + new Vector2I(9, 9), 0); var other = battle.SpawnForTest(1, battle.PlayerCastle.Cell + new Vector2I(11, 9), 0);
        HashSet<uint> one = [man.Id], group = [man.Id, other.Id]; Dictionary<uint, int> a = [], b = []; SkirmishMain.DropMoved(one, a, battle); SkirmishMain.DropMoved(group, b, battle); bool kept = one.Count == 1 && group.Count == 2;
        battle.HandOver(man, (byte)battle.Rules.EnemySlot); SkirmishMain.DropMoved(one, a, battle); SkirmishMain.DropMoved(group, b, battle);
        Check(kept && one.Count == 0 && group.SetEquals([other.Id]), $"An object that changes hands leaves the selection ({kept}, {one.Count}, {group.Count})");
        battle.Advance(1 / 18.2); string way = battle.OldRecords.Count == 1 ? ImageTwin(battle, 20) : "no old record"; Check(way == "" && battle.OldRecords.Count == 0, $"The image of a world with an old record on its way out ({way}, {battle.OldRecords.Count} left)");
    }
}
