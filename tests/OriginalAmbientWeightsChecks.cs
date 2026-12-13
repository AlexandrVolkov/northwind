using System.Security.Cryptography;
using System.Text.Json;
using Northwind;

public partial class TestRunner
{
    private void OriginalAmbientWeightsChecks()
    {
        using var fixture = GameData.Read<JsonDocument>("res://tests/fixtures/ambient-weights.json");
        foreach (var group in fixture.RootElement.GetProperty("hashes").EnumerateObject())
        {
            int number = int.Parse(group.Name);
            MapData map;
            if (number == 0)
            {
                byte[] properties = new byte[16*8];
                uint[] cells = Enumerable.Repeat(15u, 128*128).ToArray();
                int n = 0;
                for (int bin = 0; bin < 16; bin++)
                {
                    properties[bin*8+1] = (byte)(bin<<4);
                    for (int j = 0; j < bin; j++, n++) cells[n/24*128+n%24] = (uint)bin;
                }
                map = new MapData { Width = 128, Height = 128, Cells = cells,
                    SegmentPropertiesHex = Convert.ToHexString(properties) };
            }
            else map = GameData.Read<MapData>(number == 1 ? "res://assets/imported/map.json" :
                $"res://assets/imported/maps/{number:D2}/map.json");
            using var hash = IncrementalHash.CreateHash(HashAlgorithmName.SHA256);
            var ambient = new OriginalAmbientWeights(map);
            for (int i = 0; i < 300; i++)
            {
                var (x, y) = i switch
                {
                    0 => (0, 0), 1 => (113, 113), 2 => (0, 113), 3 => (113, 0),
                    4 => (12, 5), _ => (i*23%114, i*37%114)
                };
                if (number == 0 && i%3 == 0) (x, y) = (12, 5);
                if (i%13 == 8) (x, y) = (ambient.CameraX, ambient.CameraY);
                ambient.Update(x, y, i%17 != 6, i%19 != 7);
                hash.AppendData(ambient.Weights);
                hash.AppendData(BitConverter.GetBytes(ambient.CameraX));
                hash.AppendData(BitConverter.GetBytes(ambient.CameraY));
            }
            Check(Convert.ToHexStringLower(hash.GetHashAndReset()) == group.Value.GetString(),
                $"1495C ambient weights on map {number} match 300 x86 calls");
        }
    }

    private void OriginalAmbientClassChecks()
    {
        using var fixture = GameData.Read<JsonDocument>("res://tests/fixtures/ambient-classes.json");
        foreach (var group in fixture.RootElement.GetProperty("hashes").EnumerateObject())
        {
            int number = int.Parse(group.Name);
            byte[] table;
            if (number == 0)
            {
                var list = new List<byte>();
                for (int a = 0; a < 256; a++) for (int b = 0; b < 256; b += 17) list.AddRange([(byte)a, (byte)b, (byte)(a ^ b), 1, 2, 3, 4, 5]);
                table = list.ToArray();
            }
            else table = Convert.FromHexString(GameData.Read<MapData>(number == 1 ? "res://assets/imported/map.json" : $"res://assets/imported/maps/{number:D2}/map.json").SegmentPropertiesHex);
            Check(Convert.ToHexStringLower(SHA256.HashData(OriginalAmbientWeights.Classify(table))) == group.Value.GetString(), $"14877 rewrites the ambient indices of SEG2 on map {number} like the x86 code");
        }
    }
}
