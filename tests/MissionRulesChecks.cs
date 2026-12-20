using Northwind;
using System.Text.Json;

public partial class TestRunner
{
    private void MissionRulesChecks()
    {
        LeaderFeedbackChecks();
        LeaderWrkChecks();
        LeaderDropChecks();
        LeaderGroundChecks();
        LeaderStepChecks();
        CorpseDecayChecks();
        CorpseCapacityChecks();
        RegionOutcomeChecks();
        using var episode = GameData.Read<JsonDocument>("res://data/campaign_missions.json");
        int count = episode.RootElement.GetProperty("episode").GetProperty("participants").GetInt32();
        var order = Enumerable.Range(0, count).Select(i => (byte)i).ToArray();
        using var doc = GameData.Read<JsonDocument>("res://tests/fixtures/mission-rules.json");
        foreach (var row in doc.RootElement.EnumerateArray())
        {
            var p = row[0];
            bool present = p[1].ValueKind != JsonValueKind.Null;
            var rules = new OriginalMissionRules(p[0].GetByte(), present, p[2].GetInt32(), p[3].GetByte(), p[6].GetUInt16());
            rules = rules.CheckLeader(present ? p[1].GetByte() : (byte)0, p[4].GetByte());
            static OriginalMissionRules Expected(JsonElement e) =>
                new(e[0].GetByte(), e[1].GetBoolean(), e[2].GetInt32(), e[3].GetByte(), e[4].GetUInt16());
            Check(rules == Expected(row[1]), $"44C0 {p}");
            Check(rules.TickTurn(p[5].GetByte() != 0, order, 777) == Expected(row[2]), $"9C6C {p}");
        }
    }
}
