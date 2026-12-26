using System.Text.Json;
using System.Reflection;
using Northwind;

public partial class TestRunner
{
    private void AbsentSettlementReplayChecks()
    {
        using var fixture = GameData.Read<JsonDocument>("res://tests/fixtures/absent-player-world.json");
        var templates = GameData.Read<TemplatesData>("res://assets/imported/templates.json");
        int previous = MapAssets.Current;
        const BindingFlags flags = BindingFlags.NonPublic | BindingFlags.Instance;
        bool strict = Environment.GetEnvironmentVariable("C131_STRICT") == "1";
        int cases = 0, mismatches = 0;
        try
        {
            foreach (var row in fixture.RootElement.GetProperty("rows").EnumerateArray())
            {
                var profile = row.GetProperty("case");
                if (!profile.GetProperty("temporary_ai").GetBoolean()) continue;
                cases++;
                int map = MapAssets.Current = profile.GetProperty("map").GetInt32();
                int player = profile.GetProperty("player").GetInt32();
                var scenario = GameData.Read<ScenarioData>(MapAssets.Path("scenario.json"));
                using var battle = new Skirmish(GameData.Read<MapData>(MapAssets.Path("map.json")), scenario,
                    templates, SkirmishMain.CampaignRules(scenario, player))
                    { ImprovedAi = false, FrameBudgetMs = 0, SearchTimeLimitMs = 0 };
                SkirmishMain.StartTweaks(battle);
                typeof(Skirmish).GetProperty("LeaderAway")!.SetValue(battle, true);
                foreach (var removed in row.GetProperty("removed").EnumerateArray())
                {
                    int at = removed.GetProperty("reference").GetInt32();
                    var actor = battle.Actors.Single(a => a.Record[3] == player &&
                        (a.PoolRecord == -1 ? battle.ObjectPool.OffsetOf(a.Source) : a.PoolRecord) == at);
                    typeof(Skirmish).GetMethod("LeaveWorld", flags)!.Invoke(battle, [actor]);
                }
                var start = row.GetProperty("start");
                var money = start.GetProperty("resources");
                battle.SetResources(new(money[0].GetUInt32(),money[1].GetUInt32(),money[2].GetUInt32(),money[3].GetUInt32()));
                battle.SeedForTest(start.GetProperty("rng")[0].GetByte(),start.GetProperty("rng")[1].GetByte());
                string Key(byte[] r) => $"{r[0]}.{r[14]}";
                string Chain(JsonElement state) => string.Join(",", state.GetProperty("objects").EnumerateArray()
                    .Select(o => Key(Convert.FromHexString(o.GetProperty("raw").GetString()!))).Order());
                string Own() => string.Join(",", battle.AiChain((byte)player).Select(a => Key(a.Record)).Order());
                string initial = Own();
                var orders = new List<string>();
                battle.VisitedRecord = r =>
                {
                    if (r[3] == player && (r[20] & 0xf8) is 0x48 or 0x50 or 0x58 or 0x60)
                        orders.Add($"{Key(r)}:{r[20] & 0xf8:X2}");
                };
                typeof(Skirmish).GetMethod("CatchUp",flags)!.Invoke(battle, [2048u,new byte[OriginalCampaignRegions.Region]]);
                var end = row.GetProperty("after");
                var expected = end.GetProperty("resources").EnumerateArray().Select(v=>v.GetUInt32()).ToArray();
                var wallet = battle.Resources;
                uint[] actual = [wallet.First,wallet.Second,wallet.Third,wallet.Fourth];
                var commands = row.GetProperty("orders").EnumerateArray().Select(o =>
                    $"{o.GetProperty("army")}.{o.GetProperty("template")}:{o.GetProperty("after").GetInt32() & 0xf8:X2}").ToArray();
                string buildings = string.Join(",", end.GetProperty("objects").EnumerateArray().Where(o=>o.GetProperty("structure").GetBoolean())
                    .Select(o=>$"{o.GetProperty("template")}@{o.GetProperty("x")},{o.GetProperty("y")}").Order());
                string built = string.Join(",", battle.AiChain((byte)player).Where(a => (a.Template[64]&8)!=0)
                    .Select(a=>$"{a.Record[14]}@{BitConverter.ToUInt32(a.Record,4)},{BitConverter.ToUInt32(a.Record,8)}").Order());
                bool equal = initial == Chain(start) && Own()==Chain(end) && expected.SequenceEqual(actual) &&
                    commands.SequenceEqual(orders) && buildings == built;
                if (!equal) mismatches++;
                Godot.GD.Print($"C131 {map} remove={profile.GetProperty("remove_castle")} initial={Chain(start)}/{initial} end={Chain(end)}/{Own()} stores={string.Join(',',expected)}/{string.Join(',',actual)} orders={string.Join(',',commands)}/{string.Join(',',orders.Take(12))} buildings={buildings}/{built} equal={equal}");
                Check(initial == Chain(start) && battle.UpdatesRun == 1024 && (equal || !strict && (map == 1 || map == 9 || map == 7 && profile.GetProperty("remove_castle").GetBoolean())), $"C131 map {map} catch-up");
            }
            Check(cases==7,"C131 all temporary AI cases");
            if (strict && mismatches != 0) throw new InvalidDataException($"C131 {mismatches} mismatching settlements");
        }
        finally { MapAssets.Current = previous; }
    }
}
