using Northwind;
using System.Security.Cryptography;
using System.Text.Json;
using static System.Buffers.Binary.BinaryPrimitives;

public partial class TestRunner
{
    private void OriginalCampaignLeaderFramesChecks()
    {
        using var fixture = GameData.Read<JsonDocument>("res://tests/fixtures/campaign-leaders.json");
        using var manifest = GameData.Read<JsonDocument>("res://assets/imported/campaign/history_frames.json");
        Check(fixture.RootElement.GetProperty("history_sha256").GetString() ==
            manifest.RootElement.GetProperty("source_sha256").GetProperty("HISTORY.SPR").GetString(), "HISTORY.SPR profile");
        using var hash = IncrementalHash.CreateHash(HashAlgorithmName.SHA256);
        for (byte player = 0; player < 8; player++)
        for (byte army = 0; army < 8; army++)
        {
            byte[] list = new byte[1+OriginalCampaignMarks.Size], summary = new byte[OriginalCampaignMarks.Size];
            byte[] record = new byte[0x84];
            record[0] = army;
            record[0x20] = 32;
            record[0x21] = 64;
            record[0x22] = (byte)((player*3+army)%32);
            OriginalCampaignMarks.AddFlag(list, record, 0x78000, player, 0, 0);
            hash.AppendData(list, 17, 4);
            Array.Clear(list);
            OriginalCampaignMarks.AddLeader(list, summary, record, 0x78000, player, 0, 0);
            var mark = army == player ? summary.AsSpan() : list.AsSpan(1);
            hash.AppendData(list, 0, 1);
            hash.AppendData(mark.Slice(8, 12));
            uint sprite = ReadUInt32LittleEndian(mark[16..]);
            var column = OriginalCampaignLeaderFrames.LeaderColumn(sprite);
            hash.AppendData(new byte[] { column.HasValue ? (byte)1 : (byte)0 });
        }
        Check(Convert.ToHexStringLower(hash.GetHashAndReset()) == fixture.RootElement.GetProperty("sha256").GetString(),
            "64 player/army combinations through the original sprite blitter");
        for (uint i = 0; i < 9; i++)
            Check(OriginalCampaignLeaderFrames.Overlay(35+i) == ((int)i%3, (int)i/3), $"Map overlay {i}");
    }
}
