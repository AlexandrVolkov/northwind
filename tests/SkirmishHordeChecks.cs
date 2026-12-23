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
        Check(battle.Diplomacy.Hostile[4] == 0 && Enumerable.Range(0, 7).All(o => battle.Diplomacy.Relations[4, o] == 0 && !battle.Diplomacy.AtWar(o, 4)), "The scenario leaves the horde at peace and unknown (SCN +0F, +3A of slot 4)");
        Run(30);
        Check(!battle.Actors.Any(a => a.Team == 3), "Before the timer runs out the horde has no settlement");
        BinaryPrimitives.WriteUInt32LittleEndian(battle.Camps[0].AsSpan(0x23), 3);
        Run(5);
        var tent = battle.Actors.FirstOrDefault(a => a.Team == 3 && a.Source.TemplateFile == "ARMY__01.DAT");
        Check(tent != null && tent.Source.TemplateName == "Шатер" && tent.Record[3] == 4, "The camp founds a «Шатер» of ARMY__01 for slot 4");
        Check(battle.Camps[0][0x15] == 1, "The camp goes to state 1 (feeding)");
        Check(battle.AiBlock(4)[0x5c] != 0, "The horde's AI block counts its building (+5C)");
        // Its wars are its own doing: it meets a settlement, then declares war on it. A war before the meeting is an invention of the port (the adapter removed on 23.12).
        var met = new Dictionary<int, int>(); var wars = new Dictionary<int, int>(); int clock = 0;
        void Watch() { clock++; for (int o = 0; o < 7; o++) if (o != 4) { if (battle.Diplomacy.AtWar(4, o)) wars.TryAdd(o, clock); else if (battle.Diplomacy.Relations[4, o] != 0) met.TryAdd(o, clock); } }   // met: seen acquainted and still at peace
        for (int minute = 0; minute < 6; minute++)
        {
            for (int second = 0; second < 60; second++) { for (int u = 0; u < 18; u++) { battle.Advance(1 / 18.2); Watch(); } }
            GD.Print($"Horde +{minute + 1} min: tent done {tent!.ConstructionRemaining <= 0}, units {string.Join(",", battle.Actors.Where(a => a.Team == 3 && a.Alive && !a.Structure).GroupBy(a => a.Source.TemplateName).Select(g => g.Key + g.Count()))}, res {battle.AiResources(4)}");
        }
        var names = battle.Actors.Where(a => a.Team == 3 && !a.Structure && a.Source.TemplateFile == "ARMY__01.DAT").Select(a => a.Source.TemplateName).ToHashSet();
        Check(names.Count >= 4 && names.Contains("Мечник") && names.Contains("Всадник"), $"The Шатер produces ARMY__01 units ({string.Join(", ", names)})");
        // The horde marches and fights: the check is by events (the army left the radius of 15 cells around its tent and a soldier of it was in a fight with a hostile settlement), not by the farthest
        // distance reached, which depends on the stream of random numbers and on how the armies of the other settlements happen to meet (8.12).
        // The army is counted at its largest over the minutes: read after a lost battle the count says nothing of what the horde raised (14.12: with AC63 at the AI's exits the horde marched
        // three minutes earlier, had 45 soldiers at +10 min and 18 at +14 after its fight, with the same 82 releases as before).
        int far = 0, count = 0; bool left = false, fought = false;
        int Reach(SkirmishActor a) => Math.Max(Math.Abs(a.Cell.X - tent!.Cell.X), Math.Abs(a.Cell.Y - tent.Cell.Y));
        for (int minute = 0; minute < 20 && !(minute >= 8 && fought && wars.Count > 0); minute++)   // at least 8 minutes, then until the war: when the scouts meet a neighbour depends on the random stream
        {
            for (int second = 0; second < 60; second++)
            {
                for (int u = 0; u < 18; u++) { battle.Advance(1 / 18.2); Watch(); }
                foreach (var a in battle.Actors.Where(a => a.Team == 3 && a.Alive && !a.Structure && !a.Worker))
                {
                    left |= Reach(a) > 15;
                    if (a.Target != 0 && battle.Find(a.Target) is { Alive: true } foe && battle.AtWar(a, foe)) fought = true;   // an attack on a hostile object
                    if (a.Health < a.MaxHealth) fought = true;   // or was wounded by one
                }
            }
            var army = battle.Actors.Where(a => a.Team == 3 && a.Alive && !a.Structure && !a.Worker).ToList();
            count = Math.Max(count, army.Count); far = Math.Max(far, army.Select(Reach).DefaultIfEmpty(0).Max());
            GD.Print($"Horde +{minute + 7} min: {army.Count} soldiers, farthest from tent {army.Select(Reach).DefaultIfEmpty(0).Max()}, left 15 cells {left}, fought {fought}, wars {string.Join(",", wars.Keys)}, squads {battle.AiBlock(4)[OriginalAiSquads.List]}");
        }
        Check(wars.Count > 0 && wars.All(w => met.TryGetValue(w.Key, out int at) && at < w.Value), $"The horde declares war itself, and only on a people it has met: met {string.Join(",", met)}, wars {string.Join(",", wars)}");
        Check(count >= 20 && left && fought, $"The horde's army leaves its tent and fights hostile settlements (at most {count} soldiers, left the radius of 15 cells {left}, fought {fought}, farthest {far})");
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
    /// <summary>72BA: every finished step of a walk searches with D895, so a walker meets a settlement on the move, before he stops (D98F..D997, message 3; F250 marks both sides).</summary>
    private void WalkContactChecks()
    {
        using var battle = CreateSkirmish(); var hero = battle.Hero; byte mine = hero.Record[3];
        var home = battle.Objective; byte theirs = home.Record[3];
        foreach (var a in battle.Actors.Where(a => a != hero && a != home && a.Record[3] != mine).ToArray()) { a.Health = 0; battle.Occupancy.ClearReference(a.Id); }   // nobody else to see or to be seen by
        foreach (var a in battle.Actors.Where(a => a != hero && !a.Structure && a.Record[3] == mine).ToArray()) { a.Health = 0; battle.Occupancy.ClearReference(a.Id); }
        battle.Diplomacy.Relations[mine, theirs] = battle.Diplomacy.Relations[theirs, mine] = 0;
        int sight = hero.Parameters[0x47] + 1; Vector2I? from = null;
        for (int d = sight + 4; d < sight + 12 && from == null; d++)
            for (int k = -d; k <= d && from == null; k++)
                foreach (var c in new[] { home.Cell + new Vector2I(k, d), home.Cell + new Vector2I(-d, k), home.Cell + new Vector2I(k, -d), home.Cell + new Vector2I(d, k) })
                    if (battle.Inside(c) && battle.CanStand(hero, c)) { from = c; break; }
        Check(from != null, "There is ground to walk from");
        battle.Occupancy.ClearReference(hero.Id);
        BinaryPrimitives.WriteUInt32LittleEndian(hero.Record.AsSpan(4), (uint)from!.Value.X * 32 + 16); BinaryPrimitives.WriteUInt32LittleEndian(hero.Record.AsSpan(8), (uint)from.Value.Y * 32 + 16);
        battle.Occupancy.WriteFootprint(1, 1, hero.Record[0x0d], (uint)from.Value.X * 32 + 16, (uint)from.Value.Y * 32 + 16, hero.Id);
        for (int i = 0; i < 20; i++) battle.Advance(1 / 18.2);
        Check(battle.Diplomacy.Relations[mine, theirs] == 0, "Out of sight the peoples do not know each other");
        battle.Events.Clear();
        battle.Move([hero.Id], home.Cell + (from.Value - home.Cell).Sign() * 3); bool walking = false; int steps = 0; var last = hero.Cell;
        for (int i = 0; i < 900 && battle.Diplomacy.Relations[mine, theirs] == 0; i++) { battle.Advance(1 / 18.2); if (hero.Cell != last) { steps++; last = hero.Cell; } walking = (hero.Record[0x2d] & 15) == 2; }
        Check(battle.Diplomacy.Relations[mine, theirs] == 1 && battle.Diplomacy.Relations[theirs, mine] == 1 && walking && steps > 0, $"The walker meets the settlement on the move: relation {battle.Diplomacy.Relations[mine, theirs]}/{battle.Diplomacy.Relations[theirs, mine]}, walking {walking}, {steps} steps from {from} to {home.Cell}");
        for (int i = 0; i < 60; i++) battle.Advance(1 / 18.2);
        Check(battle.Events.Count(e => e.Contains("неизвестный народ")) == 1, $"The meeting is announced once, not at every step ({string.Join(" | ", battle.Events)})");
        // A full queue refuses the message (EDD5, AL = FFh): the relation stays 0 and the next step asks again, so the line of the port must not be written.
        battle.Events.Clear(); battle.Diplomacy.Relations[mine, theirs] = 0;
        for (int k = 0; k < 8; k++) battle.Diplomacy.Queue[mine, k] = new DiplomacyMessage { Type = 0x7f, Other = (byte)(0x40 + k), Deadline = uint.MaxValue };
        battle.SearchWorldForTest(mine).Contacted(new(mine, theirs, 0, 0));
        Check(battle.Events.Count == 0 && battle.Diplomacy.Relations[mine, theirs] == 0, "A refused message is not announced");
    }
}
