using Godot;
using Northwind;

public partial class TestRunner
{
    /// <summary>The orders of the buttons (4749..4759, 485D..4864, 6243..624C) reach a man who is on his way to a far enemy: «Стоять» stops him, «Идти» sends him elsewhere, a new attack is taken from any state.</summary>
    private void PlayerOrderChecks()
    {
        PlayerOrderOracleChecks(); WorkerOrderChecks();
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

    /// <summary>A worker of the player (its orders go through the adapter of Move): sent elsewhere in the middle of a step he goes there, «Стоять» stops him.</summary>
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
            Check(worker.Cell == stood && !worker.Stepping && (worker.Record[0x14] & 0x7f) == 0 && worker.GatherTree == null, $"«Стоять» stops the feller (chop {chop}; {stood} -> {worker.Cell}, state {worker.Record[0x14]:X})");
        }
    }

    /// <summary>tests/fixtures/player-orders.json (tools/make_player_order_oracle.py): the script of the leader in the machine code with the orders of the buttons in the middle of a walk, on open ground; the skirmish repeats
    /// each tick: the point, +14, +15, +2D, +22/+23 and +1C.</summary>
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
                u.Record[0x25] = 2; u.Record[0x2d] = u.Record[0x14] = u.Record[0x15] = 0;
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
                battle.Advance(1 / 18.2);
                var r = hero.Record; string now = $"{BitConverter.ToUInt32(r, 4)},{BitConverter.ToUInt32(r, 8)} {r[0x14]:X2} {r[0x15]:X2} {r[0x2d]:X2} {r[0x22]},{r[0x23]} {BitConverter.ToUInt32(r, 0x1c) == foe.Id}";
                string want = $"{t[0]},{t[1]} {t[2].GetInt32():X2} {t[3].GetInt32():X2} {t[4].GetInt32():X2} {t[5]},{t[6]} {t[7].GetBoolean()}";
                if (now != want && first < 0) { first = tick; detail = $"{now} vs {want}"; }
                tick++;
            }
            Check(first < 0, $"The orders of the buttons run as in the machine code, {name}: first difference at tick {first}: {detail}");
        }
    }
}
