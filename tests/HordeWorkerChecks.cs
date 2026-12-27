using System.Buffers.Binary;
using Godot;
using Northwind;

public partial class TestRunner
{
    /// <summary>G29 (docs/army01-worker-audit.md): the workers of the horde (ARMY__01 15 / 16 / 17, scripts A77 / B4F / C1C) on map 3 are led by their records: the felling 84AA, the load 123D3 → AH = 7 of A77
    /// (the carrier B4F, +0E = 10h), the state 4 = 8659 to the horde's lumbermill 896 (D182 AH = 5, kind 6), the state 0 = BD1 (only the hit test, no request 60h) and the return BE9 (+0E = 0Fh, effect 1Bh, +14 kept).</summary>
    private void HordeWorkerChecks()
    {
        (Skirmish Battle, List<SkirmishActor> Workers, SkirmishActor Mill, Vector2I Tree) Create(bool improved)
        {
            var rules = GameData.Read<SkirmishRules>("res://data/skirmish.json"); rules.Pits = true; rules.Fauna = true; rules.HordeSlot = 4;
            var scenario = GameData.Read<ScenarioData>(MapAssets.Dir(3) + "/scenario.json");
            rules.RivalSlot = Skirmish.ScenarioRivalSlot(scenario, rules.PlayerSlot, rules.EnemySlot, rules.HordeSlot);
            var battle = new Skirmish(GameData.Read<MapData>(MapAssets.Dir(3) + "/map.json"), scenario, GameData.Read<TemplatesData>("res://assets/imported/templates.json"), rules) { ImprovedAi = improved };
            var workers = battle.Actors.Where(a => a.Worker && a.Record[3] == 4).ToList();
            var mill = battle.Actors.Single(a => a.Source.TemplateFile == "ARMY__01.DAT" && a.Source.TemplateIndex == 13);
            Vector2I tree = default; bool found = false;
            for (int r = 1; r < 20 && !found; r++) for (int dy = -r; dy <= r && !found; dy++) for (int dx = -r; dx <= r && !found; dx++)
                if (battle.Harvestable(workers[0].Cell + new Vector2I(dx, dy))) { tree = workers[0].Cell + new Vector2I(dx, dy); found = true; }
            return (battle, workers, mill, tree);
        }
        void Order(SkirmishActor w, Vector2I tree) { w.Record[0x32] = (byte)tree.X; w.Record[0x33] = (byte)tree.Y; w.Record[0x14] = 0x58; }
        bool Run(Skirmish b, int ticks, Func<bool> until) { for (int t = 0; t < ticks; t++) { b.Advance(1 / 18.2); if (until()) return true; } return false; }

        // The original AI. The castle of the horde (ARMY__01.WRK 0FE, k 0) has no FS:19F (B319 is called by ARMY__02.WRK 16D only): its lumbermill stays its own. Taken away here, it leaves the carrier without a receiver.
        {
            var (battle, workers, mill, tree) = Create(false);
            using var _ = battle;
            Check(workers.Count == 5 && workers.All(w => w.Source.TemplateFile == "ARMY__01.DAT" && w.Source.TemplateIndex == 15), $"Map 3: five empty workers ARMY__01 15 of the horde ({workers.Count})");
            Check(mill.Record[3] == 4, $"The lumbermill of the horde, farther than 25 cells from its castle, stays with it (+3 = {mill.Record[3]})"); battle.HandOver(mill, 7);
            battle.Advance(1 / 18.2);
            Check(workers.All(w => battle.IsRecordLed(w)), "The horde's workers are led by their records (the table of A77)");
            var w = workers[0]; Order(w, tree);
            bool loaded = Run(battle, 1500, () => w.Record[0x31] == 3);
            Check(loaded && w.Source.TemplateIndex == 16 && w.Record[0x0e] == 0x10 && w.Record[0x0f] == 0x13 && (w.Record[0x14] & 7) == 4 && battle.IsBrainLed(w),
                $"The felling worker loads the timber: AH = 7 of A77 makes the carrier ARMY__01 16 (+0E = {w.Record[0x0e]:X}h, +0F = {w.Record[0x0f]:X}h, the state {w.Record[0x14] & 7})");
            bool requested = false;
            for (int t = 0; t < 300; t++)
            {
                foreach (var built in battle.Actors.Where(a => a.Alive && a.Record[3] == 4 && a.Record[0] == mill.Record[0] && a.Record[0x0e] == mill.Record[0x0e]).ToList()) battle.HandOver(built, 7);   // the horde lays another one meanwhile
                battle.Advance(1 / 18.2); if (t > 20 && (w.Record[0x14] & 7) != 0) requested = true;
            }
            Check(w.Record[0x31] == 3 && w.Source.TemplateIndex == 16 && (w.Record[0x14] & 7) == 0 && !requested,
                $"Without a receiver 8659 ends and the carrier stays loaded in the state 0: BD1 asks for no state 4 (+31 = {w.Record[0x31]}, the state {w.Record[0x14] & 7}, asked again {requested})");
            byte keep = w.Record[0x14]; battle.EffectRequests.Clear();
            w.Record[0x17] |= 1;
            battle.Advance(1 / 18.2);
            var dropped = battle.EffectRequests.ToList();
            Check(w.Source.TemplateIndex == 15 && w.Record[0x0e] == 0x0f && w.Record[0x0f] == 0x1f && w.Record[0x31] == 0 && (w.Record[0x14] & 7) == (keep & 7)
                && dropped.Any(e => e.Army == 1 && e.Type == 0x1b),
                $"A hit returns it to the worker by BE9: +0E = {w.Record[0x0e]:X}h, +0F = {w.Record[0x0f]:X}h, the cargo dropped with the effect 1Bh ({string.Join(",", dropped.Select(e => $"{e.Army}:{e.Type:X}"))}), +14 kept");
        }
        // The lumbermill of the horde: the carrier walks to it (8659), the lumbermill 896 takes it (D182 AH = 5) and credits the timber; the carrier without cargo returns to A77.
        {
            var (battle, workers, mill, tree) = Create(false);
            using var _ = battle;
            var w = workers[0]; Order(w, tree);
            Run(battle, 1500, () => w.Record[0x31] == 3);
            // the timber of participant 4 only grows by a delivery (the AI only spends it; the other workers of the horde stand)
            long credited = 0; bool delivered = false; uint last = battle.AiResources(4).Second;
            for (int t = 0; t < 2600; t++)
            {
                battle.Advance(1 / 18.2);
                uint now = battle.AiResources(4).Second; if (now > last) credited += now - last; last = now;
                if (!delivered && w.Record[0x31] == 0) { delivered = true; t = 2400; }   // the lumbermill saws a log for 64h updates (+23 of 896) before the timber is credited
            }
            Check(delivered && credited > 0 && w.Source.TemplateIndex == 15 && w.Record[0x0e] == 0x0f,
                $"The carrier delivers to the horde's lumbermill (+{credited} timber of participant 4) and is the worker ARMY__01 {w.Source.TemplateIndex} again");
            // BE9 keeps +14 = 4, +15 and +1C of 8659, and the table of B4F still serves this update: 8659 ends the delivery with the request 58h (86AC), as in the original (tools/compare_soak_with_original.py over a dump of
            // the map 3, 23.12). Before, the port cleared +1C, the worker backed off by 86B6 and stood until the AI gave it the next order.
            int again = 0; byte load = 0; string turn = "";
            for (int t = 0; t < 18 * 240 && again < 2; t++) { battle.Advance(1 / 18.2); if (w.Record[0x31] == 3 && load != 3) again++; if (load == 3 && w.Record[0x31] == 0) turn = $"{w.Record[0x14]:X2}, {(BinaryPrimitives.ReadUInt32LittleEndian(w.Record.AsSpan(0x1c)) == mill.Id ? "receiver kept" : "no receiver")}"; load = w.Record[0x31]; }
            Check(again == 2 && turn == "03, receiver kept" && battle.IsRecordLed(w), $"After the delivery the worker of the horde fells on by itself in the same update ({again} more loads; +14 = {turn})");
        }
        // The improved AI keeps the jobs of the port: the worker fells, delivers and fells again (the flow adapter of docs/flow.md «Рабочие орды»), never walking to the cell (0, 0).
        {
            var (battle, workers, mill, tree) = Create(true);
            using var _ = battle;
            battle.TreeKillPercent = 0;   // the port's own chance of 1 % that a felled tree strikes another worker has its check elsewhere
            var w = workers[0]; Order(w, tree);
            int loads = 0, deliveries = 0; bool zero = false; byte cargo = 0;
            for (int t = 0; t < 18 * 240; t++)
            {
                battle.Advance(1 / 18.2);
                if (w.Record[0x31] != cargo) { if (w.Record[0x31] == 3) loads++; else deliveries++; cargo = w.Record[0x31]; }
                zero |= w.Goal == new Vector2I(0, 0);
            }
            Check(loads >= 3 && deliveries >= 3 && !zero, $"Under the improved AI the horde's worker fells and delivers again and again ({loads} loads, {deliveries} deliveries, walked to (0, 0) {zero})");
        }
    }
}
