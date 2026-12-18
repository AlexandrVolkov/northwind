using System.Runtime.InteropServices;
using System.Security.Cryptography;
using Northwind;

public partial class TestRunner
{
    private void OccupancyClaimChecks()
    {
        var hashes = GameData.Read<string[]>("res://tests/fixtures/occupancy-claim.json");
        using var digest = IncrementalHash.CreateHash(HashAlgorithmName.SHA256);
        int group = 0;
        foreach (int mode in new[] { 0, 1, 255 })
        {
            for (int i = 0; i < 256; i++)
            {
                var map = new OriginalOccupancyMap(8, 8);
                var actor = new byte[64];
                actor[4] = (byte)(128+i%32); actor[8] = 128; actor[13] = (byte)(128+i%3);
                for (int j = 0; j < 192; j++) map.SetCell(j, (uint)(64*((j*3+i)%7)));
                var pool = new byte[7][];
                for (int j = 0; j < 7; j++)
                {
                    pool[j] = new byte[64];
                    for (int k = 0; k < 64; k++) pool[j][k] = (byte)(i+7*(64*j+k));
                    pool[j][25] = new byte[] { 0, 1, 127, 128, 255 }[(i+j)%5];
                }
                uint conflicts = OriginalOccupancyClaim.Run(map, actor, (byte)(1+i%5), (byte)(1+i/5%5),
                    (uint)(64*(i%3)), (uint)(64*(i/3%4)), (ushort)(i*256+mode),
                    offset => mode == 0 ? throw new InvalidOperationException() : pool[offset/64]);
                digest.AppendData(BitConverter.GetBytes(conflicts));
                digest.AppendData(MemoryMarshal.AsBytes(map.Cells));
                foreach (var obj in pool) digest.AppendData(obj);
            }
            Check(Convert.ToHexStringLower(digest.GetHashAndReset()) == hashes[group++],
                $"D2D1 CL={mode} matches conflicts, planes and pool for 256 cases");
        }
    }
}
