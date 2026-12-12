using System.Security.Cryptography;
using System.Text.Json;
using Northwind;

public partial class TestRunner
{
    private void OriginalCampaignMarksChecks()
    {
        using var fixture = GameData.Read<JsonDocument>("res://tests/fixtures/campaign-marks.json");
        var root = fixture.RootElement;
        const int size = OriginalCampaignMarks.Size;
        var list = new byte[1 + 256 * size];
        var summary = new byte[size];
        var army = new byte[0x108];
        int[] counts = [0, 1, 7, 255];
        foreach (uint entry in new uint[] { 0x1a553, 0x1a60a, 0x1a69b })
        {
            using var digest = IncrementalHash.CreateHash(HashAlgorithmName.SHA256);
            for (uint i = 0; i < root.GetProperty("count").GetInt32(); i++)
            {
                uint seed = entry + i;
                for (int j = 0; j < army.Length; j++)
                {
                    seed = unchecked(1664525 * seed + 1013904223);
                    army[j] = (byte)(seed >> 24);
                }
                byte player = (byte)(army[0] ^ (i % 2 == 0 ? 1 : 0));
                uint dx = i % 129, dy = i * 13 % 257;
                list[0] = (byte)counts[i % 4];
                var dest = list.AsSpan(1 + size * list[0], size);
                dest.Fill(0xa5);
                Array.Fill(summary, (byte)0x5a);
                switch (entry)
                {
                    case 0x1a553: OriginalCampaignMarks.AddFlag(list, army, 0x60000, player, dx, dy); break;
                    case 0x1a60a: OriginalCampaignMarks.AddLeader(list, summary, army, 0x60000, player, dx, dy); break;
                    case 0x1a69b: OriginalCampaignMarks.AddLink(list, army, army.AsSpan(0x84), dx, dy); break;
                }
                digest.AppendData(list.AsSpan(0, 1));
                digest.AppendData(dest);
                digest.AppendData(summary);
            }
            Check(Convert.ToHexStringLower(digest.GetHashAndReset()) == root.GetProperty("hashes").GetProperty(entry.ToString("X")).GetString(),
                $"Campaign mark {entry:X} matches the original list count, new record and player summary");
        }
    }
}
