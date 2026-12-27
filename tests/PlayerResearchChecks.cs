using System.Buffers.Binary;
using System.Text.Json;
using Northwind;

public partial class TestRunner
{
    private void ComparePlayerLab(Skirmish battle, int owner, int tick, JsonElement expected)
    {
        string tree = BuildEventsTree(battle, owner);
        Check(tree == expected[0].GetString(), $"C144 tree tick={tick}: {tree} vs {expected[0]}");
        string inventory = Convert.ToHexStringLower(battle.Inventory.AsSpan(0, 20));
        Check(inventory == expected[1].GetString(), $"C144 inventory tick={tick}: {inventory} vs {expected[1]}");
        var lab = battle.Actors.Where(a => a.Record[3] == owner && a.Index02 == 12 && a.PoolRecord >= 0)
            .MinBy(a => a.PoolRecord);
        string state = lab == null ? "" : $"{lab.Record[0x15]:x2}" + Convert.ToHexStringLower(lab.Record.AsSpan(0x22, 7));
        Check(state == expected[2].GetString(), $"C144 lab tick={tick}: {state} vs {expected[2]}");
    }

    private void PlayerResearchChecks()
    {
        using var fixture = GameData.Read<JsonDocument>("res://tests/fixtures/player-research.json");
        var root = fixture.RootElement;
        var army = GameData.Read<OriginalTechData>("res://data/original_tech.json").Armies[2];
        var events = root.GetProperty("events");
        var cases = root.GetProperty("cases");
        Check(cases.GetArrayLength() == 33, "C144 research cases");
        foreach (var row in cases.EnumerateArray())
        {
            var tree = army.Build();
            int mask = row.GetProperty("mask").GetInt32();
            for (int bit = 0; bit < events.GetArrayLength(); bit++)
                if ((mask & (1 << bit)) != 0)
                    OriginalTechRules.Complete(tree, events[bit][0].GetByte(), events[bit][1].GetByte());
            var order = row.GetProperty("order");
            var states = row.GetProperty("states");
            for (int step = 0; step <= order.GetArrayLength(); step++)
            {
                var options = OriginalTechRules.Researchable(tree).Select(at =>
                    (tree[at + 1], BinaryPrimitives.ReadUInt32LittleEndian(tree.AsSpan(at + 7))));
                Check(options.SequenceEqual(states[step].EnumerateArray().Select(v => (v[0].GetByte(), v[1].GetUInt32()))),
                    $"C144 A716 mask={mask} order={order} step={step}");
                if (step < order.GetArrayLength())
                    OriginalTechRules.Complete(tree, 0, order[step].GetByte());
            }
        }
        var inventory = new byte[20];
        var rules = new OriginalInventory().NewRules();
        var items = root.GetProperty("items").EnumerateArray().ToDictionary(i => i.GetProperty("code").GetByte());
        var table = GameData.Read<OriginalItemData>("res://data/original_items.json").Items;
        for (byte code = 1; code < 36; code++)
        {
            inventory[0] = code;
            var result = OriginalInventory.Select(rules, code, 0, inventory, 0, 0, 0);
            if (items.TryGetValue(code, out var item))
                Check(result.Mode == 11 + item.GetProperty("mode").GetInt32() && result.Use == null &&
                    table[code].Handler == item.GetProperty("handler").GetString(), $"C144 targeted item {code}");
            else Check(result.Mode == 11, $"C144 unexpected targeting mode for {code}");
        }
    }
}
