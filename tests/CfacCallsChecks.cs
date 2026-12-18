using System.Security.Cryptography;
using System.Text.Json;
using Northwind;

public partial class TestRunner
{
    private void CfacCallsChecks()
    {
        using var doc = GameData.Read<JsonDocument>("res://tests/fixtures/cfac-calls.json");
        var constants = GameData.Read<OriginalTerrainData>("res://data/original_terrain.json");
        var root = doc.RootElement;
        var sites = root.GetProperty("sites");
        Check(sites.GetProperty("LE:1+11BD3").GetInt32() == 0 &&
              sites.GetProperty("LE:1+85C7").GetInt32() == 0x201 &&
              sites.GetProperty("ARMY__00.WRK+8CB").GetInt32() == 0x300 &&
              sites.GetProperty("ARMY__00.WRK+F7E").GetInt32() == 0x101,
              "CFAC call sites and AX values");
        using var digest = IncrementalHash.CreateHash(HashAlgorithmName.SHA256);
        foreach (ushort ax in new ushort[] { 0, 0x101, 0x201, 0x300 })
        {
            int changes = 0;
            var catalog = new OriginalTerrainCatalog(ForestryCatalog(3), constants);
            for (int seed = 0; seed < 8; seed++)
            for (int y = 0; y < 8; y++)
            for (int x = 0; x < 8; x++)
            {
                var tiles = Enumerable.Range(0, 64).Select(i => 0xabc00000u | (uint)((i*7+seed)%16)).ToArray();
                tiles[y*8+x] = new uint[] { 19, 20, 21, 16, 17, 0, 5, 15 }[seed];
                catalog.RandomIndex = (byte)(seed*35);
                var before = tiles[y*8+x];
                catalog.ApplyCfac(tiles, 8, 8, x, y, ax);
                if (tiles[y*8+x] != before) changes++;
                digest.AppendData(EncodeCells(tiles));
                digest.AppendData(new byte[] { catalog.RandomIndex });
            }
            Check(changes > 0 && Convert.ToHexStringLower(digest.GetHashAndReset()) ==
                root.GetProperty("hashes").GetProperty(ax.ToString()).GetString(),
                $"CFAC AX={ax:X}, 512 patches, {changes} changed centers");
        }
    }
}
