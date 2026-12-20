using System.Buffers.Binary;
using System.Security.Cryptography;
using System.Text.Json;
using Northwind;

public partial class TestRunner
{
    private void SaveLoadChecks()
    {
        ScenarioObjectChecks();
        ScenarioSettlementChecks();
        ScenarioTerrainChecks();
        ScenarioResourceChecks();
        ScenarioPlaneChecks();
        ScenarioAmbientChecks();
        ScenarioReadOverlapChecks();
        ScenarioInitializeChecks();
        ScenarioObjectInitializeChecks();
        ScenarioFullLoadChecks();
        ScenarioReadMapChecks();
        ScenarioEpisodeChecks();
        ScenarioCampaignReadChecks();
        ScenarioCampaignRoundTripChecks();
        using var doc = GameData.Read<JsonDocument>("res://tests/fixtures/save-load.json");
        int i = 0;
        foreach (var row in doc.RootElement.EnumerateArray())
        {
            var ds = new byte[0x500000];
            var log = new List<byte>();
            var dos = new TransferDosReplay(log);
            var world = new StateReadStubs(log, [false]);
            int width = 1+i%12, armies = 1+i%2;
            StateFill(ds, width, width, armies, armies, 1+i%8, 0x101, new Lcg((uint)(101+i)));
            ds[0x1972] = (byte)(i%8);
            new OriginalStateWriter(ds, dos, world).Write();
            ds.AsSpan(0x400000).Fill(0xa5);
            void Move(int at)
            {
                var p = ds.AsSpan(at, 4);
                BinaryPrimitives.WriteInt32LittleEndian(p, BinaryPrimitives.ReadInt32LittleEndian(p) + 0x50000);
            }
            foreach (int at in new[] {0x696, 0x18da, 0x18ee, 0x18ce, 0x6aa, 0x6b6, 0x6b2, 0x6ba}) Move(at);
            for (int k = 0; k < armies; k++)
            {
                Move(0x6ca + k*0x56);
                Move(0x6ca + k*0x56 + 0x51);
            }
            var loaded = OriginalSaveLoad.Read(ds, dos, world) ?? throw new InvalidDataException($"FC63 {i}");
            Check(loaded.Blocks.Count == row.GetArrayLength() && loaded.ExtraCursor == StateExtra + 0x50000 + 0x7fdf,
                $"FC63 destinations {i}");
            int j = 0;
            foreach (var block in loaded.Blocks)
                Check(Convert.ToHexStringLower(SHA256.HashData(block.Bytes.Span)) == row[j++].GetString(),
                    $"FC63 {i} {block.Name}");
            i++;
        }
        Check(i == 24, "FC63 relocation case count");
    }
}
