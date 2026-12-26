using System;
using System.Buffers.Binary;
using System.Linq;
using Godot;
using Northwind;

/// <summary>The tax and the wages of the player (21E99..21F0A, docs/tax.md) in the battle on the map 1.</summary>
public partial class TestRunner
{
    private static Skirmish TaxBattle(bool old = false)
    {
        var scenario = GameData.Read<ScenarioData>(MapAssets.Dir(1) + "/scenario.json"); var rules = SkirmishMain.CampaignRules(scenario, 0); rules.OldTaxes = old;
        return new Skirmish(GameData.Read<MapData>(MapAssets.Dir(1) + "/map.json"), scenario, GameData.Read<TemplatesData>("res://assets/imported/templates.json"), rules) { ImprovedAi = false, LocalVictory = false };
    }
    private void TaxChecks()
    {
        static uint U32(byte[] b, int at) => BinaryPrimitives.ReadUInt32LittleEndian(b.AsSpan(at));
        foreach (var (name, old, people, gold, soldiers) in new[] { ("a full purse", false, 10u, 1000u, 3u), ("many people", false, 200u, 0u, 5u), ("a purse too small for a few", false, 1u, 5u, 10u), ("a purse too small for many", false, 1u, 5u, 40u), ("the old rule", true, 10u, 1000u, 3u) })
        {
            using var battle = TaxBattle(old); byte me = (byte)battle.Rules.PlayerSlot; var ai = battle.AiBlockForTest(me);
            Check(U32(ai, 1) == me && (ai[0x19ff] & 1) == 0, $"tax: the counter of the player starts at his number, his economy is closed ({U32(ai, 1)}, {ai[0x19ff]})");
            battle.Advance(1 / battle.Rules.TicksPerSecond);
            BinaryPrimitives.WriteUInt32LittleEndian(ai.AsSpan(1), 0x2000 - 0xd - 2);   // the second step of the next update; no census (every 32 steps) before it
            battle.SetResources(new(100, 100, gold, people)); BinaryPrimitives.WriteUInt32LittleEndian(ai.AsSpan(0x19ed), soldiers); BinaryPrimitives.WriteUInt32LittleEndian(ai.AsSpan(0x73), 0);
            battle.Advance(1 / battle.Rules.TicksPerSecond);
            uint pay = 16 * soldiers, full = gold + 8 * people; bool poor = full < pay;
            var expected = old ? (100u, 100u, gold) : (100 + 2 * people, 100 + 2 * people, poor ? 0 : full - pay); var now = battle.Resources;
            int told = Enumerable.Range(0, 8).Count(s => battle.Diplomacy.Queue[me, s].Type == 9);
            Check((now.First, now.Second, now.Third) == expected, $"tax: {name}: {now} for {expected}");
            Check(told == (old ? 0 : 1) && U32(ai, 0x73) == (!old && poor && soldiers > 30 ? 0x2711u : 0u), $"tax: {name}: {told} messages, the discontent {U32(ai, 0x73)}");
            if (old) continue;
            var window = OriginalMessageWindow.Load(); window.Reset(me, 16, 0); battle.FillMessageWindow(window);
            Check(window.Participants[me][0x34..(0x34 + 8 * 14)].Chunk(14).Any(m => m[0] == 9), $"tax: {name}: the window of the messages has it");
        }
        // Untouched: the first tax comes at the step 8192 - 13 - number, the next one 8192 steps later.
        using var natural = TaxBattle(); byte player = (byte)natural.Rules.PlayerSlot; var block = natural.AiBlockForTest(player); var at = new System.Collections.Generic.List<uint>(); uint gone = 0;
        for (int k = 0; k < 4100 && natural.Outcome == ""; k++)
        {
            natural.Advance(1 / natural.Rules.TicksPerSecond);
            uint turn = U32(block, 1); if (at.Count == 0 && Enumerable.Range(0, 8).Any(s => natural.Diplomacy.Queue[player, s].Type == 9)) { at.Add(turn); gone = (uint)k + 1; }
        }
        Check(at.Count == 1 && at[0] is 0x1ff3 or 0x1ff4, $"tax: the first tax comes by itself at the turn {string.Join(",", at)}, the update {gone}, {gone / natural.Rules.TicksPerSecond:0} s; {natural.Outcome}");
        GD.Print($"tax: the first tax at the update {gone}, {gone / natural.Rules.TicksPerSecond:0} s");
    }
}
