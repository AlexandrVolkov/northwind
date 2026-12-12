using System.Buffers.Binary;
using System.Security.Cryptography;
using System.Text.Json;
using Northwind;

public partial class TestRunner
{
    private void OriginalCampaignSummaryChecks()
    {
        using var fixture = GameData.Read<JsonDocument>("res://tests/fixtures/campaign-summary.json");
        using var hash = IncrementalHash.CreateHash(HashAlgorithmName.SHA256);
        var display = new CampaignTrace(hash);
        byte[] mark = new byte[88];
        for (int i = 0; i < 300; i++)
        {
            for (int j = 0; j < mark.Length; j++) mark[j] = (byte)(i*29+j*53);
            BinaryPrimitives.WriteInt32LittleEndian(mark, i*71 % 640);
            BinaryPrimitives.WriteInt32LittleEndian(mark.AsSpan(4), i*43 % 480);
            BinaryPrimitives.WriteInt32LittleEndian(mark.AsSpan(28), 0x71000+i);
            OriginalCampaignSummary.Draw(mark, display);
            hash.AppendData(mark);
            display.Flush();
        }
        Check(Convert.ToHexStringLower(hash.GetHashAndReset()) == fixture.RootElement.GetProperty("sha256").GetString(),
            "1AE0C summary layout, counters and resources match 300 x86 traces");
    }
}
