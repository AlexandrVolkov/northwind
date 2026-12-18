using System.Buffers.Binary;
using Godot;
using Northwind;

public partial class TestRunner
{
    /// <summary>The horde of Teymur (docs/horde.md): the camps of slot 4 count down, found a «Шатер» of ARMY__01 and wake the AI with the character 4.</summary>
    private void SkirmishHordeChecks()
    {
        var rules = GameData.Read<SkirmishRules>("res://data/skirmish.json"); rules.HordeSlot = 4;
        using var battle = new Skirmish(GameData.Read<MapData>("res://assets/imported/map.json"), GameData.Read<ScenarioData>("res://assets/imported/scenario.json"),
            GameData.Read<TemplatesData>("res://assets/imported/templates.json"), rules);
        void Run(double seconds) { for (int t = 0; t < (int)(seconds * 18.2); t++) battle.Advance(1 / 18.2); }
        Check(battle.Camps.Count == 4 && battle.Camps.All(c => c[3] == 4 && c[0x15] == 0 && BinaryPrimitives.ReadUInt32LittleEndian(c.AsSpan(0x23)) >= 0x2710), "Four camps of the horde wait with the timer 2710h+9E41");
        Run(30);
        Check(!battle.Actors.Any(a => a.Team == 3), "Before the timer runs out the horde has no settlement");
        BinaryPrimitives.WriteUInt32LittleEndian(battle.Camps[0].AsSpan(0x23), 3);
        Run(5);
        var tent = battle.Actors.FirstOrDefault(a => a.Team == 3 && a.Source.TemplateFile == "ARMY__01.DAT");
        Check(tent != null && tent.Source.TemplateName == "Шатер" && tent.Record[3] == 4, "The camp founds a «Шатер» of ARMY__01 for slot 4");
        Check(battle.Camps[0][0x15] == 1, "The camp goes to state 1 (feeding)");
        Check(battle.AiBlock(4)[0x5c] != 0, "The horde's AI block counts its building (+5C)");
        for (int minute = 0; minute < 6; minute++)
        {
            Run(60);
            GD.Print($"Horde +{minute + 1} min: tent done {tent!.ConstructionRemaining <= 0}, units {string.Join(",", battle.Actors.Where(a => a.Team == 3 && a.Alive && !a.Structure).GroupBy(a => a.Source.TemplateName).Select(g => g.Key + g.Count()))}, res {battle.AiResources(4)}");
        }
        var names = battle.Actors.Where(a => a.Team == 3 && !a.Structure && a.Source.TemplateFile == "ARMY__01.DAT").Select(a => a.Source.TemplateName).ToHashSet();
        Check(names.Count >= 4 && names.Contains("Мечник") && names.Contains("Всадник"), $"The Шатер produces ARMY__01 units ({string.Join(", ", names)})");
        Check(battle.Diplomacy.AtWar(4, 0), "The horde is at war with the player (scenario diplomacy)");
        // The horde marches and fights: the check is by events (the army left the radius of 15 cells around its tent and a soldier of it was in a fight with a hostile settlement), not by the farthest
        // distance reached, which depends on the stream of random numbers and on how the armies of the other settlements happen to meet (8.12).
        // The army is counted at its largest over the minutes: read after a lost battle the count says nothing of what the horde raised (14.12: with AC63 at the AI's exits the horde marched
        // three minutes earlier, had 45 soldiers at +10 min and 18 at +14 after its fight, with the same 82 releases as before).
        int far = 0, count = 0; bool left = false, fought = false;
        int Reach(SkirmishActor a) => Math.Max(Math.Abs(a.Cell.X - tent!.Cell.X), Math.Abs(a.Cell.Y - tent.Cell.Y));
        for (int minute = 0; minute < 8; minute++)
        {
            for (int second = 0; second < 60; second++)
            {
                Run(1);
                foreach (var a in battle.Actors.Where(a => a.Team == 3 && a.Alive && !a.Structure && !a.Worker))
                {
                    left |= Reach(a) > 15;
                    if (a.Target != 0 && battle.Find(a.Target) is { Alive: true } foe && battle.AtWar(a, foe)) fought = true;   // an attack on a hostile object
                    if (a.Health < a.MaxHealth) fought = true;   // or was wounded by one
                }
            }
            var army = battle.Actors.Where(a => a.Team == 3 && a.Alive && !a.Structure && !a.Worker).ToList();
            count = Math.Max(count, army.Count); far = Math.Max(far, army.Select(Reach).DefaultIfEmpty(0).Max());
            GD.Print($"Horde +{minute + 7} min: {army.Count} soldiers, farthest from tent {army.Select(Reach).DefaultIfEmpty(0).Max()}, left 15 cells {left}, fought {fought}, at war with 0: {battle.Diplomacy.AtWar(4, 0)}, squads {battle.AiBlock(4)[OriginalAiSquads.List]}");
        }
        Check(count >= 20 && left && fought && battle.Diplomacy.AtWar(4, 0), $"The horde's army leaves its tent and fights hostile settlements (at most {count} soldiers, left the radius of 15 cells {left}, fought {fought}, farthest {far})");
        GD.Print($"Horde: tent {tent?.Cell}, camps {string.Join(",", battle.Camps.Select(c => c[0x15]))}");
        // Command 58h (22F82, build) on the idle tent: its idle handler (ARMY__01.WRK DADh) answers ZF by the bit 40h, C8C9 gives the state 3, and the state 3 of the tent (D70h) is an empty
        // «xor al,al» (ZF = 1, the action is done): the tent passes the state 3 and lays nothing (the former adapter of ExecuteAiCommands built the template +22 of ARMY__02 for any building).
        int buildings = battle.Actors.Count(a => a.Team == 3 && a.Structure);
        tent!.Record[0x22] = 0; tent.Record[0x14] = 0x58;
        bool three = false;
        for (int t = 0; t < 40 && !three; t++) { battle.Advance(1 / 18.2); three = (tent.Record[0x14] & 7) == 3; }
        Run(2);
        Check(tent.Alive && three && battle.Actors.Count(a => a.Team == 3 && a.Structure) == buildings, $"The tent takes the command 58h into its empty state 3 and builds nothing (state 3 seen {three}, +14 {tent.Record[0x14]:X2})");
    }
}
