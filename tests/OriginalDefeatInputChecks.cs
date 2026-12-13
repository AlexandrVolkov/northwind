using Northwind;
using System.Security.Cryptography;
using System.Text.Json;
using static System.Buffers.Binary.BinaryPrimitives;

public partial class TestRunner
{
    private void OriginalDefeatInputChecks()
    {
        using var fixture = GameData.Read<JsonDocument>("res://tests/fixtures/defeat-input.json");
        byte[] m = new byte[0x2000];
        foreach (string entry in new[] { "114E8", "19CD5" })
        {
            using var hash = IncrementalHash.CreateHash(HashAlgorithmName.SHA256);
            for (int i = 0; i < 512; i++)
            {
                bool wait = entry == "19CD5";
                int delay = wait ? 1+i/8%4 : 0;
                uint mask = (uint)(i%8) | ((i & 256) == 0 ? 0 : 0xabcd0000u);
                m.AsSpan(0x1930, 64).Fill(0xa5);
                WriteUInt16LittleEndian(m.AsSpan(0x1c35), 0xffff);
                WriteInt32LittleEndian(m.AsSpan(0x193a), 0x12340000 | (i/8%8));
                WriteInt32LittleEndian(m.AsSpan(0x18e6), 2048);
                WriteInt32LittleEndian(m.AsSpan(0x18ea), 1024);
                WriteInt32LittleEndian(m.AsSpan(0x190e), i);
                WriteInt32LittleEndian(m.AsSpan(0x1912), 2*i);
                WriteUInt16LittleEndian(m.AsSpan(0x1965), (ushort)(2*i));
                WriteUInt16LittleEndian(m.AsSpan(0x1967), (ushort)i);
                if (wait) OriginalDefeatInput.Begin(m);
                byte polls = 0;
                do
                {
                    if (wait) polls++;
                    if (polls == 5) WriteUInt16LittleEndian(m.AsSpan(0x1c35), 1);
                    OriginalDefeatInput.Poll(m, polls >= delay ? mask : 0, (ushort)(i*193), (ushort)(i*43));
                } while (wait && polls < 6 && !OriginalDefeatInput.Dismissed(m));
                hash.AppendData(m, 0x1930, 64);
                hash.AppendData(m, 0x1c35, 2);
                hash.AppendData(new[] { polls });
            }
            Check(Convert.ToHexStringLower(hash.GetHashAndReset()) ==
                fixture.RootElement.GetProperty("hashes").GetProperty(entry).GetString(), $"{entry} mouse buttons");
        }
    }
}
