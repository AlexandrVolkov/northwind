using Godot;
using Northwind;

public partial class TestRunner
{
    /// <summary>Observation: a second AI settlement (slot 1) in the east fights the red one; both run the original AI (the setting «ИИ: оригинальный»).</summary>
    private void SkirmishRivalChecks()
    {
        // Whether the red army marches on the rival or stays at home under its attacks is decided by the random stream (21.12: three streams of twelve keep it at home, with the same code), so up to three
        // streams are tried; a broken march fails in all of them.
        foreach (int skip in new[] { 0, 2, 3 }) if (SkirmishRivalBattle(skip, skip == 3)) return;
    }
    private bool SkirmishRivalBattle(int skip, bool last)
    {
        var rules = GameData.Read<SkirmishRules>("res://data/skirmish.json"); rules.RivalSlot = 1;
        using var battle = new Skirmish(GameData.Read<MapData>("res://assets/imported/map.json"), GameData.Read<ScenarioData>("res://assets/imported/scenario.json"),
            GameData.Read<TemplatesData>("res://assets/imported/templates.json"), rules);
        battle.ImprovedAi = false;   // this check is about the original's logic
        battle.SkipRandomForTest(skip);
        void Run(double seconds) { for (int t = 0; t < (int)(seconds * 18.2); t++) battle.Advance(1 / 18.2); }
        var rivalCastle = battle.Actors.FirstOrDefault(a => a.Team == 2 && a.Source.TemplateName == "Замок");
        Check(rivalCastle != null && rivalCastle.Cell.X > 95 && rivalCastle.Record[3] == 1, "The rival settlement stands in the east (slot 1)");
        Check(battle.Diplomacy.AtWar(3, 1) && !battle.Diplomacy.AtWar(0, 1), "The rival is at war with the red settlement only");
        bool marched = false, sent = false, reached = false, fought = false; var sentSquads = new HashSet<byte>(); int squadSounds = 0, armyMax = 0; double armyAt = -1;
        // The size and the timing of the army depend on the shared random streams (the economy of the AI), so the check waits for the event: the army reaches 12 soldiers (up to 60 min), then it has 40 min to march.
        for (int second = 0; second < 100 * 60; second += 10)
        {
            Run(10);
            squadSounds += battle.Sounds.Count(e => e.Bank == "WORK.FX"); battle.Sounds.Clear();   // A4C2: the squads' messages
            int soldiers = battle.Actors.Count(a => a.Team == 1 && a.Alive && !a.Structure && !a.Worker);
            armyMax = Math.Max(armyMax, soldiers);
            if (armyAt < 0 && soldiers >= 12) armyAt = second;
            if (armyAt < 0 && second >= 60 * 60) break;
            // The march is read by events of the ported squad states (allowed by the user 14.12): a squad of the red AI (slot 3) with at least 12 members is sent on the rival — the state
            // 2 or 3 (hold or attack an area, 1F078) with its area +13..+16 over the rival's land (x ≥ 85) —, and a member of such a squad walks onto the rival's land (x ≥ 80) and fights the rival. Counting soldiers east of x = 90 missed the army
            // that dies on the way (19.12: with D3E5 in every world step the red army of 18 fell between two samples).
            var ai = battle.AiBlock(3);
            for (int k = 0; k < ai[OriginalAiSquads.List]; k++)
            {
                var q = ai.Slice(OriginalAiSquads.Record(k), OriginalAiSquads.Size);
                if (q[2] is 2 or 3 && q[0x22] >= 12 && q[0x15] >= 85) { sent = true; sentSquads.Add(q[1]); }
            }
            var red = battle.Actors.Where(a => a.Team == 1 && a.Alive && !a.Structure && !a.Worker && a.Record.Length > 0x1b).ToList();
            reached |= red.Any(a => sentSquads.Contains(a.Record[0x1b]) && a.Cell.X >= 80);   // a member of a squad sent on the rival walks onto its land
            fought |= red.Any(a => sentSquads.Contains(a.Record[0x1b]) && a.Target != 0 && battle.Find(a.Target) is { Team: 2 });
            marched = sent && reached && fought;
            if (marched && battle.Corpses.Count(c => c[1] == 2 && System.Buffers.Binary.BinaryPrimitives.ReadUInt32LittleEndian(c.AsSpan(7)) > 85 * 32) >= 3) break;
            if (armyAt >= 0 && second - armyAt > 40 * 60) break;
        }
        Check(armyAt >= 0, $"The red AI raises an army of 12 soldiers (largest: {armyMax})");
        Check(battle.Actors.Any(a => a.Team == 2 && a.Source.TemplateName == "Казарма") && battle.Actors.Any(a => a.Team == 1 && a.Source.TemplateName == "Казарма"),
            "Both AI settlements build up (barracks)");
        if (!marched && !last) { GD.Print($"Rival: no march on the random stream +{skip} (red {battle.Actors.Count(a => a.Team == 1 && a.Alive)}, rival {battle.Actors.Count(a => a.Team == 2 && a.Alive)}), the next one"); return false; }
        Check(marched, $"The red AI sends a squad of 12 on the rival's land and fights it (sent {sent}, reached x ≥ 80 {reached}, fought {fought})");
        Check(squadSounds > 0, $"AI squads send their messages as WORK.FX sounds (A4C2: {squadSounds})");
        foreach (var a in battle.Actors.Where(a => a.Alive && !a.Structure && !a.Worker && a.Target != 0 && a.Team is 1 or 2).Take(8))
        {
            var t = battle.Find(a.Target); if (t == null) continue;
            GD.Print($"DIAG {a.Team}:{a.Source.TemplateName}@{a.Cell} -> {t.Team}:{t.Source.TemplateName}@{t.Cell} dist {Math.Max(Math.Abs(a.Cell.X - t.Cell.X), Math.Abs(a.Cell.Y - t.Cell.Y))} cmd {a.Record[0x14]:x} s2d {a.Record[0x2d]:x} tvis {t.Record[0x20]:x} forestT {battle.InForest(t)} forestA {battle.InForest(a)} atk {a.Record[0x2f]} stepping {a.Stepping} goal {a.Goal} route {a.Route.Count} hp {t.Health}");
        }
        // Units among trees are hidden from afar (forest visibility), so the fight may only just have begun: corpses, or soldiers locked on targets.
        Check(battle.Corpses.Count(c => c[1] == 2 && System.Buffers.Binary.BinaryPrimitives.ReadUInt32LittleEndian(c.AsSpan(7)) > 85 * 32) >= 3
            || battle.Actors.Count(a => a.Alive && !a.Structure && !a.Worker && a.Target != 0 && a.Cell.X > 70) >= 6, "They fight in the east (corpses or engaged soldiers)");
        GD.Print($"Rival: red {battle.Actors.Count(a => a.Team == 1 && a.Alive)}, rival {battle.Actors.Count(a => a.Team == 2 && a.Alive)}, after {battle.Elapsed / 60:0} min, stream +{skip}");
        return true;
    }
}

public partial class TestRunner
{
    /// <summary>The improved AI (a choice of the settings): at war the settlements send waves against each other's buildings and the fighting leaves corpses.</summary>
    private void SkirmishImprovedChecks()
    {
        var rules = GameData.Read<SkirmishRules>("res://data/skirmish.json"); rules.RivalSlot = 1;
        using var battle = new Skirmish(GameData.Read<MapData>("res://assets/imported/map.json"), GameData.Read<ScenarioData>("res://assets/imported/scenario.json"),
            GameData.Read<TemplatesData>("res://assets/imported/templates.json"), rules);
        Check(!battle.ImprovedAi, "The original AI is the default (the user's decision of 23.12)"); battle.ImprovedAi = true;
        for (int second = 0; second < 25 * 60 && !(battle.WavesLaunched >= 2 && battle.Corpses.Count(c => c[1] == 2) >= 3); second += 10)
            for (int t = 0; t < (int)(10 * 18.2); t++) battle.Advance(1 / 18.2);
        Check(battle.WavesLaunched >= 2, $"The improved AI launches attack waves ({battle.WavesLaunched})");
        Check(battle.Corpses.Count(c => c[1] == 2) >= 3, "The waves fight (corpses)");
    }
}
