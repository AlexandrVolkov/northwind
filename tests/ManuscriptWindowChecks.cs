using System.Security.Cryptography;
using Northwind;
using static System.Buffers.Binary.BinaryPrimitives;

public partial class TestRunner
{
    private void ManuscriptWindowChecks()
    {
        var hashes = GameData.Read<string[]>("res://tests/fixtures/manuscript-window.json");
        for (int mask = 0; mask <= 7; mask++)
        {
            var ds = new byte[0x5000];
            ds[0x19c2] = 1; ds[0x1c89] = (byte)(mask&1); ds[0x1a1b] = 5;
            int p = 0x7f2;
            foreach (byte key in new byte[] { 1, 0x14, 0x15, 0x16, 0x17, 0x2d, 0x30 })
            {
                ds[p] = 10; ds[p+1] = key;
                WriteInt32LittleEndian(ds.AsSpan(p+12), 0xe65a);
                p += 30;
            }
            WriteInt32LittleEndian(ds.AsSpan(0xdce), p);
            byte clears = 0;
            var window = new OriginalManuscriptWindow(ds, () => clears++);
            using var hash = IncrementalHash.CreateHash(HashAlgorithmName.SHA256);
            void Snapshot()
            {
                hash.AppendData(ds, 0, 20);
                hash.AppendData(ds, 0x33c, 0x310);
                hash.AppendData(ds, 0x7f2, ReadInt32LittleEndian(ds.AsSpan(0xdce))-0x7f2);
                hash.AppendData(new byte[] { ds[0xdd3], ds[0x19c2], ds[0x1a1b], clears });
            }
            Check(window.Open((byte)(mask == 0 ? 4 : 23+mask)) && window.Active, $"Open manuscript {mask}");
            Snapshot();
            if (mask == 0)
            {
                var before = ds.ToArray();
                window.Pass(0, 0, 2, 410);
                Check(ds.SequenceEqual(before) && clears == 1, "Empty manuscript cannot scroll past the queue");
            }
            for (int i = 0; i < 210; i++)
            {
                window.Pass((ushort)(i == 209 && mask%2 == 0 ? 1 : 0), (byte)(i == 209 && mask%2 == 1 ? 2 : 0),
                    (byte)(i == 0 || mask == 0 ? 0 : 2), i == 1 ? 409u : i < 104 ? 410u : i == 104 ? 71u : 70u);
                Snapshot();
            }
            Check(!window.Active && Convert.ToHexStringLower(hash.GetHashAndReset()) == hashes[mask], $"Manuscript {mask}");
        }
    }
}
