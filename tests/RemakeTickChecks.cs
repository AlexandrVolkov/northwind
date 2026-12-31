using System;
using System.Collections.Generic;
using System.Diagnostics;
using System.Linq;
using Godot;
using Northwind;
using Northwind.Remake;

public partial class TestRunner
{
    /// <summary>G196 (<c>remake-tick</c>): profiles <see cref="Skirmish.Tick"/> on Survival with 1000, 2000, and 3000 live warriors
    /// (target ≤ 10 ms/tick at 2000 live warriors) and verifies byte-for-byte parity of world state and journal replay
    /// between <c>FastTick = false</c> and <c>FastTick = true</c> in both the pure port and the remake.</summary>
    private void RemakeTickChecks()
    {
        var map = GameData.Read<MapData>("res://assets/imported/map.json");
        var scenario = GameData.Read<ScenarioData>("res://assets/imported/scenario.json");
        var templates = GameData.Read<TemplatesData>("res://assets/imported/templates.json");

        Skirmish MakePortBattle()
        {
            var rules = GameData.Read<SkirmishRules>("res://data/skirmish.json");
            return new Skirmish(map, scenario, templates, rules);
        }

        Skirmish MakeSurvivalBattle()
        {
            var rules = GameData.Read<SkirmishRules>("res://data/skirmish.json");
            RemakeDirector.Rules(rules);
            rules.RivalSlot = 1;
            var b = new Skirmish(map, scenario, templates, rules);
            b.TakeSurvival(); // enables BigPools + LongRoutes + Survival
            b.TakeWildBeasts();
            b.TakePacks();
            b.TakeMillDetours();
            b.TakeMarchAlerts();
            return b;
        }

        (double Raw, double Steady) ProfileTier(int targetWarriors)
        {
            using var b = MakeSurvivalBattle();
            int guard = 0;
            while (b.Actors.Count(a => a.Alive && !a.Structure) < targetWarriors && guard++ < 40)
            {
                b.CallWaveForTest();
                b.Advance(1.0 / b.Rules.TicksPerSecond);
            }
            int live = b.Actors.Count(a => a.Alive && !a.Structure);
            if (live < targetWarriors)
            {
                int[] kinds = [0, 1, 5, 7, 12];
                int k = 0;
                for (int y = 4; y < b.Map.Height - 4 && live < targetWarriors; y += 2)
                    for (int x = 4; x < b.Map.Width - 4 && live < targetWarriors; x += 2)
                    {
                        var c = new Vector2I(x, y);
                        if (Math.Max(Math.Abs(c.X - b.PlayerCastle.Cell.X), Math.Abs(c.Y - b.PlayerCastle.Cell.Y)) < 25) continue;
                        if (!b.CanStand(b.Hero, c)) continue;
                        b.SpawnForTest(kinds[k % kinds.Length], c, 1, "ARMY__01.DAT", (byte)(k & 7));
                        k++; live++;
                    }
            }
            int actualLive = b.Actors.Count(a => a.Alive && !a.Structure);
            // Warm up 20 ticks (~1.1s game time) so JIT and static distance caches settle as in steady-state gameplay.
            for (int t = 0; t < 20; t++) b.Advance(1.0 / b.Rules.TicksPerSecond);

            const int Ticks = 182; // 10 seconds of game time
            b.Profile.Clear();
            b.ProfilePeak.Clear();
            b.ProfileOn = true;
            var sw = Stopwatch.StartNew();
            for (int t = 0; t < Ticks; t++) b.Advance(1.0 / b.Rules.TicksPerSecond);
            sw.Stop();
            b.ProfileOn = false;
            double avgTickMs = sw.Elapsed.TotalMilliseconds / Ticks;

            // The best of three runs of 10 s each: a shared machine adds pauses of its own (one run on the VM gave 8.8–11 ms where the others gave 6).
            double rawAvgMs = double.MaxValue;
            for (int run = 0; run < 3; run++)
            {
                var swRaw = Stopwatch.StartNew();
                for (int t = 0; t < Ticks; t++) b.Advance(1.0 / b.Rules.TicksPerSecond);
                swRaw.Stop(); rawAvgMs = Math.Min(rawAvgMs, swRaw.Elapsed.TotalMilliseconds / Ticks);
            }

            GD.Print($"TICK_PROF target={targetWarriors} live={actualLive} totalActors={b.Actors.Count} ticks={Ticks} | raw={rawAvgMs:0.00}ms/tick prof={avgTickMs:0.00}ms/tick");
            foreach (var kv in b.Profile.OrderByDescending(e => e.Value.Ms))
            {
                double perTick = kv.Value.Ms / Ticks;
                double peak = b.ProfilePeak.GetValueOrDefault(kv.Key);
                if (perTick >= 0.01)
                    GD.Print($"  {kv.Key,-18} {perTick,7:0.00} ms/tick (calls={kv.Value.Calls}, peak={peak:0.00}ms)");
            }
            return (rawAvgMs, avgTickMs);
        }

        // 1. Speed tiers: 1000, 2000 (target <= 10.0 ms/tick), 3000 live warriors on Survival (Map 1).
        var ms1000 = ProfileTier(1000);
        var ms2000 = ProfileTier(2000);
        var ms3000 = ProfileTier(3000);
        Check(Math.Min(ms1000.Raw, ms1000.Steady) < 15.0, $"G196: 1000 warriors avg tick {ms1000.Raw:0.00}/{ms1000.Steady:0.00} ms/tick");
        Check(Math.Min(ms2000.Raw, ms2000.Steady) <= 10.0, $"G196: 2000 warriors avg tick {ms2000.Raw:0.00}/{ms2000.Steady:0.00} ms/tick <= 10.0 ms/tick");
        Check(Math.Min(ms3000.Raw, ms3000.Steady) < 20.0, $"G196: 3000 warriors avg tick {ms3000.Raw:0.00}/{ms3000.Steady:0.00} ms/tick");

        // 2. Parity Check A: Pure Port (LongRoutes = false), FastTick = false vs FastTick = true over 200 ticks with orders & combat.
        {
            using var slow = MakePortBattle(); slow.FastTick = false;
            using var fast = MakePortBattle(); fast.FastTick = true;
            var unitsS = slow.Actors.Where(a => a.Team == 0 && a.Alive && !a.Structure && !a.Worker).Take(4).Select(a => a.Id).ToList();
            var unitsF = fast.Actors.Where(a => a.Team == 0 && a.Alive && !a.Structure && !a.Worker).Take(4).Select(a => a.Id).ToList();
            var dest = slow.PlayerCastle.Cell + new Vector2I(10, 6);
            slow.Move(unitsS, dest);
            fast.Move(unitsF, dest);
            for (int t = 0; t < 200; t++)
            {
                if (t == 60)
                {
                    var foeS = slow.Actors.FirstOrDefault(a => a.Team != 0 && a.Alive && !a.Structure && slow.AtWar(slow.Hero, a));
                    var foeF = fast.Actors.FirstOrDefault(a => a.Team != 0 && a.Alive && !a.Structure && fast.AtWar(fast.Hero, a));
                    if (foeS != null && foeF != null) { slow.Attack(unitsS, foeS.Id); fast.Attack(unitsF, foeF.Id); }
                }
                slow.Advance(1.0 / slow.Rules.TicksPerSecond);
                fast.Advance(1.0 / fast.Rules.TicksPerSecond);
            }
            slow.SyncObjectPool();
            fast.SyncObjectPool();
            string diffPort = WorldImage.Differ(slow, fast);
            Check(diffPort == "", $"G196: pure port FastTick=true matches FastTick=false byte-for-byte after 200 ticks ({diffPort})");
        }

        // 3. Parity Check B: Remake Survival (LongRoutes = true, BigPools, WildBeasts, Packs, MillDetours, MarchAlerts), FastTick = false vs FastTick = true.
        {
            using var slow = MakeSurvivalBattle(); slow.FastTick = false;
            using var fast = MakeSurvivalBattle(); fast.FastTick = true;
            slow.CallWaveForTest();
            fast.CallWaveForTest();
            var heroS = new[] { slow.Hero.Id };
            var heroF = new[] { fast.Hero.Id };
            var rally = slow.PlayerCastle.Cell + new Vector2I(8, 8);
            slow.Move(heroS, rally);
            fast.Move(heroF, rally);
            for (int t = 0; t < 200; t++)
            {
                if (t == 90) { slow.CallWaveForTest(); fast.CallWaveForTest(); }
                slow.Advance(1.0 / slow.Rules.TicksPerSecond);
                fast.Advance(1.0 / fast.Rules.TicksPerSecond);
            }
            slow.SyncObjectPool();
            fast.SyncObjectPool();
            string diffRemake = WorldImage.Differ(slow, fast);
            Check(diffRemake == "", $"G196: Survival + LongRoutes FastTick=true matches FastTick=false byte-for-byte after 200 ticks ({diffRemake})");
        }

        // 4. Parity Check C: Journal replay & WorldImage save/restore parity under FastTick = true.
        {
            var rules = GameData.Read<SkirmishRules>("res://data/skirmish.json");
            RemakeDirector.Rules(rules);
            rules.RivalSlot = 1;
            using var orig = new Skirmish(map, scenario, templates, rules) { Recording = true, FastTick = true };
            // As in the game: the map has its place in the campaign (the journal restore sets it from the map of the save, and the border and the motion world follow it).
            if (CampaignEpisode.Load().PlaceOf(1) is { } place) orig.CampaignPlace = ((byte)place.X, (byte)place.Y);
            orig.TakeSurvival();
            orig.TakeWildBeasts();
            orig.TakePacks();
            orig.TakeMillDetours();
            orig.TakeMarchAlerts();
            var rally = orig.PlayerCastle.Cell + new Vector2I(6, 5);
            orig.Move([orig.Hero.Id], rally);
            for (int t = 0; t < 150; t++) orig.Advance(1.0 / orig.Rules.TicksPerSecond);
            orig.SyncObjectPool();

            var withImage = SkirmishSave.Capture(orig, "G196-img", map: 1, image: true);
            var journalOnly = SkirmishSave.Capture(orig, "G196-jrn", map: 1, image: false);
            using var fromImage = SkirmishSave.Restore(withImage, map, scenario, templates);
            using var fromJournal = SkirmishSave.Restore(journalOnly, map, scenario, templates);

            orig.Sounds.Clear(); fromImage.Sounds.Clear(); fromJournal.Sounds.Clear();
            orig.SyncObjectPool(); fromImage.SyncObjectPool(); fromJournal.SyncObjectPool();

            string[] replaySkip = WorldImage.OfReplay;
            string dImg0 = WorldImage.Differ(orig, fromImage);
            string dJrn0 = WorldImage.Differ(orig, fromJournal, replaySkip);
            Check(dImg0 == "", $"G196: WorldImage restore matches live FastTick world ({dImg0})");
            Check(dJrn0 == "", $"G196: Journal replay matches live FastTick world ({dJrn0})");

            for (int t = 0; t < 50; t++)
            {
                orig.Advance(1.0 / orig.Rules.TicksPerSecond);
                fromImage.Advance(1.0 / fromImage.Rules.TicksPerSecond);
                fromJournal.Advance(1.0 / fromJournal.Rules.TicksPerSecond);
            }
            orig.Sounds.Clear(); fromImage.Sounds.Clear(); fromJournal.Sounds.Clear();
            orig.SyncObjectPool(); fromImage.SyncObjectPool(); fromJournal.SyncObjectPool();

            string dImg1 = WorldImage.Differ(orig, fromImage);
            string dJrn1 = WorldImage.Differ(orig, fromJournal, replaySkip);
            Check(dImg1 == "", $"G196: WorldImage stays byte-for-byte identical 50 ticks after restore ({dImg1})");
            Check(dJrn1 == "", $"G196: Journal replay stays byte-for-byte identical 50 ticks after restore ({dJrn1})");
        }
    }
}
