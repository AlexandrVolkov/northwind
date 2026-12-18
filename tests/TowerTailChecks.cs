using System.Security.Cryptography;
using Northwind;

public partial class TestRunner
{
    private void TowerTailChecks()
    {
        var hashes = GameData.Read<Dictionary<string, string>>("res://tests/fixtures/tower-tail.json");
        using var digest = IncrementalHash.CreateHash(HashAlgorithmName.SHA256);
        for (int i = 0; i < 1024; i++)
        {
            var r = new byte[64];
            r[15] = (byte)((i >> 7) & 2);
            r[20] = (byte)i; r[23] = (byte)(i*5); r[24] = (byte)(i/2);
            var g = new ActionRegs { Eax = 0xabcdef01, Ebx = (uint)(i>>3) };
            OriginalTowerTail.Run(r, g);
            digest.AppendData(r);
            digest.AppendData(BitConverter.GetBytes(g.Eax));
            digest.AppendData(new byte[] { g.Zf ? (byte)1 : (byte)0 });
        }
        string actual = Convert.ToHexStringLower(digest.GetHashAndReset());
        foreach (string address in new[] { "77f", "d64" })
            Check(actual == hashes[address], $"Tower tail {address}");
    }
}
