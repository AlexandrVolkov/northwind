using System.Security.Cryptography;
using System.Text.Json;
using Godot;
using Northwind;

public partial class TestRunner
{
    /// <summary>Replays tests/fixtures/campaign-widgets.json (tools/verify_campaign_widgets.py): LE:1 1B588, 1B5AD and 1B5D8.</summary>
    private void OriginalCampaignWidgetChecks()
    {
        using var reference = GameData.Read<JsonDocument>("res://tests/fixtures/campaign-widgets.json");
        var root = reference.RootElement;
        using var digest = IncrementalHash.CreateHash(HashAlgorithmName.SHA256);
        int count = 0, firstMismatch = -1, called = 0; var entries = new HashSet<string>();
        var m = new byte[0x10000]; uint codeBase = (uint)root.GetProperty("code_base").GetInt64();
        foreach (var c in root.GetProperty("cases").EnumerateArray())
        {
            Array.Clear(m); uint[] bases = [OriginalCampaignWidgets.First, OriginalCampaignWidgets.Second]; int t = 0;
            foreach (var table in c.GetProperty("tables").EnumerateArray())
            {
                uint at = bases[t++]; int n = 0;
                foreach (var r in table.EnumerateArray())
                {
                    BitConverter.GetBytes((uint)r.GetProperty("key").GetInt64()).CopyTo(m, at); m[at + 0x10] = (byte)r.GetProperty("state").GetInt32();
                    BitConverter.GetBytes(codeBase + (uint)r.GetProperty("handler").GetInt32()).CopyTo(m, at + 0x11); at += OriginalCampaignWidgets.Record; n++;
                }
                BitConverter.GetBytes(0xffffffffu).CopyTo(m, at);
            }
            m[0xb50f] = (byte)c.GetProperty("flag").GetInt32(); uint eax = 0x22222222; var log = new List<byte>(); string entry = c.GetProperty("entry").GetString()!; entries.Add(entry);
            void Handler(uint target, uint edi)
            {
                int k = (target - codeBase) switch { 0x1000 => 0, 0x1010 => 1, 0x1020 => 2, _ => -1 };
                log.Add((byte)k); log.Add((byte)eax); log.AddRange(BitConverter.GetBytes(edi)); called++;
            }
            switch (entry)
            {
                case "call2": OriginalCampaignWidgets.Call(m, 2, ref eax, Handler); break;
                case "call1": OriginalCampaignWidgets.Call(m, 1, ref eax, Handler); break;
                default: OriginalCampaignWidgets.MarkAll(m); break;
            }
            byte[] output = [.. BitConverter.GetBytes(eax), .. m.AsSpan(0xb1c4, 0x400), .. log];
            digest.AppendData(output);
            string hex = Convert.ToHexStringLower(SHA256.HashData(output))[..10];
            if (System.Environment.GetEnvironmentVariable("DEBUG_CASE") == count.ToString()) GD.Print("CSHARP " + Convert.ToHexStringLower(output));
            if (hex != c.GetProperty("sha256_prefix").GetString() && firstMismatch < 0) firstMismatch = count;
            count++;
        }
        GD.Print($"Widgets: first mismatch {firstMismatch}; {called} handler calls");
        var summary = root.GetProperty("results").GetProperty("widgets");
        Check(count == summary.GetProperty("case_count").GetInt32() && entries.Count == 3 && called > 100, $"Campaign widget tables reference coverage ({count} cases, {called} calls)");
        Check(Convert.ToHexStringLower(digest.GetHashAndReset()) == summary.GetProperty("sha256").GetString(), "Campaign widget tables LE:1 1B588/1B5AD/1B5D8 match original x86");
    }
}
