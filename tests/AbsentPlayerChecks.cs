using Godot;
using Northwind;
using System.Buffers.Binary;
using System.Text.Json;

/// <summary>C131: the settlement of the player while he is on other maps (10E19: 1E740(player, 1), 11087(800h), 1E6C2) in the world of the port against the native worlds of C125 (docs/c125-absent-world.md).</summary>
public partial class TestRunner
{
    private sealed record AbsentOrder(int Step, uint Id, byte Order, int X, int Y, uint Target);
    private sealed record AbsentRun(Skirmish Battle, List<(int Step, byte Template, int X, int Y)> Built, List<AbsentOrder> Orders, uint[] Down, List<string> Marks);

    /// <summary>The world of a row of the fixture in the port: the map of the campaign for its hero without the leader (and the castle), 800h steps of 11087. <paramref name="random"/>: the random indices of the original at the start of
    /// each turn of the settlement (tools/make_absent_player_random.py), because the port draws in another order in some scripts of the objects (docs/start-phantom.md).</summary>
    private static AbsentRun RunAbsent(int map, int player, bool castle, bool ai, string? random = null, bool old = false, bool improved = false)
    {
        string dir = map == 1 ? "res://assets/imported" : $"res://assets/imported/maps/{map:00}"; var scenario = GameData.Read<ScenarioData>(dir + "/scenario.json");
        var rules = SkirmishMain.CampaignRules(scenario, player); rules.OldAbsence = old;
        var battle = new Skirmish(GameData.Read<MapData>(dir + "/map.json"), scenario, GameData.Read<TemplatesData>("res://assets/imported/templates.json"), rules) { ImprovedAi = improved };
        SkirmishMain.StartTweaks(battle);
        foreach (var gone in battle.Actors.Where(a => a.Team == 0 && (a.Hero || !castle && a.Source.TemplateName == "Замок")).ToArray()) battle.LeaveWorldForTest(gone);
        if (random != null) battle.LedRandomForTest = new(Convert.FromHexString(random).Chunk(3).Select(b => (b[0], b[1], b[2])));
        if (ai) battle.BeginAbsence((byte)player, 1);
        var built = new List<(int, byte, int, int)>(); var orders = new List<AbsentOrder>(); var down = new uint[4]; var marks = new List<string>();
        var known = battle.Actors.Select(a => a.Id).ToHashSet(); var last = new Dictionary<uint, byte>(); var purse = battle.Resources;
        battle.ArrivalSteps(0x800, n =>
        {
            foreach (var a in battle.Actors.Where(a => a.Record[3] == player))
            {
                if (known.Add(a.Id)) built.Add((n + 1, (byte)a.Source.TemplateIndex, (int)a.Position.X, (int)a.Position.Y));
                byte s = a.Record[0x14]; if ((s & 0x40) != 0 && s != last.GetValueOrDefault(a.Id)) orders.Add(new(n + 1, a.Id, s, a.Record[0x22], a.Record[0x23], BinaryPrimitives.ReadUInt32LittleEndian(a.Record.AsSpan(0x1c))));
                last[a.Id] = s;
            }
            if ((n + 1) % 128 == 0) marks.Add(AbsentMark(battle.Actors.Where(a => a.Record[3] == player && (sbyte)a.Record[0x19] > 0).Select(a => (a.Source.TemplateIndex, (uint)a.Position.X, (uint)a.Position.Y, a.Record[0x14]))));
            var now = battle.Resources; void Less(int k, uint was, uint left) { if (left < was) down[k] += was - left; }
            Less(0, purse.First, now.First); Less(1, purse.Second, now.Second); Less(2, purse.Third, now.Third); Less(3, purse.Fourth, now.Fourth); purse = now;
        });
        return new(battle, built, orders, down, marks);
    }
    /// <summary>The living objects of a settlement (a dead one leaves the chain of the original later than the list of the port).</summary>
    private static string AbsentMark(IEnumerable<(int Template, uint X, uint Y, byte State)> objects) => string.Join(" ", objects.Select(o => $"{o.Template}:{o.X},{o.Y}/{o.State:x2}").Order(StringComparer.Ordinal));

    private void AbsentPlayerChecks()
    {
        using var fixture = GameData.Read<JsonDocument>("res://tests/fixtures/absent-player-world.json"); using var turns = GameData.Read<JsonDocument>("res://tests/fixtures/absent-player-random.json");
        int buildings = 0, matched = 0, places = 0;
        foreach (var row in fixture.RootElement.GetProperty("rows").EnumerateArray())
        {
            var c = row.GetProperty("case"); int map = c.GetProperty("map").GetInt32(), player = c.GetProperty("player").GetInt32(); bool castle = !c.GetProperty("remove_castle").GetBoolean(), ai = c.GetProperty("temporary_ai").GetBoolean();
            string name = $"C131 map {map}, {(castle ? "with" : "without")} the castle, {(ai ? "character 1" : "nobody")}";
            var random = turns.RootElement.GetProperty("rows").EnumerateArray().Where(r => ai && r.GetProperty("case").GetRawText() == c.GetRawText()).Select(r => r.GetProperty("random").GetString()).FirstOrDefault();
            Check(ai == (random != null), $"{name}: the random indices of the turns are recorded");
            var run = RunAbsent(map, player, castle, ai, random); var b = run.Battle;
            Check(b.PlayerLed == ai && b.ParticipantRecord(player)[0x16] == (ai ? 1 : 0), $"{name}: the character of the player");
            var made = row.GetProperty("allocations").EnumerateArray().Select(a => (a.GetProperty("step").GetInt32(), a.GetProperty("template").GetByte(), a.GetProperty("x").GetInt32(), a.GetProperty("y").GetInt32())).ToList();
            Check(run.Built.SequenceEqual(made), $"{name}: the objects made, their steps and places: {string.Join(" ", run.Built)} instead of {string.Join(" ", made)}"); buildings += made.Count;
            var spent = row.GetProperty("resource_decreases").EnumerateArray().Select(v => v.GetUInt32()).ToArray();
            Check(run.Down.SequenceEqual(spent), $"{name}: spent {string.Join("/", run.Down)} instead of {string.Join("/", spent)}");
            // On the map 7 without a castle the militia fights an animal from the step 768 on; the blows draw in the order of the port, so the fight ends otherwise and the comparison stops before it.
            int end = map == 7 && !castle ? 768 : 0x800;
            var native = row.GetProperty("orders").EnumerateArray().Where(o => o.GetProperty("step").GetInt32() <= end).Select(o => new AbsentOrder(o.GetProperty("step").GetInt32(), o.GetProperty("reference").GetUInt32(), o.GetProperty("after").GetByte(),
                o.GetProperty("point")[0].GetInt32(), o.GetProperty("point")[1].GetInt32(), o.GetProperty("target").GetUInt32())).ToList();
            foreach (var o in native) Check(run.Orders.Contains(o), $"{name}: the order {o}"); matched += native.Count;
            // The fixture has the orders of the writers 1E53A..23DC1 alone: the squad's march in formation at the steps 65..130 is seen by the places below.
            Check(run.Orders.Where(o => o.Step <= end && !native.Contains(o)).All(o => ai && o.Order == 0x48 && o.Step <= 130), $"{name}: no order the original does not give: {string.Join(" ", run.Orders)}");
            if (!ai) continue;   // the wandering of the units of nobody follows the draws of the port
            foreach (var (point, mine) in row.GetProperty("checkpoints").EnumerateArray().Zip(run.Marks))
            {
                if (point.GetProperty("time").GetInt32() > end) break;
                var theirs = AbsentMark(point.GetProperty("objects").EnumerateArray().Where(o => o.GetProperty("health").GetInt32() is > 0 and < 0x80).Select(o => ((int)o.GetProperty("template").GetByte(), o.GetProperty("x").GetUInt32(), o.GetProperty("y").GetUInt32(), Convert.FromHexString(o.GetProperty("raw").GetString()!)[0x14])));
                Check(mine == theirs, $"{name}: the settlement at the step {point.GetProperty("time")}: {mine} instead of {theirs}"); places++;
            }
            var squads = b.AiBlock(player).Slice(OriginalAiSquads.List, 1 + b.AiBlock(player)[OriginalAiSquads.List] * OriginalAiSquads.Size).ToArray(); var before = b.AiBlock(player).ToArray();
            b.EndAbsence(); var after = b.AiBlock(player).ToArray(); var restored = Convert.FromHexString(row.GetProperty("restored").GetProperty("ai").GetString()!);
            Check(!b.PlayerLed && b.ParticipantRecord(player)[0x16] == 0 && after.AsSpan(5, 0x53).SequenceEqual(restored.AsSpan(5, 0x53)), $"{name}: 1E6C2 gives the character 0 back");
            Check(new[] { 0x1ab, 0x34f, 0x4f3, 0x697, 0x83b }.All(list => Enumerable.Range(0, 20).All(k => after[list + k * 0x15] == 0xff && restored[list + k * 0x15] == 0xff)), $"{name}: 1E6C2 empties the plans");
            Check(after.AsSpan(OriginalAiSquads.List, squads.Length).SequenceEqual(squads) && after.AsSpan(1, 4).SequenceEqual(before.AsSpan(1, 4)), $"{name}: 1E6C2 leaves the squads and the counter");
            b.ArrivalSteps(256); Check(b.ParticipantRecord(player)[0x16] == 0, $"{name}: the world goes on after the return");
        }
        Check(buildings == 3 && matched == 13 - 1 && places == 6 * 16 + 6, $"C131: compared {buildings} buildings, {matched} orders, {places} views of the settlements");

        var kept = RunAbsent(9, 2, true, true, old: true);
        Check(!kept.Battle.PlayerLed && kept.Built.Count == 0 && kept.Orders.Count == 0 && kept.Down.All(v => v == 0), "a journal before the version 20: nobody leads the settlement");
        var better = RunAbsent(9, 2, true, true, improved: true); Check(better.Battle.PlayerLed && better.Built.Count > 0, "with the improved AI of the settings the settlement builds too");
        byte[] saved = SkirmishSave.Inflate(SkirmishSave.Pack(SkirmishSave.Capture(better.Battle, "absent")));
        bool Old(int version) { BinaryPrimitives.WriteInt32LittleEndian(saved, version); return JsonSerializer.Deserialize<SkirmishRules>(SkirmishSave.Unpack(SkirmishSave.Deflate(saved)).RulesJson)!.OldAbsence; }
        Check(Old(19) && !Old(20), "a save of the version 19 keeps the old absence, one of the version 20 has the new one");
    }
}
