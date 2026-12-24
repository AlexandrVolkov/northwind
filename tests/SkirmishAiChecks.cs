using System.Buffers.Binary;
using Godot;
using Northwind;

public partial class TestRunner
{
    /// <summary>Mode "skirmish-ai": the enemy settlement driven by the original AI (scripts/SkirmishAi.cs). In peace it builds a
    /// barracks, hires units with its own resources, guards its buildings and patrols; it attacks nobody. After the player
    /// declares war it raises military requests, and its guards fight the player's army at the castle.</summary>
    /// <summary>Under the original AI the command 58h of an enemy worker goes to the unit step 8227 (the next state 3 = 84AA of the table 7F5): the record leads the felling, no job of the port
    /// (GatherTree) is set — EnemyWorkerCommand no longer turns 58h into a job (20.12).</summary>
    private void AiFellerChecks()
    {
        using var battle = CreateSkirmish(); battle.ImprovedAi = false;
        bool led = false, felled = false, walked = false, portJob = false;
        for (int t = 0; t < (int)(300 * 18.2) && !(felled && walked); t++)
        {
            battle.Advance(1 / 18.2);
            foreach (var w in battle.Actors.Where(a => a.Team == 1 && a.Alive && a.Worker))
            {
                if (battle.IsAiFellerLed(w)) { led = true; if ((w.Record[0x34] & 31) != 0 && (w.Record[0x14] & 7) == 3) felled = true; if ((w.Record[0x14] & 0x78) == 0x48 || (w.Record[0x14] & 0x47) == 1) walked = true; }
                if (w.GatherTree != null) portJob = true;
            }
        }
        Check(led && felled && !portJob, $"An enemy worker fells by its record (58h → 8227 → state 3 = 84AA), with no job of the port (led {led}, felling {felled}, port job {portJob})");
        Check(walked, "An enemy worker walks by its record too (48h → 8227 → state 1 = 8273)");
    }

    /// <summary>The turning points of the felling cycle, update by update as in the original (tools/compare_soak_with_original.py over a dump of the map 5, 23.12): the update after the load 8659 has its sawmill (+15 = 1),
    /// the next one asks for the walk (+30 = 91h, 8F70); the update that takes the load away also takes the request 58h (+14 = 3): the table of the carrier 8FE still serves it.</summary>
    private void AiCarrierCycleChecks()
    {
        using var battle = CreateSkirmish(); battle.ImprovedAi = false;
        var age = new Dictionary<uint, int>(); int loads = 0, returns = 0; string wrong = "";
        for (int t = 0; t < (int)(900 * 18.2) && (loads < 3 || returns < 3); t++)
        {
            var before = battle.Actors.Where(a => a.Team == 1 && a.Alive && a.Worker && a.Record[0x31] == 3).Select(a => a.Id).ToHashSet();
            battle.Advance(1 / 18.2);
            foreach (var w in battle.Actors.Where(a => a.Team == 1 && a.Alive && a.Worker))
            {
                bool carries = w.Record[0x31] == 3; string now = $"{w.Record[0x14]:X2}/{w.Record[0x15]:X2}/{w.Record[0x30]:X2}";
                if (carries && !before.Contains(w.Id)) { age[w.Id] = 0; continue; }
                if (carries && age.TryGetValue(w.Id, out int n))
                {
                    age[w.Id] = ++n; bool mill = BinaryPrimitives.ReadUInt32LittleEndian(w.Record.AsSpan(0x1c)) != 0;
                    if (!mill) { age.Remove(w.Id); continue; }   // no sawmill stands yet: C439 has nothing to give
                    if (n == 1 && w.Record[0x15] != 1 || n == 2 && w.Record[0x30] != 0x91) wrong = $"{t}: load + {n}: {now}";
                    if (n == 2) { loads++; age.Remove(w.Id); }
                }
                if (!carries && w.Source.TemplateIndex == OriginalOreRules.EmptyWorker && before.Contains(w.Id) && battle.IsAiFellerLed(w))
                { returns++; if ((w.Record[0x14] & 0x47) != 3) wrong = $"{t}: return: {now}"; }
            }
        }
        Check(loads >= 3 && returns >= 3 && wrong == "", $"The carrier of timber loses no update between the load, the sawmill and the next tree ({loads} loads, {returns} returns; {wrong})");
    }

    private void AiMinerChecks()
    {
        using var battle = CreateSkirmish(); battle.ImprovedAi = false;
        bool led = false, ore = false, delivered = false, portJob = false;
        for (int t = 0; t < (int)(600 * 18.2) && !delivered; t++)
        {
            battle.Advance(1 / 18.2);
            foreach (var w in battle.Actors.Where(a => a.Team == 1 && a.Alive && a.Worker))
            {
                if (w.MineJob) portJob = true;
                if (!battle.IsAiMinerLed(w)) continue;
                led = true;
                if (w.Record[0x31] is 1 or 2) ore = true;
                else if (ore && (w.Record[0x15] & 15) == 1) delivered = true;   // the carrier gave the bag in the castle and went back to the mine (86B6 phase 2 → 1)
            }
        }
        Check(led && ore && delivered && !portJob, $"An enemy worker mines by its record (60h → 8227 → state 4 = 86B6), with no job of the port (led {led}, ore {ore}, delivered {delivered}, port job {portJob})");
        // The AI sends the miner elsewhere (1F701: +1C = the new building, +14 = (+14 & 7) | 60h): the record leads, Target does not write the old mine back with the attack request 50h.
        var miner = battle.Actors.First(a => a.Team == 1 && a.Alive && battle.IsAiMinerLed(a) && (a.Record[0x14] & 7) == 4);
        uint old = BinaryPrimitives.ReadUInt32LittleEndian(miner.Record.AsSpan(0x1c));
        var other = battle.Actors.First(a => a.Team == 1 && a.Alive && a.Structure && a.Id != old);
        BinaryPrimitives.WriteUInt32LittleEndian(miner.Record.AsSpan(0x1c), other.Id); miner.Record[0x14] = (byte)((miner.Record[0x14] & 7) | 0x60);
        battle.Advance(1 / 18.2);
        Check(BinaryPrimitives.ReadUInt32LittleEndian(miner.Record.AsSpan(0x1c)) != old && (miner.Record[0x14] & 0x78) != 0x50, "A new job of the AI in +1C is not overwritten by the old mine with an attack request");
    }

    private void SkirmishAiChecks()
    {
        using var battle = CreateSkirmish(); battle.ImprovedAi = false;   // the original's logic (the setting «ИИ: оригинальный»)
        void Run(double seconds) { for (int t = 0; t < (int)(seconds * 18.2); t++) battle.Advance(1 / 18.2); }
        var start = battle.EnemyResources;
        int units0 = battle.Actors.Count(a => a.Team == 1 && a.Alive && !a.Structure);
        Run(150);
        var ai = battle.EnemyAiBlock.ToArray();
        Check(BinaryPrimitives.ReadUInt32LittleEndian(ai.AsSpan(1)) > 2000, "Enemy AI turns once per game tick");
        Check(BinaryPrimitives.ReadUInt32LittleEndian(ai.AsSpan(0x19e9)) > 0, "Enemy AI census counts its army strength");
        Check(battle.Actors.Any(a => a.Team == 1 && a.Source.TemplateName == "Казарма"), "The enemy AI orders a barracks (227C7 mode 5 → 3, castle command 58h)");
        Check(battle.EnemyResources.Third < start.Third, "The enemy pays from its own resources (participant +18..+24)");
        Check(battle.Actors.Count(a => a.Team == 1 && a.Alive && !a.Structure) > units0, "The barracks hires units for the enemy (command 60h)");
        Check(Enumerable.Range(0, ai[0x9df]).All(k => ai[0x9e0 + k * 0x52 + 2] is 4 or 8 or 9 or 10), "In peace the garrison sets guards (state 4) and patrols (state 8); workers form squads 9/10");
        Check(Enumerable.Range(0, ai[0x9df]).Any(k => ai[0x9e0 + k * 0x52 + 2] is 9 or 10), "The enemy economy forms worker squads (221AE → states 9/10)");
        // The squads walk to their sites first: how soon the first worker is at work depends on the walk, so the check waits up to another 100 s.
        for (int t = 0; t < (int)(100 * 18.2) && !battle.Actors.Any(a => a.Team == 1 && a.Alive && a.Worker && (a.Record[0x14] & 7) is 3 or 4); t++) battle.Advance(1 / 18.2);
        Check(battle.Actors.Any(a => a.Team == 1 && a.Alive && a.Worker && (a.Record[0x14] & 7) is 3 or 4), "Enemy workers take jobs from the AI (1F476/1F653: timber or mine)");
        var enemy = battle.Actors.Where(a => a.Team == 1 && !a.Structure && !a.Worker).ToArray();   // workers' activity 3 is timber work
        Check(enemy.All(a => a.Target == 0 && a.Record[0x14] is not (2 or 3)), "In peace the enemy attacks nobody");

        var castle0 = battle.Actors.First(a => a.Team == 1 && a.Source.TemplateName == "Замок");
        var mine = battle.Actors.Where(a => a.Team == 0 && !a.Structure && !a.Worker).Select(a => a.Id).ToArray();
        battle.Attack(mine, castle0.Id); battle.Attack(mine, castle0.Id); battle.Stop(mine);
        Check(battle.AtWar(battle.Hero, castle0), "The player declared war");
        bool requests = false;
        for (int second = 0; second < 150 && !requests; second += 5)
        {
            Run(5);
            ai = battle.EnemyAiBlock.ToArray();
            requests = Enumerable.Range(0, 20).Any(k => ai[0x1ab + k * 0x15] is 7 or 8 or 9);
        }
        Check(requests, "At war the AI plans a campaign, an army or a chase (requests 7/8/9)");
        battle.Move(mine, castle0.Cell + new Vector2I(4, 4));
        bool fought = false;
        for (int second = 0; second < 300 && !fought; second += 5)
        {
            Run(5);
            fought = battle.Actors.Any(a => a.Team == 1 && !a.Structure && (!a.Alive || a.Target != 0 || a.Record[0x14] is 2 or 3));
        }
        Check(fought, "The enemy fights the player's army near the castle");
        // The campaign (plan 7): the army request 8 is raised and fills (the march itself: see docs/continuation.md, open problem after the
        // research of the laboratory was ported: the army class now draws knights, riders and catapults, and the fill is slow).
        battle.Move(mine, battle.PlayerCastle.Cell);
        bool army = false;
        for (int second = 0; second < 600 && !army; second += 10)
        {
            Run(10);
            var block = battle.EnemyAiBlock.ToArray();
            army = Enumerable.Range(0, 20).Any(k => block[0x1ab + k * 0x15] == 8);
        }
        Check(army, "At war the enemy raises the army request (kind 8) of its campaign");
        var foe = battle.Actors.Where(a => a.Team == 1 && a.Alive && !a.Structure && !a.Worker).OrderBy(a => (a.Cell - battle.PlayerCastle.Cell).Length()).First();
        battle.Attack(mine, foe.Id);   // the player's army goes to meet the nearest enemy soldier
        for (int second = 0; second < 1200 && !battle.Corpses.Any(c => c[1] == 2); second += 10) Run(10);
        Check(battle.Corpses.Any(c => c[1] == 2), "The fallen leave corpses (A4DF → 9727, ARMY__02 type 1)");
        GD.Print($"Skirmish AI: squads {battle.EnemySquadCount}, enemy units {battle.Actors.Count(a => a.Team == 1 && a.Alive && !a.Structure)}, resources {battle.EnemyResources}");
    }
}

public partial class TestRunner
{
    /// <summary>The debris of a collapsing building hurts the units under it (an addition of the port).</summary>
    private void DebrisChecks()
    {
        using var battle = CreateSkirmish();
        var building = battle.Actors.First(a => a.Team == 1 && a.Structure && a.Alive);
        var unit = battle.Actors.First(a => a.Team == 0 && a.Alive && !a.Structure && !a.Worker);
        System.Buffers.Binary.BinaryPrimitives.WriteUInt32LittleEndian(unit.Record.AsSpan(4), (uint)building.Position.X);
        System.Buffers.Binary.BinaryPrimitives.WriteUInt32LittleEndian(unit.Record.AsSpan(8), (uint)building.Position.Y);
        int before = unit.Health; building.Record[0x19] = 0;
        typeof(Skirmish).GetMethod("Bury", System.Reflection.BindingFlags.NonPublic | System.Reflection.BindingFlags.Instance)!.Invoke(battle, [building]);
        for (int t = 0; t < 10 && building.Collapsing; t++) battle.Advance(1 / 18.2);   // a building led by its script falls when its frame tail's countdown FFh→FAh ends
        Check(unit.Health < before || !unit.Alive, $"The debris of a collapsed building hurts the unit under it ({before} → {unit.Health})");
    }

    /// <summary>The second AI settlement of a campaign map is the scenario's own (its slot, objects, character, stores and relations), not the observation copy of the first map.</summary>
    private void ScenarioRivalChecks()
    {
        var expected = new Dictionary<int, int> { [2] = 5, [3] = -1, [4] = -1, [5] = 5, [6] = -1, [7] = 1, [8] = 5, [9] = 2, [10] = -1, [21] = -1, [22] = 5 };
        var found = expected.Keys.ToDictionary(m => m, m => Skirmish.ScenarioRivalSlot(GameData.Read<ScenarioData>(MapAssets.Dir(m) + "/scenario.json"), 0, 3, 4));
        Check(expected.All(e => found[e.Key] == e.Value), $"The second settlement of each campaign map is the slot of the scenario with ARMY__02 objects ({string.Join(" ", found.Select(f => $"{f.Key}:{f.Value}"))})");
        var rules = GameData.Read<SkirmishRules>("res://data/skirmish.json"); rules.RivalSlot = 5;
        var scenario = GameData.Read<ScenarioData>(MapAssets.Dir(2) + "/scenario.json");
        using var battle = new Skirmish(GameData.Read<MapData>(MapAssets.Dir(2) + "/map.json"), scenario, GameData.Read<TemplatesData>("res://assets/imported/templates.json"), rules);
        var slot = scenario.Slots.Single(x => x.SlotIndex == 5);
        var mine = battle.Actors.Where(a => a.Team == 2).ToList();
        int wanted = slot.Objects.Count(o => o.TemplateFile == "ARMY__02.DAT" && rules.Units.TryGetValue(o.TemplateName, out var u) && !u.Worker);
        Check(battle.ScenarioRival && mine.Count == wanted && mine.All(a => a.Record[3] == 5 && slot.Objects.Contains(a.Source)), $"Alexander's settlement on map 2 is his own objects of slot 5 ({mine.Count} of {wanted})");
        var raw = Convert.FromHexString(slot.RawRecordHex); var start = OriginalResourceRules.ReadScenario(raw);
        Check(battle.AiResources(5).First == start.First * rules.AiStartBoost, $"The rival starts with the stores of its own SCN record ({battle.AiResources(5).First} = {start.First}·{rules.AiStartBoost})");
        Check(battle.Diplomacy.AtWar(3, 5) == ((BitConverter.ToUInt32(raw, 0x0f) & (1u << 3)) != 0), "The rival's relations to the enemy are those of the scenario (no declared war of the observation copy)");
    }

    /// <summary>The settlement of Teymur on map 3 (slot 4, ARMY__01): its buildings and soldiers are loaded with the rules of their army, it produces its own soldiers, and its ARMY__02 gates are not producers.</summary>
    private void HordeSettlementChecks()
    {
        var rules = GameData.Read<SkirmishRules>("res://data/skirmish.json"); rules.HordeSlot = 4; rules.AiStartBoost = 10;
        using var battle = new Skirmish(GameData.Read<MapData>(MapAssets.Dir(3) + "/map.json"), GameData.Read<ScenarioData>(MapAssets.Dir(3) + "/scenario.json"),
            GameData.Read<TemplatesData>("res://assets/imported/templates.json"), rules);
        var horde = battle.Actors.Where(a => a.Team == 3 && a.Source.TemplateFile == "ARMY__01.DAT").ToList();
        var names = horde.Select(a => a.Source.TemplateName).ToHashSet();
        Check(new[] { "Замок", "Казарма", "Завод", "Башня", "Забор", "Всадник", "Лучник", "Мавр", "Поджигатель" }.All(names.Contains) && horde.All(a => a.Record[3] == 4),
            $"Teymur's settlement on map 3 is loaded from slot 4 ({horde.Count} objects of ARMY__01: {string.Join(",", names)})");
        Check(horde.Where(a => a.Source.TemplateName == "Всадник").All(a => !a.Worker && a.Rules.Damage != 0), "The horde's riders (DAT[40] = B00h) are soldiers, not workers");
        Check(battle.Diplomacy.AtWar(4, 0) && battle.Diplomacy.AtWar(0, 4) && !battle.Diplomacy.AtWar(4, 3) && !battle.Diplomacy.AtWar(3, 4), "Teymur's wars on map 3 are those of the scenario (SCN +0F = 7: the slots 0..2, not the enemy 3)");
        int before = battle.Actors.Count(a => a.Team == 3 && !a.Structure);
        for (int t = 0; t < 18 * 90; t++) battle.Advance(1 / 18.2);
        var made = battle.Actors.Where(a => a.Team == 3 && !a.Structure && a.Source.RuntimeReference >= 0x100000).ToList();
        Check(made.Count > 0 && made.All(a => a.Source.TemplateFile == "ARMY__01.DAT"), $"The horde produces soldiers of its own army ({string.Join(",", made.GroupBy(a => a.Source.TemplateFile[7] + a.Source.TemplateName).Select(g => g.Key + g.Count()))})");
    }

    /// <summary>The workers of the scenario are loaded with their records (2EA0 reads every record): the enemy's worker of map 1 and the five ARMY__01 workers of Teymur on map 3.</summary>
    private void ScenarioWorkerChecks()
    {
        using (var battle = CreateSkirmish())
        {
            var scenario = GameData.Read<ScenarioData>("res://assets/imported/scenario.json");
            var source = scenario.Slots.Single(x => x.SlotIndex == battle.Rules.EnemySlot).Objects.Where(o => o.TemplateName == "Рабочий").ToList();
            var workers = battle.Actors.Where(a => a.Worker && source.Any(o => o.RuntimeReference == a.Source.RuntimeReference)).ToList();
            Check(source.Count == 1 && workers.Count == 1 && workers[0].Team == 1 && workers[0].Record.AsSpan(0, 0x28).SequenceEqual(Convert.FromHexString(source[0].RawRecordHex).AsSpan(0, 0x28)), $"The enemy's worker of map 1 is loaded with its scenario record (+0..+27; +28 is the route of the port; {workers.Count} of {source.Count})");
            var start = workers.FirstOrDefault()?.Position;
            int began = 0;   // the AI's first order comes by its random byte: at the updates 646..1671 over 16 starts of the stream (804..1667 before the mages drew theirs)
            for (; began < 18 * 200 && workers.Count == 1 && workers[0].Alive && workers[0].Position == start && workers[0].Record[0x31] == 0; began++) battle.Advance(1 / 18.2);
            Check(workers.Count == 1 && workers[0].Alive && (workers[0].Position != start || workers[0].Record[0x31] != 0), $"The enemy's worker of the scenario works (moves or carries from the update {began} on; {start} → {workers.FirstOrDefault()?.Position})");
        }
        var rules = GameData.Read<SkirmishRules>("res://data/skirmish.json"); rules.HordeSlot = 4;
        using var horde = new Skirmish(GameData.Read<MapData>(MapAssets.Dir(3) + "/map.json"), GameData.Read<ScenarioData>(MapAssets.Dir(3) + "/scenario.json"),
            GameData.Read<TemplatesData>("res://assets/imported/templates.json"), rules);
        int n = horde.Actors.Count(a => a.Worker && a.Source.TemplateFile == "ARMY__01.DAT" && a.Source.RuntimeReference < 0x100000);
        Check(n == 5, $"Teymur's five workers of ARMY__01 are loaded ({n})");
    }
}
