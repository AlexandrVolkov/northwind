using System;
using System.Collections.Generic;
using System.Linq;
using Godot;
using Northwind;

public partial class TestRunner
{
    /// <summary>«Вырыть яму» (docs/worker-orders.md): the worker walks there, turns, pays, digs until the pit is full; the pit hides, a hostile unit that comes near opens it and falls in, then it decays and is gone.</summary>
    private void WorkerPitChecks()
    {
        using var battle = CreateFundedSkirmish(); battle.AiEnabled = false; battle.ImprovedAi = false;
        const double step = 1 / 18.2; int player = battle.Rules.PlayerSlot;
        var near = battle.PlayerCastle.Cell;
        var ground = Enumerable.Range(0, battle.Map.Width * battle.Map.Height).Select(k => new Vector2I(k % battle.Map.Width, k / battle.Map.Width)).OrderBy(c => (c - near).LengthSquared())
            .Where(c => c.X > 9 && c.Y > 9 && c.X < battle.Map.Width - 9 && c.Y < battle.Map.Height - 9 && Enumerable.Range(0, 121).All(k => Free(battle, c + new Vector2I(k % 11 - 5, k / 11 - 5))));
        SkirmishActor? worker = null; Vector2I site = default;
        foreach (var c in ground)
        {
            worker = battle.SpawnForTest(10, c + new Vector2I(4, 0), 0); battle.Advance(step);   // the worker sees the place (AFA6)
            if (battle.ProbePlaceable(worker, c).Status == ConstructionPlacementStatus.Clear) { site = c; break; }
            worker.Record[0x19] = 0; worker = null;
        }
        Check(worker != null, "A free flat place for the pit"); if (worker == null) return;
        var before = battle.Resources; Check(battle.OrderDig(worker, site) && worker.Record[0x14] == 0x68, "520B takes the order");
        SkirmishActor? pit = null; int made = -1, full = -1; var phases = new List<string>();
        for (int t = 0; t < 4000 && full < 0; t++)
        {
            battle.Advance(step); string phase = $"{worker.Record[0x14]:X}/{worker.Record[0x15]:X}"; if (phases.LastOrDefault() != phase) phases.Add(phase);
            pit ??= battle.Actors.FirstOrDefault(Skirmish.IsWorkerPit); if (pit != null && made < 0) made = t;
            if (pit?.Record[0x15] == 1) full = t;
        }
        Check(pit != null && full > 0, $"The pit is dug: made at {made}, full at {full}"); if (pit == null) return;
        Check(string.Join(" ", phases) == "5/0 5/1 5/2 5/3 0/0", $"877F → C0F6: walk, arrival, turn and payment, digging, then nothing to do ({string.Join(" ", phases)})");
        var cost = _pitCost(battle); Check(battle.Resources == before with { First = before.First - cost.First, Second = before.Second - cost.Second, Third = before.Third - cost.Third, Fourth = before.Fourth - cost.Fourth } && cost != default, $"The pit costs DAT[7C..88] = {cost}: {before} → {battle.Resources}");
        Check(pit.Record[0x20] == 1 << player && pit.Record[0x19] == pit.Parameters[0x45] && BitConverter.ToUInt16(pit.Record, 1) is 0x879 or 0x889 or 0x899, $"The pit that is ready is seen by its owner only (+20 {pit.Record[0x20]:X}, health {pit.Record[0x19]}, frame {BitConverter.ToUInt16(pit.Record, 1):X})");
        SkirmishActor Put(int template, Vector2I at, int team) => battle.SpawnForTest(template, at, team);
        void Away(SkirmishActor unit) { battle.Occupancy.ClearReference(unit.Id); unit.Record[0x19] = 0; }
        var states = new List<string>(); int time = 0;
        void Run(int updates, Func<bool>? until = null)
        {
            for (int t = 0; t < updates && until?.Invoke() != true; t++)
            {
                battle.Advance(step); time++; string s = $"{pit.Record[0x15]:X}/{pit.Record[0x20]:X}/{(sbyte)pit.Record[0x19]}/{BitConverter.ToUInt16(pit.Record, 1):X}";
                if (states.LastOrDefault()?.Split(' ')[1] != s) states.Add($"{time}: {s}");
            }
        }
        var own = Put(18, site + new Vector2I(4, 0), 0); Check(battle.Move([own.Id], site - new Vector2I(4, 0)) == 1, "Own knight goes over the pit"); int over = 0;
        for (int t = 0; t < 300; t++) { Run(1); if (Math.Abs(own.Position.X - pit.Position.X) < 20 && Math.Abs(own.Position.Y - pit.Position.Y) < 20) over++; }
        Check(over > 0 && pit.Record[0x15] == 1, "The pit does not open under its owner");
        int enemy = battle.Rules.EnemySlot;
        battle.Diplomacy.Hostile[player] |= 1u << enemy; battle.Diplomacy.Hostile[enemy] |= 1u << player; Away(own); Run(5);
        var light = Put(0, site, 1); Run(40); Check(pit.Record[0x15] == 1, "One light soldier (DAT[3F] = 9) does not open it (12)"); Away(light); Run(5);
        var heavy = Put(18, site, 1); Run(200, () => (sbyte)heavy.Record[0x19] <= 0); Check((sbyte)heavy.Record[0x19] <= 0 && pit.Record[0x20] == 0xff, "A knight falls into it, and all see the pit");
        Run(4000, () => !battle.Actors.Contains(pit));
        Check(!battle.Actors.Contains(pit) && !battle.Occupancy.Cells.Contains(pit.Id), $"The pit is gone at the end of its decay ({string.Join("; ", states)})");
        Check(time > 1500 && battle.Occupancy.Cells.Contains(pit.Id) == false && Free(battle, site), "Its place is free again");
        WorkerPitOrderChecks(battle, site, ground);
    }
    private static ResourceQuad _pitCost(Skirmish battle) { var t = battle.ArmyTemplate(2, Skirmish.PitTemplate); uint At(int o) => BitConverter.ToUInt32(t, o); return new ResourceQuad(At(0x7c), At(0x80), At(0x84), At(0x88)); }
    /// <summary>DE0C at the machine code (tools/verify_pit_place.py) against <see cref="Skirmish.PitGround"/>: near the bottom of the map its reads fall behind the third plane, into the fog.</summary>
    private void PitPlaceChecks()
    {
        using var battle = CreateFundedSkirmish(); battle.EnsureFog(); var properties = Convert.FromHexString(battle.Map.SegmentPropertiesHex); int tiles = properties.Length / 8;
        int Kind(int t) { byte a = properties[t * 8 + 2], b = properties[t * 8 + 3]; return a != b ? (byte)(a << 4 | a >> 4) == b ? 2 : 3 : (byte)(a << 4 | a >> 4) == b ? 0 : 1; }
        var tile = Enumerable.Range(0, 3).Select(k => (uint)Enumerable.Range(0, tiles).First(t => Kind(t) == k)).ToArray(); int wrong = 0, all = 0;
        using var file = System.Text.Json.JsonDocument.Parse(Godot.FileAccess.GetFileAsString("res://tests/fixtures/pit-place.json"));
        foreach (var c in file.RootElement.GetProperty("cases").EnumerateArray())
        {
            int I(string name) => c.GetProperty(name).GetInt32(); IEnumerable<int> List(string name) => c.GetProperty(name).EnumerateArray().Select(v => v.GetInt32());
            if (I("width") != battle.Map.Width || I("height") != battle.Map.Height) { wrong++; continue; }
            Array.Fill(battle.Map.Cells, tile[0]); foreach (int cell in List("rough")) battle.Map.Cells[cell] = tile[I("tile")];
            battle.Occupancy.LoadCells(new uint[battle.Occupancy.Cells.Length]); foreach (int cell in List("objects")) battle.Occupancy.SetCell(cell, 0x900);
            Array.Fill(battle.FogMap, (byte)I("fog")); foreach (int cell in List("fog_cells")) battle.FogMap[cell] ^= 0xff;
            all++; if (battle.PitGround((uint)(I("x") * 32 + I("px")), (uint)(I("y") * 32 + I("py"))) != c.GetProperty("free").GetBoolean()) wrong++;
        }
        Check(all == 600 && wrong == 0, $"DE0C over the planes and the fog behind them: {wrong} of {all} places differ from the original");
    }
    /// <summary>The orders that do not end with a pit: no stores, a place taken on the way, another order in the middle.</summary>
    private void WorkerPitOrderChecks(Skirmish battle, Vector2I site, IEnumerable<Vector2I> ground)
    {
        const double step = 1 / 18.2; var rich = battle.Resources; SkirmishActor[] Pits() => [.. battle.Actors.Where(Skirmish.IsWorkerPit)];
        void Run(int updates, Func<bool>? until = null) { for (int t = 0; t < updates && until?.Invoke() != true; t++) battle.Advance(step); }
        void Away(SkirmishActor unit) { battle.Occupancy.ClearReference(unit.Id); unit.Record[0x19] = 0; Run(5); }
        SkirmishActor Digger() { var unit = battle.SpawnForTest(10, site + new Vector2I(4, 0), 0); Run(1); return unit; }
        bool Idle(SkirmishActor unit) => (unit.Record[0x14] & 0x47) == 0;

        var poor = Digger(); battle.SetWallet(0, rich with { Second = _pitCost(battle).Second - 1 }); var few = battle.Resources;
        Check(battle.ProbePlaceable(poor, site).Status == ConstructionPlacementStatus.Clear && battle.OrderDig(poor, site), "AF07 and 520B do not look at the stores"); Run(200, () => Idle(poor) && poor.Record[0x15] == 0);
        Check(Idle(poor) && Pits().Length == 0 && battle.Resources == few && poor.Cell == site, $"Without the stores C0F6 ends at the place (C2FC): no pit, nothing paid ({poor.Cell}, {battle.Resources})");
        battle.SetWallet(0, rich); Away(poor);

        var late = Digger(); battle.OrderDig(late, site); Check(!Idle(late), "The worker with the order is not idle"); Run(1); var block = battle.SpawnForTest(1, site + new Vector2I(0, -2), 0); Run(1200, () => Idle(late));
        Check(Idle(late) && Pits().Length == 0 && battle.Resources == rich, $"A soldier in the first row of the 4 × 4 cells of DE0C: no pit ({late.Record[0x14]:X}/{late.Record[0x15]:X})"); Away(block);
        block = battle.SpawnForTest(1, site + new Vector2I(1, 1), 0); Check(battle.PitGround((uint)site.X << 5, (uint)site.Y << 5), "A mistake of the original kept as it is: DEBB (lea esi, [esi + ebp*2]) steps two rows of the planes at once, a soldier in the last row does not hinder"); Away(block); Away(late);

        var called = Digger(); battle.OrderDig(called, site); Run(400, () => Pits().Length > 0 && (sbyte)Pits()[0].Record[0x19] > 5); var half = Pits().Single();
        Check(battle.OrderDig(called, new Vector2I(-1, -1)) == false && called.Record[0x15] == 3, "A click outside the map changes nothing"); battle.Move([called.Id], site + new Vector2I(4, 0)); Run(60);
        Check(called.Cell == site + new Vector2I(4, 0) && half.Record[0x15] == 0 && (sbyte)half.Record[0x19] < half.Parameters[0x45], $"The worker is called away: the pit is left half dug ({half.Record[0x15]}, health {half.Record[0x19]})");
        Run(6000, () => Pits().Length == 0); Check(Pits().Length == 0 && Free(battle, site), "The pit nobody digs falls in and is gone"); Away(called);

        // The help of docs/flow.md: a worker who has stopped goes back to his last tree, but not after the order of a pit.
        var feller = Digger(); feller.LastJob = new WorkerJob(WorkerJobKind.Timber, Enumerable.Range(0, battle.Map.Width * battle.Map.Height).Select(k => new Vector2I(k % battle.Map.Width, k / battle.Map.Width)).Where(battle.Harvestable).OrderBy(c => (c - site).LengthSquared()).First(), 0);
        battle.OrderDig(feller, site); Run(800, () => Pits().Length > 0 && Idle(feller)); Run(400); Check(Idle(feller) && feller.Cell == site && feller.LastJob == null, $"After the pit the worker waits there ({feller.Cell}, {feller.Record[0x14]:X})");
        // The order in the middle of a swing: 9488 takes the layer of the blow from +27, the counter of C0F6 (docs/worker-orders.md); every value of the counter must pass.
        int swings = 0;
        for (int count = 1; count <= 50; count++)
        {
            Away(feller); feller = Digger(); battle.OrderDig(feller, site + new Vector2I(-1, 0)); feller.Record[0x2d] = 3; feller.Record[0x24] = (byte)(feller.Parameters[0x4e] - 1); feller.Record[0x26] = 1; feller.Record[0x27] = (byte)count;
            long before = battle.SwingSteps; Run(1); if (feller.Record[0x24] == feller.Parameters[0x4e] && battle.SwingSteps > before) swings++;
        }
        Check(swings == 50, $"A blow of the axe with any counter in +27 ({swings} of 50)");
        Check(battle.PlaceableOf(battle.SpawnForTest(1, site + new Vector2I(6, 3), 0)) == null && battle.PlaceableOf(feller) is { } button && button.RawRecordHex == battle.TemplateOf(Skirmish.PitTemplate).RawRecordHex, "Only the empty worker has the button");
    }
}
