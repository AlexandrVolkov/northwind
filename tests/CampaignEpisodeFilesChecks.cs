using System;
using System.Security.Cryptography;
using System.Text.Json;
using Northwind;

public partial class TestRunner
{
    private void CampaignEpisodeFilesChecks()
    {
        using var reference = GameData.Read<JsonDocument>("res://tests/fixtures/episode-files.json");
        var game = CampaignEpisode.Load();
        foreach (var file in reference.RootElement.GetProperty("episodes").EnumerateObject())
        {
            var episode = CampaignEpisode.Load(file.Name);
            var ds = new byte[0x2000];
            Array.Fill(ds, (byte)0xa5);
            episode.CopyTo(ds);
            using var hash = IncrementalHash.CreateHash(HashAlgorithmName.SHA256);
            hash.AppendData(ds, 0x1cc5, 512);
            hash.AppendData(new byte[] { (byte)episode.Count, episode.Raw[4] });
            hash.AppendData(episode.Raw, 0x166 + episode.Count, episode.Raw[4]);
            for (int y = 0; y < episode.Rows; y++)
                for (int x = 0; x < episode.Columns; x++)
                    hash.AppendData(new byte[] { (byte)x, (byte)y, (byte)episode.MapAt(x, y) });
            Check(Convert.ToHexStringLower(hash.GetHashAndReset()) == file.Value.GetString(),
                $"3396 and 3321 episode load and map selection {file.Name}");
        }
        var first = CampaignEpisode.Load("demo.epi");
        var second = CampaignEpisode.Load("DEMO2.EPI");
        Check(first.Count == 2 && first.MapAt(0, 0) == 21 && first.MapAt(0, 1) == 22 &&
            first.MapAt(0, 2) == 0 && first.MapAt(2, 2) == 0, "Demo grid and off-grid hero starts");
        Check(second.Count == 1 && second.PlaceOf(22) is (0, 0) && second.PlaceOf(21) == null,
            "Second demo has only map 22");
        Check(ReferenceEquals(game, CampaignEpisode.Load()) && game.Count == 12 &&
            game.PlaceOf(10) is (3, 0) && game.MapAt(3, 1) == 10 && game.MapAt(3, 2) == 10,
            "Demo selection preserves all three campaign locations for map 10");
    }
}
