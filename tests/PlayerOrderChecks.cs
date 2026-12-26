using Godot;
using Northwind;

public partial class TestRunner
{
    /// <summary>The orders of the buttons (4749..4759, 485D..4864, 6243..624C) reach a man who is on his way to a far enemy: «Стоять» stops him, «Идти» sends him elsewhere, a new attack is taken from any state.</summary>
    private void PlayerOrderChecks()
    {
        PlayerOrderOracleChecks(); AiOrderKeepsRouteChecks(); MoveCellChecks(); WorkerOrderChecks(); WorkerRecordOrderChecks(); WorkerAttackChecks();
        using var battle = DeathBattle(1); var hero = battle.Hero; var mage = battle.SceneryObjects.First(Skirmish.IsMage);
        battle.Attack([hero.Id], mage.Id); battle.Attack([hero.Id], mage.Id); Pass(battle, 100);
        Check(hero.Stepping && hero.Target == mage.Id, "The hero goes to the far enemy he was sent against");
        battle.Stop([hero.Id]); Pass(battle, 30); var stood = hero.Cell; Pass(battle, 60);
        Check(hero.Cell == stood && !hero.Stepping && hero.Goal == null && (hero.Record[0x14] & 7) == 0, $"«Стоять» stops him on the way ({stood} -> {hero.Cell})");
        // 8CBB asks for the walk only when the cell of the target differs from +22/+23, which still hold it after «Стоять»: the same standing target is not walked to again until another point was ordered (as in the original).
        battle.Attack([hero.Id], mage.Id); Pass(battle, 60);
        Check(hero.Cell == stood && (hero.Record[0x14] & 7) == 0, "The same standing target right after «Стоять» is not taken (8CBB)");
        var to = Enumerable.Range(2, 6).SelectMany(d => new[] { new Vector2I(d, 0), new Vector2I(-d, 0), new Vector2I(0, -d) }).Select(d => hero.Cell + d).First(c => Free(battle, c));
        battle.Move([hero.Id], to); Pass(battle, 20); battle.Attack([hero.Id], mage.Id); Pass(battle, 40);
        Check(hero.Stepping && (hero.Record[0x14] & 7) == 2 && hero.Record[0x22] == mage.Cell.X, $"The attack ordered on the way of a move turns him to the enemy ({hero.Cell})");
        to = Enumerable.Range(2, 6).SelectMany(d => new[] { new Vector2I(d, 0), new Vector2I(-d, 0), new Vector2I(0, -d) }).Select(d => hero.Cell + d).First(c => Free(battle, c));
        Check(battle.Move([hero.Id], to) == 1, "The move is accepted while he steps"); Pass(battle, 160);
        Check(hero.Cell == to && !hero.Stepping && (hero.Record[0x14] & 7) == 0, $"«Идти» takes him off the attack to the place ({to}, he is at {hero.Cell})");
        var next = to + new Vector2I(0, -3); battle.Move([hero.Id], next); Pass(battle, 12); battle.Move([hero.Id], to); Pass(battle, 80);
        Check(hero.Cell == to, $"A second move replaces the first one ({hero.Cell})");
    }

    /// <summary>4DC8..4DD8: one unit is sent to the very cell of the click, taken or closed, and ends beside it; a journal older than the version 25 and several units get free cells (docs/move-order.md).</summary>
    private void MoveCellChecks()
    {
        foreach (bool old in new[] { false, true })
        {
            using var battle = CreateFundedSkirmish(); battle.AiEnabled = false; battle.FlowAdapters = false; battle.Rules.OldMoveCell = old;
            var hero = battle.Hero; var worker = Recruit(battle, true)!; Pass(battle, 60);
            var taken = worker.Cell; bool accepted = battle.Move([hero.Id], taken) == 1; var written = new Vector2I(hero.Record[0x22], hero.Record[0x23]);
            Check(accepted && (written == taken) == !old && (hero.Record[0x14] & 0x78) == 0x48, $"A move to a taken cell keeps the cell of the click, old {old}: {taken}, written {written}");
            Pass(battle, 600); int away = Math.Max(Math.Abs(hero.Cell.X - taken.X), Math.Abs(hero.Cell.Y - taken.Y));
            Check(!hero.Stepping && (hero.Record[0x14] & 7) == 0 && worker.Cell == taken && away is 1 or 2, $"He ends beside it, old {old}: {hero.Cell}, {taken}");
            if (old) continue;
            var castle = battle.Actors.First(a => a.Structure && a.Team == 0);
            Check(battle.Move([hero.Id], castle.Cell) == 1 && (hero.Record[0x22], hero.Record[0x23]) == (castle.Cell.X, castle.Cell.Y), "A closed cell is accepted too"); Pass(battle, 600);
            Check(!hero.Stepping && (hero.Record[0x14] & 7) == 0, $"He comes to rest by the building: {hero.Cell}, {castle.Cell}");
            Check(battle.Move([hero.Id, worker.Id], castle.Cell + new Vector2I(6, 0)) == 2 && (hero.Record[0x22], hero.Record[0x23]) != (worker.Record[0x22], worker.Record[0x23]), "Two units get two cells");
        }
    }

    /// <summary>A worker of the player: sent elsewhere in the middle of a step he goes there, «Стоять» stops him.</summary>
    private void WorkerOrderChecks()
    {
        using var battle = CreateFundedSkirmish(); battle.AiEnabled = false;
        var worker = Recruit(battle, true)!; Pass(battle, 60);
        var from = worker.Cell; var ways = Enumerable.Range(0, 289).Select(k => from + new Vector2I(k % 17 - 8, k / 17 - 8)).Where(c => Math.Max(Math.Abs(c.X - from.X), Math.Abs(c.Y - from.Y)) is >= 5 and <= 8 && Free(battle, c)).ToArray();
        var far = ways.First(); var other = ways.OrderByDescending(c => (c - far).LengthSquared()).First();
        battle.Move([worker.Id], far); for (int t = 0; t < 200 && !(t > 20 && worker.Stepping); t++) battle.Advance(1 / 18.2);
        Check(worker.Stepping, "The worker walks"); battle.Move([worker.Id], other); Pass(battle, 500);
        Check((worker.Cell - other).LengthSquared() <= 2 && !worker.Stepping, $"The worker sent elsewhere in the middle of a step goes there ({other}, he is at {worker.Cell})");
        battle.Move([worker.Id], far); for (int t = 0; t < 200 && !(t > 20 && worker.Stepping); t++) battle.Advance(1 / 18.2);
        battle.Stop([worker.Id]); Pass(battle, 30); var stood = worker.Cell; Pass(battle, 80);
        Check(worker.Cell == stood && !worker.Stepping && (worker.Record[0x14] & 0x7f) == 0 && worker.Goal == null, $"«Стоять» stops the worker ({stood} -> {worker.Cell})");
        // the same from the felling (state 3 = 84AA) and from the way to a mine (state 4 = 86B6)
        var tree = Enumerable.Range(0, battle.Map.Width * battle.Map.Height).Select(k => new Vector2I(k % battle.Map.Width, k / battle.Map.Width)).Where(battle.Harvestable).OrderBy(c => (c - worker.Cell).LengthSquared()).First();
        // in the middle of a swing: an order that comes on the very update when the next swing begins loses its point, 8596..859C write the tree into +22/+23 (as in the original)
        foreach (bool chop in new[] { false, true })
        {
            battle.GatherTimber([worker.Id], tree); for (int t = 0; t < 900 && !(chop ? (worker.Record[0x34] & 31) > 2 && (worker.Record[0x2d] & 15) == 3 : t > 10 && worker.Stepping); t++) battle.Advance(1 / 18.2);
            Check((worker.Record[0x14] & 7) == 3, $"The worker fells or goes to the tree (chop {chop}, state {worker.Record[0x14]:X})");
            battle.Move([worker.Id], other); Pass(battle, 700);
            Check((worker.Cell - other).LengthSquared() <= 2 && !worker.Stepping, $"«Идти» takes the feller off his tree (chop {chop}; {other}, he is at {worker.Cell}, state {worker.Record[0x14]:X})");
            battle.GatherTimber([worker.Id], tree); for (int t = 0; t < 900 && !(chop ? (worker.Record[0x34] & 31) > 2 && (worker.Record[0x2d] & 15) == 3 : t > 10 && worker.Stepping); t++) battle.Advance(1 / 18.2);
            battle.Stop([worker.Id]); Pass(battle, 40); stood = worker.Cell; Pass(battle, 60);
            Check(worker.Cell == stood && !worker.Stepping && (worker.Record[0x14] & 0x7f) == 0, $"«Стоять» stops the feller (chop {chop}; {stood} -> {worker.Cell}, state {worker.Record[0x14]:X})");
        }
    }

    /// <summary>«Атаковать» is a button of the empty worker too (the slot 2, 839F), not of the carriers. The axe strikes what stands at its point, whatever +1C holds: a feller who has been to the sawmill still strikes his tree.</summary>
    private void WorkerAttackChecks()
    {
        using var battle = CreateFundedSkirmish(); battle.AiEnabled = false; battle.FlowAdapters = false; var worker = Recruit(battle, true)!; Pass(battle, 60);
        Vector2I Near(int far) => Enumerable.Range(0, 361).Select(k => worker.Cell + new Vector2I(k % 19 - 9, k / 19 - 9)).Where(c => Free(battle, c)).OrderBy(c => Math.Abs((c - worker.Cell).LengthSquared() - far * far)).First();
        var foe = battle.SpawnForTest(1, Near(4), 1); var load = battle.SpawnForTest(11, Near(7), 0); load.Record[0x31] = 3; foe.Record[0x19] = 100; byte whole = foe.Record[0x19];
        if (!battle.Attack([worker.Id, load.Id], foe.Id)) Check(battle.Attack([worker.Id, load.Id], foe.Id), "The repeated order declares the war");
        Check((worker.Record[0x14] & 0x78) == 0x50 && BitConverter.ToUInt32(worker.Record, 0x1c) == foe.Id && (load.Record[0x14] & 0x78) != 0x50, $"4E40: +1C and 50h for the empty worker, nothing for the carrier ({worker.Record[0x14]:X}, {load.Record[0x14]:X})");
        for (int t = 0; t < 1500 && foe.Alive && foe.Record[0x19] >= whole && worker.Alive; t++) battle.Advance(1 / 18.2);
        Check(foe.Record[0x19] < whole, $"The worker strikes the enemy ({whole} → {foe.Record[0x19]}, he is at {worker.Cell} with {worker.Record[0x14]:X}, the foe at {foe.Cell})");
        foreach (bool stale in new[] { false, true })
        {
            using var wood = CreateFundedSkirmish(); wood.AiEnabled = false; wood.FlowAdapters = false; var feller = Recruit(wood, true)!; Pass(wood, 60); wood.GatherTimber([feller.Id], EconomyTree(wood, feller));
            for (int t = 0; t < 3000 && (feller.Record[0x34] & 31) == 0; t++) wood.Advance(1 / 18.2);
            if (stale) System.Buffers.Binary.BinaryPrimitives.WriteUInt32LittleEndian(feller.Record.AsSpan(0x1c), wood.PlayerCastle.Id);
            int sparks = 0; byte castle = wood.PlayerCastle.Record[0x19]; for (int t = 0; t < 400 && feller.Record[0x31] == 0; t++) { int was = wood.Sparks.Count; wood.Advance(1 / 18.2); if (wood.Sparks.Count > was) sparks++; }
            Check(sparks > 0 && wood.PlayerCastle.Record[0x19] == castle, $"The axe strikes the tree (+1C holds a building: {stale}; sparks {sparks})");
        }
    }

    /// <summary>An order to one worker is what 4D50, 50F4, 53D3 and 61C7 write and nothing else: the same bytes put into the record by hand give the same battle, byte for byte. The records themselves are compared with NORWIND.EXE
    /// by SOAK_HIT=work of campaign-soak (tools/compare_soak_with_original.py). Without the flow adapters of the player (docs/flow.md), which give such orders again by themselves.</summary>
    private void WorkerRecordOrderChecks()
    {
        const int count = 5; var twins = new[] { CreateFundedSkirmish(), CreateFundedSkirmish() }; var teams = new SkirmishActor[2][]; var mines = new SkirmishActor[2]; Vector2I tree = default, place = default;
        try
        {
            for (int k = 0; k < 2; k++)
            {
                var b = twins[k]; b.AiEnabled = false; b.FlowAdapters = false; b.GrantPeople(20); for (int i = 0; i < count; i++) b.QueueWorker();
                for (int i = 0; i < 5000 && b.Actors.Count(a => a.Team == 0 && a.Worker) < count; i++) b.Advance(1 / 18.2);
                teams[k] = b.Actors.Where(a => a.Team == 0 && a.Worker && a.Alive).ToArray(); Check(teams[k].Length == count, $"Workers for the orders ({teams[k].Length})");
                tree = EconomyTree(b, teams[k][0]); b.BuildMill(EconomyMillCell(b, tree)); var home = b.PlayerCastle.Cell;
                var site = Enumerable.Range(0, 41 * 41).Select(n => home + new Vector2I(n % 41 - 20, n / 41 - 20)).Where(c => b.ProbeMine(c).Status == ConstructionPlacementStatus.Clear).OrderByDescending(c => b.MineDepositAt(c).Count).First();
                mines[k] = b.BuildMine(site)!; place = home + new Vector2I(0, 8); Pass(b, 900);
            }
            string Records(int k) => string.Join(' ', twins[k].Actors.Select(a => Convert.ToHexString(a.Record)));
            Check(Records(0) == Records(1), "Two battles alike before the orders");
            var bare = twins[0].PlayerCastle.Cell; Check(!twins[0].Harvestable(bare), "A cell without timber");
            void Give(int k)
            {
                var (b, w) = (twins[k], teams[k]);
                if (k == 0) { b.GatherTimber([w[0].Id], tree); b.GatherTimber([w[1].Id], bare); b.WorkMine([w[2].Id], mines[k].Id); b.Move([w[3].Id], place); b.CarryLoad(w.Select(a => a.Id)); return; }
                void Slot(SkirmishActor a, byte order) => a.Record[0x14] = (byte)(a.Record[0x14] & 7 | order);
                bool Empty(SkirmishActor a) => a.Source.TemplateIndex == 10;   // the carriers have only «Стоять», «Идти» and the slot 4
                foreach (var (a, cell) in new[] { (w[0], tree), (w[1], bare) }) if (Empty(a)) { (a.Record[0x32], a.Record[0x33]) = ((byte)cell.X, (byte)cell.Y); Slot(a, 0x58); }
                if (Empty(w[2])) { System.Buffers.Binary.BinaryPrimitives.WriteUInt32LittleEndian(w[2].Record.AsSpan(0x1c), mines[k].Id); Slot(w[2], 0x60); }
                var led = teams[0][3].Record; (w[3].Record[0x22], w[3].Record[0x23]) = (led[0x22], led[0x23]); Slot(w[3], 0x48);
                foreach (var a in w) if (!Empty(a)) Slot(a, 0x60);
            }
            bool felled = false, dug = false, brought = false; string parted = "";
            for (int i = 0; i < 4000 && parted == ""; i++)
            {
                if (i is 0 or 1500) { Give(0); Give(1); }   // the second time the workers stand in the middle of their work
                if (i == 2600) { twins[0].Stop(teams[0].Select(a => a.Id)); foreach (var a in teams[1]) a.Record[0x14] = (byte)(a.Record[0x14] & 7 | 0x40); }   // «Стоять», 61C7: the slot 0
                foreach (var b in twins) b.Advance(1 / 18.2);
                foreach (var a in teams[0]) { felled |= a.Record[0x31] == 3; dug |= a.Record[0x31] is 1 or 2; } brought |= twins[0].ProducedWood > 0;
                if (Records(0) != Records(1)) parted = $"update {i}: " + string.Join("; ", teams[0].Zip(teams[1]).Where(p => !p.First.Record.SequenceEqual(p.Second.Record)).Select(p => $"{p.First.Id:X} {Convert.ToHexString(p.First.Record)} / {Convert.ToHexString(p.Second.Record)}"));
            }
            Check(parted == "" && felled && dug && brought, $"The orders to one worker are the bytes of the original (timber {felled}, ore {dug}, brought {brought}; {parted})");
        }
        finally { foreach (var b in twins) b.Dispose(); }
    }

    /// <summary>An order of the original AI to a unit on its way (+14 = 49h, a new point in +22/+23): the turn after it still keeps the old route, 8CA1 gives it back (8120) in the next one. The state of the map 6 at 20000, unit 1000B5,
    /// is the same in NORWIND.EXE (tools/compare_soak_with_original.py).</summary>
    private void AiOrderKeepsRouteChecks()
    {
        using var battle = CreateSkirmish(); battle.AiEnabled = false; battle.ImprovedAi = false; battle.ProvisionalGuidance = false;
        var foe = battle.Actors.First(a => a.Team == 1 && !a.Structure && !a.Worker); Vector2I? free = null, goal = null, next = null;
        bool Clear(Vector2I c) { for (int y = -1; y <= 1; y++) for (int x = -1; x <= 9; x++) if (!battle.Inside(c + new Vector2I(x, y)) || !battle.CanStand(battle.Hero, c + new Vector2I(x, y))) return false; return true; }
        for (int y = 2; y < battle.Map.Height - 2 && free == null; y++) for (int x = 2; x < battle.Map.Width - 12 && free == null; x++) if (Clear(new Vector2I(x, y))) { free = new Vector2I(x, y); goal = free + new Vector2I(8, 0); next = free + new Vector2I(8, 1); }
        var man = battle.SpawnForTest(0, free!.Value, 1); man.Record[3] = foe.Record[3]; var r = man.Record;
        r[0x22] = (byte)goal!.Value.X; r[0x23] = (byte)goal.Value.Y; r[0x14] = 1; r[0x15] = 0; r[0x2d] = 0;
        uint Route() => BitConverter.ToUInt32(r, 0x28);
        int t = 0; for (; t < 60 && !(Route() != uint.MaxValue && r[0x2d] == 0x22 && man.Stepping); t++) battle.Advance(1 / 18.2);
        for (int i = 0; i < 4; i++) battle.Advance(1 / 18.2);
        Check(Route() != uint.MaxValue && (r[0x2d] & 15) == 2, $"The soldier of the AI walks along a route ({t}, {Convert.ToHexString(r)})");
        r[0x22] = (byte)next!.Value.X; r[0x23] = (byte)next.Value.Y; r[0x14] = 0x49;
        battle.Advance(1 / 18.2); Check(r[0x14] == 1 && r[0x15] == 0 && Route() != uint.MaxValue, $"The turn that takes the order keeps the old route ({Convert.ToHexString(r)})");
        battle.Advance(1 / 18.2); Check(r[0x14] == 1 && r[0x15] == 1 && Route() == uint.MaxValue, $"8CA1 gives the route back in the next one ({Convert.ToHexString(r)})");
    }

    /// <summary>tests/fixtures/player-orders.json (tools/make_player_order_oracle.py): the script of the leader in the machine code with the orders of the buttons in the middle of a walk, on open ground; the skirmish repeats
    /// each tick: the point, +14, +15, +2D, +22/+23, +1C and +25 (the random turns of the idle leader too).</summary>
    private void PlayerOrderOracleChecks()
    {
        using var reference = GameData.Read<System.Text.Json.JsonDocument>("res://tests/fixtures/player-orders.json");
        foreach (var c in reference.RootElement.GetProperty("cases").EnumerateArray())
        {
            using var battle = CreateSkirmish(); battle.AiEnabled = false; battle.ProvisionalGuidance = false; var hero = battle.Hero; string name = c.GetProperty("name").GetString()!;
            var foe = battle.Actors.First(a => a.Team == 1 && !a.Structure && !a.Worker);
            var properties = Convert.FromHexString(battle.Map.SegmentPropertiesHex);
            Array.Fill(battle.Map.Cells, (uint)Enumerable.Range(0, properties.Length / 8).First(i => properties[i * 8] == 0 && battle.Map.Terrain[i] == "ground"));
            battle.Occupancy.LoadCells(new uint[battle.Occupancy.Cells.Length]);
            foreach (var a in battle.Actors.Where(a => a != hero && a != foe)) { a.Health = 0; a.Removed = true; }   // off the field, as in the oracle: a death would draw from the random stream
            battle.Objective.Health = 100;
            void Place(SkirmishActor u, System.Text.Json.JsonElement cell)
            {
                BitConverter.TryWriteBytes(u.Record.AsSpan(4), (uint)(cell[0].GetInt32() * 32 + 16)); BitConverter.TryWriteBytes(u.Record.AsSpan(8), (uint)(cell[1].GetInt32() * 32 + 16));
                u.Record[0x25] = 2; u.Record[0x2d] = u.Record[0x14] = u.Record[0x15] = u.Record[0x2e] = u.Record[0x2f] = 0;   // +2E: the idle turns come at its multiples
                battle.Occupancy.WriteFootprint(u.Parameters[3], u.Parameters[4], u.Record[0x0d], BitConverter.ToUInt32(u.Record, 4), BitConverter.ToUInt32(u.Record, 8), u.Id);
            }
            Place(hero, c.GetProperty("start")); Place(foe, c.GetProperty("foe")); War(battle, hero.Record[3], foe.Record[3]);
            int tick = 0, first = -1; string detail = "";
            foreach (var t in c.GetProperty("ticks").EnumerateArray())
            {
                foreach (var o in c.GetProperty("orders").EnumerateArray().Where(o => o[0].GetInt32() == tick))
                    switch (o[1].GetInt32())
                    {
                        case 0x40: battle.Stop([hero.Id]); break;
                        case 0x48: battle.Move([hero.Id], new Vector2I(o[2].GetInt32(), o[3].GetInt32())); break;
                        case 0x50: battle.Attack([hero.Id], foe.Id); break;
                        case 0: foe.Record[0x19] = 0xff; break;
                    }
                battle.SeedForTest(t[9].GetByte(), t[10].GetByte());   // only the leader draws in the oracle; here the foe and the wind draw from the same streams
                battle.Advance(1 / 18.2);
                var r = hero.Record; string now = $"{BitConverter.ToUInt32(r, 4)},{BitConverter.ToUInt32(r, 8)} {r[0x14]:X2} {r[0x15]:X2} {r[0x2d]:X2} {r[0x22]},{r[0x23]} {BitConverter.ToUInt32(r, 0x1c) == foe.Id} {r[0x25]:X2}";
                string want = $"{t[0]},{t[1]} {t[2].GetInt32():X2} {t[3].GetInt32():X2} {t[4].GetInt32():X2} {t[5]},{t[6]} {t[7].GetBoolean()} {t[8].GetInt32():X2}";
                if (now != want && first < 0) { first = tick; detail = $"{now} vs {want}"; }
                tick++;
            }
            Check(first < 0, $"The orders of the buttons run as in the machine code, {name}: first difference at tick {first}: {detail}");
        }
    }
}
