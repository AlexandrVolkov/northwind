using System.Security.Cryptography;
using System.Text;
using System.Text.Json;
using Northwind;

public partial class TestRunner
{
    private void OriginalDiplomacyChecks()
    {
        using var reference = GameData.Read<JsonDocument>("res://tests/fixtures/diplomacy.json");
        var root = reference.RootElement;
        var data = GameData.Read<OriginalDiplomacyData>("res://data/original_diplomacy.json");
        Check(data.Types.Count == 153 && data.Reactions.Count == 288 && data.Types[3].Handler == OriginalDiplomacyRules.FirstContactHandler,
            "Diplomacy tables are bundled");
        using var digest = IncrementalHash.CreateHash(HashAlgorithmName.SHA256);
        // "send": EDD5 of a message. "react": EF3F itself with each of its four tables on the same states (a war declared inside the reaction to an alliance is deferred with its own table: with the table of the running
        // call, as it was until 23.12, the reactions could call each other for ever: the map 8 stopped with a stack overflow).
        foreach (string kind in new[] { "send", "react" })
        {
        int count = 0, number = -1;
        foreach (var c in root.GetProperty("cases").EnumerateArray())
        {
            number++;
            if (kind == "react" && c.GetProperty("sender").GetInt32() == c.GetProperty("other").GetInt32()) continue;
            int n = c.GetProperty("count").GetInt32();
            var state = new DiplomacyState(n) { Time = c.GetProperty("time").GetUInt32() };
            for (int p = 0; p < n; p++)
            {
                state.Hostile[p] = c.GetProperty("hostile")[p].GetUInt32();
                for (int q = 0; q < n; q++) state.Relations[p, q] = (byte)c.GetProperty("relations")[p][q].GetInt32();
                state.Dead[p] = c.GetProperty("dead")[p].GetInt32() != 0;
                state.Reputation[p] = c.GetProperty("reputation")[p].GetInt32();
                int slot = 0;
                foreach (var q in c.GetProperty("queued")[p].EnumerateArray())
                { state.Queue[p, slot].Type = (byte)q[0].GetInt32(); state.Queue[p, slot].Other = (byte)q[1].GetInt32(); slot++; }
            }
            var calls = new List<string>();
            var rules = new OriginalDiplomacyRules(data, 0x8ddb)
            { Unhandled = (handler, bx, record) => calls.Add($"[\"{handler:X}\", {bx}, \"{Convert.ToHexStringLower(record.Encode())}\"]") };
            byte other = (byte)c.GetProperty("other").GetInt32();
            bool sent = true;
            if (kind == "send") sent = rules.Send(state, (byte)c.GetProperty("type").GetInt32(), other, (byte)c.GetProperty("sender").GetInt32(), other, c.GetProperty("param").GetUInt32());
            else rules.React(state, (byte)c.GetProperty("sender").GetInt32(), other, 0x8ddbu + 72u * (uint)(number % 4));
            for (int p = 0; p < n; p++)
            {
                digest.AppendData(BitConverter.GetBytes(state.Hostile[p]));
                var relations = new byte[16]; for (int q = 0; q < 16; q++) relations[q] = state.Relations[p, q]; digest.AppendData(relations);
                for (int s = 0; s < 8; s++) digest.AppendData(state.Queue[p, s].Encode());
                digest.AppendData(BitConverter.GetBytes(state.Reputation[p]));
            }
            digest.AppendData(Encoding.UTF8.GetBytes(kind == "send" ? $"[{(sent ? 0 : 255)}, [{string.Join(", ", calls)}]]" : $"[{string.Join(", ", calls)}]")); count++;
        }
        var expected = root.GetProperty("results").GetProperty(kind);
        Check(count == expected.GetProperty("case_count").GetInt32(), $"Diplomacy reference coverage ({kind} {count})");
        Check(Convert.ToHexStringLower(digest.GetHashAndReset()) == expected.GetProperty("sha256").GetString(), $"Message kernel EDD5/F250/F000/EF3F matches original x86 ({kind})");
        }
    }
}
