using System;
using System.Buffers.Binary;
using System.Collections.Generic;
using System.Linq;
using System.Reflection;
using System.Text.Json;
using Godot;
using Northwind;

/// <summary>The turn of the AI of the hermits and the beasts (docs/hermit-turn.md): the orders of the garrison 209B0 on the objects of the map 4 as the original gives them (tools/verify_hermit_turn.py), and the walk of Мирон in the battle.</summary>
public partial class TestRunner
{
    private static Skirmish HermitBattle(bool old = false)
    {
        var scenario = GameData.Read<ScenarioData>(MapAssets.Dir(4) + "/scenario.json"); var rules = SkirmishMain.CampaignRules(scenario, 0); rules.OldLesserTurns = rules.OldTurnOrder = old;
        return new Skirmish(GameData.Read<MapData>(MapAssets.Dir(4) + "/map.json"), scenario, GameData.Read<TemplatesData>("res://assets/imported/templates.json"), rules) { ImprovedAi = false, LocalVictory = false };
    }
    private void HermitTurnChecks()
    {
        using var fixture = GameData.Read<JsonDocument>("res://tests/fixtures/hermit-turn.json"); var root = fixture.RootElement; const BindingFlags hidden = BindingFlags.NonPublic | BindingFlags.Instance;
        using (var battle = HermitBattle())
        {
            var catalog = (OriginalTerrainCatalog)typeof(Skirmish).GetField("_terrainCatalog", hidden)!.GetValue(battle)!; var third = typeof(Skirmish).GetField("_aiRandom3", hidden)!;
            bool Unit(SkirmishActor a) => (BinaryPrimitives.ReadUInt32LittleEndian(a.Parameters.AsSpan(0x40)) & 8) == 0;
            foreach (var entry in root.GetProperty("blocks").EnumerateArray())
            {
                byte slot = entry.GetProperty("slot").GetByte(); var ai = battle.AiBlockForTest(slot); var land = entry.GetProperty("land").EnumerateArray().Select(v => v.GetByte()).ToArray();
                Check(ai[0x19e4] == entry.GetProperty("garrison").GetByte() && ai.AsSpan(0x63, 4).SequenceEqual(land), $"hermit-turn: the block of the slot {slot}: +19E4 = {ai[0x19e4]}, the land {string.Join(",", ai[0x63..0x67])}");
                BinaryPrimitives.WriteUInt32LittleEndian(ai.AsSpan(0x5d), entry.GetProperty("weight").GetUInt32());
                var units = battle.Actors.Where(a => a.Record[3] == slot && Unit(a)).OrderBy(a => (int)typeof(Skirmish).GetMethod("PoolOrder", hidden)!.Invoke(battle, [a])!).ToArray(); var kept = units.Select(a => { a.Record[0x14] = 0; return (byte[])a.Record.Clone(); }).ToArray();
                int rows = 0, orders = 0; var wrong = new List<string>();
                foreach (var row in root.GetProperty("rows").EnumerateArray().Where(r => r[0].GetByte() == slot))
                {
                    for (int k = 0; k < units.Length; k++) kept[k].CopyTo(units[k].Record, 0);
                    if (row[2].GetInt32() == 1) units[0].Record[0x14] = 1;
                    BinaryPrimitives.WriteUInt32LittleEndian(ai.AsSpan(1), row[1].GetUInt32()); battle.SeedForTest(row[3].GetByte(), row[4].GetByte()); third.SetValue(battle, row[5].GetByte());
                    battle.LesserTurn(slot, ai);
                    string port = string.Join(" ", units.Where((a, k) => (a.Record[0x14] & 0x40) != 0).Select(a => $"{a.Record[0]}:{a.Record[0xe]}@{a.Cell.X},{a.Cell.Y}={a.Record[0x14]:X2}>{a.Record[0x22]},{a.Record[0x23]}").Order(StringComparer.Ordinal));
                    string native = string.Join(" ", row[6].EnumerateArray().Select(o => $"{o[1]}:{o[2]}@{o[3]},{o[4]}={o[5].GetByte():X2}>{o[6]},{o[7]}").Order(StringComparer.Ordinal));
                    string left = $"{catalog.RandomIndex},{catalog.SecondaryIndex},{third.GetValue(battle)}", expected = string.Join(",", row[7].EnumerateArray());
                    rows++; orders += row[6].GetArrayLength(); if (port != native || left != expected) wrong.Add($"{row}: {port} [{left}]");
                }
                Check(wrong.Count == 0 && orders >= 64, $"hermit-turn: the slot {slot}, {rows} turns, {orders} orders: {wrong.Count} differ; {string.Join("; ", wrong.Take(3))}");
                if (wrong.Count == 0) GD.Print($"hermit-turn: slot {slot}, {rows} turns, {orders} orders as in the original");
            }
        }
        // In the battle: Мирон has weight one and phantoms beside him, so his first order may come at the turn 1024 (about the update 506). By the old rule he never leaves his cell.
        int walked = 0;
        foreach (bool old in new[] { false, true })
            for (int seed = 0; seed < 4; seed++)
            {
                using var battle = HermitBattle(old); battle.SeedForTest((byte)(seed * 61 + 7), (byte)(seed * 43)); var miron = battle.Actors.Single(a => a.Source.TemplateFile == "ARMY__03.DAT" && a.Source.TemplateIndex == 16); var start = miron.Cell; int first = -1;
                for (int k = 0; k < 1100 && first < 0; k++) { battle.Advance(1 / battle.Rules.TicksPerSecond); if (miron.Cell != start) first = k; }
                if (old) Check(first < 0, $"hermit-turn: by the rule before the version 21 Мирон stands ({first})"); else if (first >= 0) { walked++; Check(first > 480, $"hermit-turn: Мирон leaves his cell not before the turn 1024 ({first})"); }
            }
        Check(walked > 0, $"hermit-turn: Мирон walks about his land ({walked} battles of 4)");
    }
}
