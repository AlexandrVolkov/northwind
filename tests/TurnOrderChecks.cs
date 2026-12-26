using System;
using System.Buffers.Binary;
using System.Collections.Generic;
using System.Linq;
using System.Reflection;
using System.Text.Json;
using Godot;
using Northwind;

/// <summary>The walk 1E7F7 over all the participants (docs/turn-order.md): D3E5, 1E7EA and 9BF9 of the maps 1..10 without the turns of the objects, against the machine code (tools/verify_turn_order.py).</summary>
public partial class TestRunner
{
    private void TurnOrderChecks()
    {
        const BindingFlags hidden = BindingFlags.NonPublic | BindingFlags.Instance;
        using var fixture = GameData.Read<JsonDocument>("res://tests/fixtures/turn-order.json"); int[] flags = fixture.RootElement.GetProperty("flags").EnumerateArray().Select(f => f.GetInt32()).ToArray();
        string only = System.Environment.GetEnvironmentVariable("TURN_MAP") ?? "";
        foreach (var row in fixture.RootElement.GetProperty("rows").EnumerateArray())
        {
            int map = row.GetProperty("map").GetInt32(), player = row.GetProperty("player").GetInt32(), count = row.GetProperty("count").GetInt32(); if (only != "" && only != map.ToString()) continue;
            foreach (bool old in new[] { false, true })
            {
                var scenario = GameData.Read<ScenarioData>(MapAssets.Dir(map) + "/scenario.json"); var rules = SkirmishMain.CampaignRules(scenario, player); rules.OldTurnOrder = old;
                using var battle = new Skirmish(GameData.Read<MapData>(MapAssets.Dir(map) + "/map.json"), scenario, GameData.Read<TemplatesData>("res://assets/imported/templates.json"), rules) { ImprovedAi = false, LocalVictory = false };
                battle.FrameBudgetMs = 0; battle.SearchTimeLimitMs = 0; battle.SeedForTest(0, 0); typeof(Skirmish).GetField("_aiRandom3", hidden)!.SetValue(battle, (byte)0);
                var population = typeof(Skirmish).GetMethod("PopulationStep", hidden)!; var wind = typeof(Skirmish).GetMethod("WindStep", hidden)!; var turn = typeof(Skirmish).GetMethod("TickAi", hidden)!; var clock = typeof(Skirmish).GetField("_globalTick", hidden)!;   // [19EA]: the mutiny 1188F asks for it (docs/mutiny.md)
                var port = new List<string>(); int now = 0;
                battle.TurnEnded = (slot, before) => { if (!before.SequenceEqual(battle.RandomIndices)) port.Add($"{now},{slot},{string.Join(",", battle.RandomIndices)}"); };
                var marks = row.GetProperty("marks").EnumerateArray().ToDictionary(m => m.GetProperty("step").GetInt32()); int last = marks.Keys.Max(); var wrong = new List<string>();
                for (now = 1; now <= last; now++)
                {
                    clock.SetValue(battle, Convert.ChangeType((now + 1) / 2 & 255, clock.FieldType)); population.Invoke(battle, [0]); turn.Invoke(battle, null); wind.Invoke(battle, null);
                    if (!marks.TryGetValue(now, out var mark)) continue;
                    var random = mark.GetProperty("random").EnumerateArray().Select(v => v.GetByte()).ToArray(); if (!random.SequenceEqual(battle.RandomIndices)) wrong.Add($"step {now}: random {string.Join(",", battle.RandomIndices)} instead of {string.Join(",", random)}");
                    int p = 0;
                    foreach (var slot in mark.GetProperty("slots").EnumerateArray())
                    {
                        if (battle.AiBlockForTest(p) is not { Length: > 0 } ai) { wrong.Add($"step {now}, participant {p}: no block"); p++; continue; }
                        var stores = p == player ? battle.Resources : battle.AiResources(p);
                        string mine = $"{BinaryPrimitives.ReadUInt32LittleEndian(ai.AsSpan(1))} [{string.Join(",", flags.Select(f => ai[f]))}] {BinaryPrimitives.ReadUInt32LittleEndian(ai.AsSpan(0x19f1))} [{stores.First},{stores.Second},{stores.Third},{stores.Fourth}]";
                        string theirs = $"{slot.GetProperty("turn")} {slot.GetProperty("flags").GetRawText()} {slot.GetProperty("strength")} {slot.GetProperty("stores").GetRawText()}";
                        if (mine != theirs) wrong.Add($"step {now}, participant {p}: {mine} instead of {theirs}");
                        var given = battle.Actors.Where(a => a.Record[3] == p && (BinaryPrimitives.ReadUInt32LittleEndian(a.Parameters.AsSpan(0x40)) & 8) == 0 && (a.Record[0x14] & 0x40) != 0)
                            .Select(a => $"[{a.Record[0]},{a.Record[0xe]},{a.Cell.X},{a.Cell.Y},{a.Record[0x14]},{a.Record[0x22]},{a.Record[0x23]}]").Order(StringComparer.Ordinal);
                        var asked = slot.GetProperty("orders").EnumerateArray().Select(o => o.GetRawText()).Order(StringComparer.Ordinal);
                        if (!given.SequenceEqual(asked)) wrong.Add($"step {now}, participant {p}: orders {string.Join(" ", given)} instead of {string.Join(" ", asked)}");
                        p++;
                    }
                }
                var native = row.GetProperty("turns").EnumerateArray().Select(t => string.Join(",", t.EnumerateArray())).ToList(); int same = native.Zip(port).TakeWhile(x => x.First == x.Second).Count();
                if (same < native.Count || port.Count != native.Count) wrong.Insert(0, $"{same} of {native.Count} turns that draw are the original's, then {port.ElementAtOrDefault(same)} instead of {native.ElementAtOrDefault(same)}");
                if (old) Check(wrong.Count > 0, $"turn-order: map {map}: the walk before the version 23 differs from the original");
                else { Check(wrong.Count == 0, $"turn-order: map {map}: {wrong.Count} differ; {string.Join("; ", wrong.Take(4))}"); if (wrong.Count == 0) GD.Print($"turn-order: map {map}, {last} steps, {native.Count} turns that draw as in the original"); }
            }
        }
    }
}
