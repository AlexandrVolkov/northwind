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
            Check(Skirmish.WaveSize(1) == Skirmish.WaveStart && Skirmish.WaveSize(2) > Skirmish.WaveSize(1) && Skirmish.WaveSize(5) > Skirmish.WaveSize(6) && Skirmish.WaveSize(100) == Skirmish.WaveMost,
                $"Every wave is larger, the fifth half again (1:{Skirmish.WaveSize(1)} 2:{Skirmish.WaveSize(2)} 5:{Skirmish.WaveSize(5)} 6:{Skirmish.WaveSize(6)} 100:{Skirmish.WaveSize(100)})");
            using (var p = StrongBattle(1, 0)) { Steps(p, 100); Check(!p.Survival && p.Wave == 0 && p.NextWaveIn == 0, "No waves without the order"); }
            using var b = StrongBattle(1, 1); b.Recording = true; b.TakeSurvival(); int slot = b.Rules.HordeSlot >= 0 ? b.Rules.HordeSlot : b.Rules.EnemySlot;
            Check(b.Survival && Math.Abs(b.NextWaveIn - Skirmish.SurvivalFirstWave) < 1, $"The first wave in {Skirmish.SurvivalFirstWave} s ({b.NextWaveIn:0})");
            int count = b.Actors.Count; b.CallWaveForTest(); Steps(b, 2);
            var raiders = b.Actors.Skip(count).Where(a => a.Alive && a.Record[3] == slot && a.Source.TemplateFile == Skirmish.HordeFile).ToList();
            Check(b.Wave == 1 && raiders.Count == Skirmish.WaveStart && b.RaidersAlive == Skirmish.WaveStart, $"The first wave: {raiders.Count} men of the horde (slot {slot}, alive {b.RaidersAlive})");
            Check(b.Diplomacy.AtWar(slot, b.Rules.PlayerSlot), "The horde is at war with the player");
            var castle = b.PlayerCastle; int far = Math.Min(b.Map.Width, b.Map.Height) / 3;
            Check(raiders.All(a => Math.Max(Math.Abs(a.Cell.X - castle.Cell.X), Math.Abs(a.Cell.Y - castle.Cell.Y)) >= far - 8), $"They come from afar ({string.Join(" ", raiders.Select(a => a.Cell))}, castle {castle.Cell})");
            Check(raiders.All(a => BitConverter.ToUInt32(a.Record, 0x1c) != 0), "and go for the castle");
            double near = raiders.Min(a => (a.Position - castle.Position).Length()); Steps(b, 600);
            double later = b.Actors.Where(a => raiders.Contains(a) && a.Alive).Select(a => (double)(a.Position - castle.Position).Length()).DefaultIfEmpty(0).Min();
            Check(later < near, $"They march on the castle ({near:0} -> {later:0})");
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
            using var d = StrongBattle(1, 1); d.Rules.TestMode = false; d.TakeSurvival();
            Check(d.Actors.Any(a => a.Team == 0 && a.Alive && a.Source.TemplateName == "Замок"), "The player has his castle on the first map");
            d.CallWaveForTest(); Steps(d, 4); Steps(d, 40); Check(d.Outcome == "", $"A wave alone is no defeat ({d.Outcome})");
            foreach (var a in d.Actors.Where(a => a.Team == 0 && a.Alive && a.Source.TemplateName == "Замок")) { a.Health = 0; a.Record[0x19] = 0; }
            Steps(d, 40); Check(d.Outcome.StartsWith("Поражение — замок пал"), $"The castle has fallen: the survival is over ({d.Outcome})");
        }
        finally { MapAssets.Current = before; }
    }
}
