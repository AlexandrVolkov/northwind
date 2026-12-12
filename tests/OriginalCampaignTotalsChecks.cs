using System.Buffers.Binary;
using System.Security.Cryptography;
using System.Text.Json;
using Northwind;

public partial class TestRunner
{
    private void OriginalCampaignTotalsChecks()
    {
        using var fixture = GameData.Read<JsonDocument>("res://tests/fixtures/campaign-totals.json");
        uint[] populations = [0, 1999, 2000, 2001, uint.MaxValue];
        for (int group = 0; group < 3; group++)
        {
            using var hash = IncrementalHash.CreateHash(HashAlgorithmName.SHA256);
            for (int i = 0; i < 300; i++)
            {
                int armies = group switch { 0 => 7, 1 => 16, _ => i%17 };
                var regions = new byte[12*0x841];
                for (int area = 0; area < 12; area++)
                {
                    int start = area*0x841;
                    regions[start] = (byte)((i+area)%5 == 0 ? 2 : 3);
                    for (int slot = 0; slot < armies; slot++)
                    {
                        int at = start+1+slot*0x84;
                        regions[at] = (byte)slot;
                        int value = i*413+area*53+slot*17;
                        for (int j = 0; j < armies; j++) regions[at+1+j] = (byte)((value+j)%6);
                        BinaryPrimitives.WriteUInt32LittleEndian(regions.AsSpan(at+0x17), populations[value%5]);
                        for (int k = 0; k < 22; k++) regions[at+0x5a+k] = (byte)(value+37*k);
                    }
                }
                var mark = new byte[0x58];
                mark.AsSpan().Fill(0xaa);
                mark.AsSpan(0x44).Fill(0xbb);
                OriginalCampaignTotals.Populate(mark, regions, armies, i%Math.Max(1, armies));
                hash.AppendData(mark);
            }
            Check(Convert.ToHexStringLower(hash.GetHashAndReset()) ==
                fixture.RootElement.GetProperty("hashes")[group].GetString(),
                $"1A38B summary group {group} matches 300 full region passes");
        }
    }
}
