using System;
using System.Buffers.Binary;
using System.Collections.Generic;
using System.Linq;
using System.Reflection;
using System.Text.Json;
using Godot;
using Northwind;

/// <summary>The mutiny 1188F → 117C5 (docs/mutiny.md) on the maps 1..10 against the machine code (tools/verify_mutiny.py): the same steps D3E5, 1E7EA and 9BF9 without the turns of the objects, the same discontent and the same random byte.</summary>
public partial class TestRunner
{
    private void MutinyChecks()
    {
        const BindingFlags hidden = BindingFlags.NonPublic | BindingFlags.Instance;
        using var fixture = GameData.Read<JsonDocument>("res://tests/fixtures/mutiny.json"); var root = fixture.RootElement; int start = root.GetProperty("start").GetInt32(), tail = root.GetProperty("tail").GetInt32();
        string only = System.Environment.GetEnvironmentVariable("TURN_MAP") ?? ""; int happened = 0;
        foreach (var row in root.GetProperty("rows").EnumerateArray())
        {
            int map = row.GetProperty("map").GetInt32(), player = row.GetProperty("player").GetInt32(), rebel = row.GetProperty("rebel").GetInt32(); if (only != "" && only != map.ToString()) continue;
            foreach (bool old in new[] { false, true })
            {
                using var battle = MutinyBattle(map, player, old);
                var population = typeof(Skirmish).GetMethod("PopulationStep", hidden)!; var wind = typeof(Skirmish).GetMethod("WindStep", hidden)!; var turn = typeof(Skirmish).GetMethod("TickAi", hidden)!; var clock = typeof(Skirmish).GetField("_globalTick", hidden)!;
                var wrong = new List<string>(); int? recipient = null; battle.Mutinied = (_, to) => recipient = to;
                void Step(int tick) { clock.SetValue(battle, Convert.ChangeType(tick, clock.FieldType)); population.Invoke(battle, [0]); turn.Invoke(battle, null); wind.Invoke(battle, null); }
                for (int n = 0; n < start; n++) Step(1 + n / 2);
                Compare("before");
                BinaryPrimitives.WriteUInt32LittleEndian(battle.AiBlockForTest(rebel).AsSpan(0x73), 0x2711); battle.SeedForTest(row.GetProperty("seed").GetByte(), battle.RandomIndices[1]);
                clock.SetValue(battle, Convert.ChangeType(0, clock.FieldType)); population.Invoke(battle, [0]); Compare("after"); var port = new List<string>(); int now = 0; battle.TurnEnded = (slot, before) => { if (!before.SequenceEqual(battle.RandomIndices)) port.Add($"{now},{slot},{string.Join(",", battle.RandomIndices)}"); };
                now = start + 1; turn.Invoke(battle, null); wind.Invoke(battle, null);
                for (int n = 0; n < tail; n++) { now++; Step(1 + n / 2); }
                Compare("later");
                var asked = row.GetProperty("turns").EnumerateArray().Select(t => string.Join(",", t.EnumerateArray())).ToList(); int same = asked.Zip(port).TakeWhile(x => x.First == x.Second).Count();
                if (same < asked.Count || port.Count != asked.Count) wrong.Add($"{same} of {asked.Count} turns that draw are the original's, then {port.ElementAtOrDefault(same)} instead of {asked.ElementAtOrDefault(same)}");
                if (old) { Check(recipient == null && wrong.Count > 0, $"mutiny: map {map}, the participant {rebel}: nothing happens before the version 24"); continue; }
                bool native = row.GetProperty("messages").EnumerateArray().Any(m => m[1].GetInt32() == 15); if (native) happened++;
                Check(native == (recipient != null), $"mutiny: map {map}, the participant {rebel}: it happens as in the original ({native})");
                Check(wrong.Count == 0, $"mutiny: map {map}, the participant {rebel}: {wrong.Count} differ; {string.Join("; ", wrong.Take(6))}");

                void Compare(string when)
                {
                    var state = row.GetProperty(when); var random = state.GetProperty("random").EnumerateArray().Select(v => v.GetByte()).ToArray();
                    if (!random.SequenceEqual(battle.RandomIndices)) wrong.Add($"{when}: random {string.Join(",", battle.RandomIndices)} instead of {string.Join(",", random)}");
                    int p = -1;
                    foreach (var slot in state.GetProperty("slots").EnumerateArray())
                    {
                        p++; var ai = battle.AiBlockForTest(p); uint U(int at) => BinaryPrimitives.ReadUInt32LittleEndian(ai.AsSpan(at)); var s = p == player ? battle.Resources : battle.AiResources(p);
                        void Same(string what, string port) { string theirs = slot.GetProperty(what).GetRawText(); if (port != theirs) wrong.Add($"{when}, participant {p}, {what}: {port} instead of {theirs}"); }
                        Same("kind", $"{ai[5]}"); Same("strength", $"{U(0x19f1)}"); Same("discontent", $"{(int)U(0x73)}"); Same("stores", $"[{s.First},{s.Second},{s.Third},{s.Fourth}]");
                        Same("war", $"{battle.Diplomacy.Hostile[p]}"); Same("relations", $"[{string.Join(",", Enumerable.Range(0, slot.GetProperty("relations").GetArrayLength()).Select(q => battle.Diplomacy.Relations[p, q]))}]");
                        if (slot.GetProperty("objects").ValueKind != JsonValueKind.Array) continue;
                        // the old record of the one who has gone over keeps its place in the chain without health: the port has it as an old record
                        var mine = battle.Actors.Where(a => a.Record[3] == p && a.PoolRecord != Skirmish.PoolDetached && a.Record[0x19] != 0).Select(a => $"[{a.Record[0]},{a.Record[0xe]},{(uint)a.Position.X},{(uint)a.Position.Y},{a.Record[0xd]},{a.Record[0x14]},{a.Record[0x19]}]").Order(StringComparer.Ordinal).ToList();
                        var theirs = slot.GetProperty("objects").EnumerateArray().Where(o => o[7].GetInt32() != 0 && !(o[1].GetInt32() == 0 || o[1].GetInt32() == 3 && o[2].GetInt32() is 28 or 31)).Select(o => $"[{string.Join(",", o.EnumerateArray().Skip(1))}]").Order(StringComparer.Ordinal).ToList();
                        var less = theirs.Except(mine).ToList(); var more = mine.Except(theirs).ToList();
                        if (less.Count + more.Count > 0 || mine.Count != theirs.Count) wrong.Add($"{when}, participant {p}: {mine.Count} objects of {theirs.Count}, missing {string.Join(" ", less.Take(4))}, more {string.Join(" ", more.Take(4))}");
                    }
                }
            }
        }
        if (only is "" or "life") MutinyLife();
        if (only == "") Check(happened == 18, $"mutiny: {happened} of 20 cases end in a mutiny");
    }
    /// <summary>The whole game after a mutiny against the player of the map 1 and the horde of the map 3 (a participant without a settlement at the start): the castle stands, the new neighbour lives and works, the player keeps his leader and his other men, a save brings all of it back.</summary>
    private void MutinyLife()
    {
        const BindingFlags hidden = BindingFlags.NonPublic | BindingFlags.Instance;
        foreach (var (map, rebel, slot) in new[] { (1, 0, 4), (3, 4, 5) })
        {
            using var battle = MutinyBattle(map, 0, false); (byte From, byte To)? seen = null; battle.Mutinied = (from, to) => seen ??= (from, to);
            for (int n = 0; n < 40; n++) battle.Advance(1 / battle.Rules.TicksPerSecond);
            BinaryPrimitives.WriteUInt32LittleEndian(battle.AiBlockForTest(rebel).AsSpan(0x73), 0x2711);
            var clock = typeof(Skirmish).GetField("_globalTick", hidden)!; int own = battle.Actors.Count(a => a.Alive && a.Record[3] == rebel);
            for (int n = 0; n < 256 && seen == null; n++) { battle.SeedForTest(0, 0); clock.SetValue(battle, (byte)0); battle.AiBlockForTest(rebel)[0x73] = 0x11; battle.AiBlockForTest(rebel)[0x74] = 0x27; for (int s = 0; s < 256; s++) { battle.SeedForTest((byte)s, 0); typeof(Skirmish).GetMethod("Discontent", hidden)!.Invoke(battle, null); if (seen != null) break; } }
            Check(seen == ((byte)rebel, (byte)slot), $"mutiny: map {map}: the men of the participant {rebel} go over to {seen}"); if (seen == null) continue;
            var gone = battle.Actors.Where(a => a.Record[3] == slot && !a.Structure && a.Alive).Select(a => a.Id).ToArray();
            Check(battle.Diplomacy.AtWar(rebel, slot) && battle.Diplomacy.AtWar(slot, rebel) && battle.AiSlots.Contains(slot) && battle.SlotOfTeam(battle.TeamOfSlot(slot)) == slot, $"mutiny: map {map}: the war of the two");
            for (int n = 0; n < 60; n++) battle.Advance(1 / battle.Rules.TicksPerSecond);
            var castle = battle.Actors.FirstOrDefault(a => a.Record[3] == slot && a.Structure && a.Source.TemplateIndex == 2);
            Check(castle is { Alive: true, ConstructionRemaining: <= 0 }, $"mutiny: map {map}: the castle of the new neighbour stands ({castle?.Source.TemplateName}, {castle?.Record[0x19]}, {castle?.ConstructionRemaining})");
            battle.Mutinied = null; battle.SyncObjectPool(); using (var twin = WorldImage.Read(WorldImage.Write(battle), GameData.Read<TemplatesData>("res://assets/imported/templates.json"))!)
                Check(twin.AiSlots.SequenceEqual(battle.AiSlots) && WorldImage.Differ(battle, twin) == "", $"mutiny: map {map}: the image of the world keeps the new settlement");
            for (int n = 0; n < 4000; n++) battle.Advance(1 / battle.Rules.TicksPerSecond);
            var now = battle.Actors.Where(a => a.Record[3] == slot && a.Alive).ToList(); GD.Print($"mutiny: map {map}: {own} -> {gone.Length} went; after 4000 updates {string.Join(", ", now.GroupBy(a => a.Source.TemplateName).Select(g => $"{g.Key} {g.Count()}"))}; stores {battle.AiResources(slot)}, enemy {battle.AiResources(3)}, outcome «{battle.Outcome}», leader {battle.Hero.Record[0x19]}");
            Check(now.Any(a => !gone.Contains(a.Id) && a != castle), $"mutiny: map {map}: the new settlement makes something of its own");
        }
    }
    private static Skirmish MutinyBattle(int map, int player, bool old)
    {
        var scenario = GameData.Read<ScenarioData>(MapAssets.Dir(map) + "/scenario.json"); var rules = SkirmishMain.CampaignRules(scenario, player); rules.OldMutiny = old;
        var battle = new Skirmish(GameData.Read<MapData>(MapAssets.Dir(map) + "/map.json"), scenario, GameData.Read<TemplatesData>("res://assets/imported/templates.json"), rules) { ImprovedAi = false, LocalVictory = false };
        battle.FrameBudgetMs = 0; battle.SearchTimeLimitMs = 0; battle.SeedForTest(0, 0); typeof(Skirmish).GetField("_aiRandom3", BindingFlags.NonPublic | BindingFlags.Instance)!.SetValue(battle, (byte)0);
        return battle;
    }
}
