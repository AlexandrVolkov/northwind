using System;
using System.Linq;
using Godot;
using Northwind;

/// <summary>The survival of the remake (docs/remake.md, «Выживание волнами», asked for by the user, 30.12).</summary>
public partial class TestRunner
{
    private void RemakeSurvivalChecks()
    {
        int before = MapAssets.Current;
        try
        {
            Check(Skirmish.WaveSize(1) == 4 && Skirmish.WaveSize(2) == 6 && Skirmish.WaveSize(3) == 9 && Skirmish.WaveSize(4) == 14 && Skirmish.WaveSize(10) == 154 && Skirmish.WaveSize(11) == 200 && Skirmish.WaveSize(100) == 200 && Skirmish.WaveGap == 60,
                $"Every wave half again larger, at most 200, one a minute ({string.Join(" ", Enumerable.Range(1, 12).Select(Skirmish.WaveSize))})");
            using (var p = StrongBattle(1, 0)) { Steps(p, 100); Check(!p.Survival && p.Wave == 0 && p.NextWaveIn == 0, "No waves without the order"); }
            using var b = StrongBattle(1, 1); b.Recording = true; b.TakeSurvival(); int slot = b.Rules.HordeSlot >= 0 ? b.Rules.HordeSlot : b.Rules.EnemySlot;
            Check(b.Survival && Math.Abs(b.NextWaveIn - Skirmish.SurvivalFirstWave) < 1, $"The first wave in {Skirmish.SurvivalFirstWave} s ({b.NextWaveIn:0})");
            int count = b.Actors.Count; b.CallWaveForTest(); Steps(b, 2);
            var raiders = b.Actors.Skip(count).Where(a => a.Alive && a.Record[3] == slot && a.Source.TemplateFile == Skirmish.HordeFile).ToList();
            Check(b.Wave == 1 && raiders.Count == Skirmish.WaveStart && b.RaidersAlive == Skirmish.WaveStart, $"The first wave: {raiders.Count} men of the horde (slot {slot}, alive {b.RaidersAlive})");
            Check(b.Diplomacy.AtWar(slot, b.Rules.PlayerSlot), "The horde is at war with the player");
            var castle = b.PlayerCastle; int far = Math.Min(b.Map.Width, b.Map.Height) / 3;
            Check(raiders.All(a => Math.Max(Math.Abs(a.Cell.X - castle.Cell.X), Math.Abs(a.Cell.Y - castle.Cell.Y)) >= far - 8), $"They come from afar ({string.Join(" ", raiders.Select(a => a.Cell))}, castle {castle.Cell})");
            double near = raiders.Min(a => (a.Position - castle.Position).Length()); Steps(b, 600);
            double later = b.Actors.Where(a => raiders.Contains(a) && a.Alive).Select(a => (double)(a.Position - castle.Position).Length()).DefaultIfEmpty(0).Min();
            Check(later < near, $"They march on the castle ({near:0} -> {later:0})");
            Check(raiders.Where(a => a.Alive).All(a => Math.Max(Math.Abs(a.Record[0x22] - castle.Cell.X), Math.Abs(a.Record[0x23] - castle.Cell.Y)) <= 10), $"and are sent to the castle ({string.Join(" ", raiders.Select(a => $"{a.Record[0x22]},{a.Record[0x23]}"))})");
            Check(Math.Abs(b.NextWaveIn - (Skirmish.WaveGap - 600 / b.Rules.TicksPerSecond)) < 2, $"The next wave in {Skirmish.WaveGap} s ({b.NextWaveIn:0})");
            foreach (var a in b.Actors.Where(a => a.Alive && raiders.Contains(a)).ToList()) { a.Health = 0; a.Record[0x19] = 0; }
            Check(b.RaidersAlive == 0 && b.WavesHeld == 1, $"All slain: one wave held ({b.WavesHeld})");
            b.CallWaveForTest(); Steps(b, 2); Check(b.Wave == 2 && b.RaidersAlive == Skirmish.WaveSize(2) && b.WavesHeld == 1, $"The second wave: {b.RaidersAlive} men");
            var image = SkirmishMain.RestoreSkirmish(SkirmishSave.Capture(b, "survival", image: true));
            Check(image is { Survival: true } && image.Wave == 2 && Math.Abs(image.NextWaveIn - b.NextWaveIn) < 1, $"and its image ({image?.Wave}, {image?.NextWaveIn:0})");
            image?.Dispose();
            using var c = StrongBattle(1, 1); c.Recording = true; c.TakeSurvival(); Steps(c, 4000, () => c.Wave == 1); Steps(c, 40);
            var kept = SkirmishMain.RestoreSkirmish(SkirmishSave.Capture(c, "survival", image: false));
            Check(c.Wave == 1 && kept is { Survival: true } && kept.Wave == 1 && kept.RaidersAlive == c.RaidersAlive && kept.UpdatesRun == c.UpdatesRun && Math.Abs(c.Elapsed - Skirmish.SurvivalFirstWave) < 5,
                $"The first wave comes by itself at {Skirmish.SurvivalFirstWave} s, and the save keeps it (wave {kept?.Wave}, men {kept?.RaidersAlive}/{c.RaidersAlive}, at {c.Elapsed:0} s)");
            kept?.Dispose();
            using (var e = StrongBattle(1, 1))
            {
                e.TakeSurvival(); e.TakeHostile(); var others = Enumerable.Range(0, e.Diplomacy.Count).Where(s => s != e.Rules.PlayerSlot && s is not (6 or 7) && e.Actors.Any(a => a.Alive && a.Record[3] == s)).ToList();
                foreach (int s in others) e.AgePeaceForTest(s, 100000);
                var built = others.ToDictionary(s => s, s => e.Actors.Count(a => a.Record[3] == s && a.Structure)); Steps(e, 3000);
                Check(others.Count > 0 && others.All(s => !e.Diplomacy.AtWar(s, e.Rules.PlayerSlot) && e.Demand(s) == null), $"The neighbours are off: no war, no demand ({string.Join(" ", others.Select(s => $"{s}:{e.Diplomacy.Relations[s, e.Rules.PlayerSlot]}"))})");
                Check(others.All(s => e.Actors.Count(a => a.Record[3] == s && a.Structure) == built[s]), $"and they build nothing ({string.Join(" ", others.Select(s => $"{s}:{built[s]}->{e.Actors.Count(a => a.Record[3] == s && a.Structure)}"))})");
            }
            using (var e = StrongBattle(1, 1))
            {
                e.TakeHostile(); var others = Enumerable.Range(0, e.Diplomacy.Count).Where(s => s != e.Rules.PlayerSlot && s is not (6 or 7) && e.Actors.Any(a => a.Alive && a.Record[3] == s)).ToList();
                foreach (int s in others) e.AgePeaceForTest(s, 100000); var built = others.ToDictionary(s => s, s => e.Actors.Count(a => a.Record[3] == s && a.Structure)); Steps(e, 3000);
                Check(others.Any(s => e.Diplomacy.AtWar(s, e.Rules.PlayerSlot) || e.Actors.Count(a => a.Record[3] == s && a.Structure) != built[s]), "Without the survival the same neighbours build or make war");
            }
            using (var f = StrongBattle(1, 1))
            {
                foreach (var beast in f.Actors.Where(o => o.Alive && o.Record[3] == 7 && !o.Structure)) { beast.Health = 0; beast.Record[0x19] = 0; }   // the wolves at the edge would fight the wave
                f.TakeSurvival(); int had = f.Actors.Count; f.CallWaveForTest(); Steps(f, 2); var men = f.Actors.Skip(had).ToList(); var home = f.PlayerCastle; int nearest = int.MaxValue; bool struck = false;
                for (int k = 0; k < 60 && !struck; k++) { Steps(f, 100); foreach (var m in men.Where(m => m.Alive)) { nearest = Math.Min(nearest, Math.Max(Math.Abs(m.Cell.X - home.Cell.X), Math.Abs(m.Cell.Y - home.Cell.Y))); struck |= BitConverter.ToUInt32(m.Record, 0x1c) == home.Id && (m.Record[0x14] & 0xf8) == 0x50; } }
                Check(struck || nearest <= 8, $"The wave comes up to the castle (nearest {nearest} cells, alive {men.Count(m => m.Alive)}, castle {home.Health}/{home.MaxHealth})");
            }
            using (var g = StrongBattle(1, 1))
            {
                g.TakeSurvival(); int last = 0; for (int w = 1; w <= 11; w++) { int had = g.Actors.Count; g.CallWaveForTest(); Steps(g, 2); last = g.Actors.Count - had; }
                var clock = System.Diagnostics.Stopwatch.StartNew(); Steps(g, 182); double seconds = clock.Elapsed.TotalSeconds;
                Check(g.Wave == 11 && last == Skirmish.WaveMost, $"The eleventh wave has all its 200 men ({last}; {g.RaidersAlive} of the waves alive, 10 s of play in {seconds:0.0} s)");
                // G193: push past 2000 living raiders and confirm the next wave still spawns warriors (the old 64 KiB pool capped at ~1333).
                for (int w = 12; w <= 19; w++) { g.CallWaveForTest(); Steps(g, 20); }
                int beforeExtra = g.RaidersAlive; g.CallWaveForTest(); Steps(g, 2); int added = g.RaidersAlive - beforeExtra;
                Check(beforeExtra >= 2000 && added > 0, $"Past 2000 living enemies a new wave still adds warriors ({beforeExtra} -> {g.RaidersAlive}, +{added})");
            }
            Check(Skirmish.WaveKinds.All(k => k.Template is not (19 or 20)), "No bewitched or chained warrior in the waves: the first rises again forever without his item, the second is a captive");
            using (var q = StrongBattle(1, 1))
            {
                q.TakeSurvival(); var home = q.PlayerCastle;
                bool ground = true; for (int w = 1; w <= 9; w++) { int had = q.Actors.Count; q.CallWaveForTest(); Steps(q, 2); ground &= q.Actors.Skip(had).Where(a => a.Record[3] == 4).All(a => q.CanStand(a, a.Cell)); Steps(q, 298); }
                Check(ground, "Every man of a wave stands on his own ground (no horseman in a forest)");
                var men = q.Actors.Where(a => a.Alive && a.Source.TemplateFile == Skirmish.HordeFile && a.Record[3] == 4 && !a.Structure).ToList();
                var at = men.ToDictionary(m => m.Id, m => m.Cell); Steps(q, 1100);
                var still = men.Where(m => m.Alive && m.Cell == at[m.Id]).ToList();
                int alive = men.Count(m => m.Alive);
                Check(alive >= 100 && still.Count * 20 <= alive, $"Hundreds of men of the waves walk: {still.Count} of {alive} stand still for a minute ({string.Join(", ", still.GroupBy(m => m.Source.TemplateName).Select(g => $"{g.Key} {g.Count()}"))})");
            }
            using var d = StrongBattle(1, 1); d.Rules.TestMode = false; d.TakeSurvival();
            Check(d.Actors.Any(a => a.Team == 0 && a.Alive && a.Source.TemplateName == "Замок"), "The player has his castle on the first map");
            d.CallWaveForTest(); Steps(d, 4); Steps(d, 40); Check(d.Outcome == "", $"A wave alone is no defeat ({d.Outcome})");
            foreach (var a in d.Actors.Where(a => a.Team == 0 && a.Alive && a.Source.TemplateName == "Замок")) { a.Health = 0; a.Record[0x19] = 0; }
            Steps(d, 40); Check(d.Outcome.StartsWith("Поражение — замок пал"), $"The castle has fallen: the survival is over ({d.Outcome})");
        }
        finally { MapAssets.Current = before; }
    }
}
