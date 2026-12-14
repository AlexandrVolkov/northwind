using System.Security.Cryptography;
using Northwind;

public partial class TestRunner
{
    private void WaitingVisitorChecks()
    {
        var hashes = GameData.Read<string[]>("res://tests/fixtures/waiting-visitor.json");
        using var digest = IncrementalHash.CreateHash(HashAlgorithmName.SHA256);
        for (int mode = 0; mode < 4; mode++)
        {
            for (int i = 0; i < 256; i++)
            {
                var map = new OriginalOccupancyMap(8, 8);
                byte[] r = new byte[64], t = new byte[171];
                r[4] = (byte)(i%8*32+13);
                r[8] = (byte)(i/8%8*32+3);
                r[13] = (byte)(128+i%3);
                t[3] = (byte)(1+i%5); t[4] = (byte)(1+i/5%5);
                if (mode > 0) t[0x40] = 8;
                if (mode == 2) { t[0x53] = 224; t[0x54] = 35; }
                if (mode == 3) { t[0x53] = 61; t[0x54] = 194; }
                for (int j = 0; j < 192; j++)
                    if ((j+i)%4 != 0) map.SetCell(j, (uint)(64*(1+j)));
                byte[] Lookup(uint offset)
                {
                    digest.AppendData(BitConverter.GetBytes(offset));
                    int j = (int)(offset/64)-1;
                    var obj = new byte[64];
                    if ((j+i)%(3+mode*6) == 1) obj[23] = 64;
                    return obj;
                }
                uint found = OriginalWaitingVisitor.Find(map, r, t, Lookup);
                digest.AppendData(BitConverter.GetBytes(found));
            }
            Check(Convert.ToHexStringLower(digest.GetHashAndReset()) == hashes[mode],
                $"C4CD probe order and visitor match 256 maps, mode {mode}");
        }
    }
}
