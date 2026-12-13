using Northwind;
using System.Security.Cryptography;
using System.Text.Json;
using static System.Buffers.Binary.BinaryPrimitives;

public partial class TestRunner
{
    private void OriginalPlacementEntriesChecks()
    {
        using var fixture = GameData.Read<JsonDocument>("res://tests/fixtures/placement-entries.json");
        using var source = GameData.Read<JsonDocument>("res://tests/fixtures/builder.json");
        var builder = new OriginalBuilder(Convert.FromHexString(source.RootElement.GetProperty("arctangent_hex").GetString()!));
        using var hash = IncrementalHash.CreateHash(HashAlgorithmName.SHA256);
        byte[] m = new byte[0x8000];
        void Write(int address, uint value) => WriteUInt32LittleEndian(m.AsSpan(address), value);
        void Add(uint value) => hash.AppendData(BitConverter.GetBytes(value));
        void Compare(string name) => Check(Convert.ToHexStringLower(hash.GetHashAndReset()) ==
            fixture.RootElement.GetProperty("hashes").GetProperty(name).GetString(), $"{name} placement entry");

        Write(0x2849, 0x4000);
        for (int i = 0; i < 256; i++)
        {
            uint x = (uint)(512+(i%15-7)*32), y = (uint)(512+(i/15-7)*32);
            Write(0x4f0, 512);
            Write(0x4f4, 512);
            Write(0x4f8, x);
            Write(0x4fc, y);
            m[0x4003] = (byte)(1+i%2);
            m[0x4004] = (byte)(1+i/2%2);
            m[0x4078] = (byte)(i/4%2);
            byte visits = 0;
            OriginalPlacementEntries.Preview(m, 0x4000, x, y, builder, (px, py) =>
            {
                Add(px);
                Add(py);
                return ++visits < 32;
            });
            hash.AppendData(new[] { visits });
            hash.AppendData(m, 0x4f8, 8);
            hash.AppendData(m, 0x50d, 1);
        }
        Compare("1D6E3");

        Write(0x1c49, 0x4000);
        for (int i = 0; i < 256; i++)
        {
            int army = i%3, index = i%9;
            m.AsSpan(0x500, 8).Clear();
            Write(0x4040, i%5 == 0 ? 8u : 0u);
            Write(0x6ce+86*army, 0x6000);
            m[0x3000] = (byte)army;
            m[0x3032] = (byte)i;
            m[0x3033] = (byte)(255-i);
            m[0x5007+i] = (byte)index;
            m[0x6003+171*index] = (byte)(i%4);
            m[0x6004+171*index] = (byte)(i/4%4);
            var entry = OriginalPlacementEntries.Build(m, 0x3000, (uint)i, 0x5000, 0xdef01234);
            Add(entry.Next);
            Add(entry.Data);
            hash.AppendData(m, 0x500, 8);
            if (entry.Next == 0xb069)
            {
                Add(entry.Y);
                Add(entry.X);
                for (int copy = 0; copy < 3; copy++) Add(entry.Packed);
            }
        }
        Compare("AFDB");

        int pos = 0x19c7;
        foreach (var offset in fixture.RootElement.GetProperty("offsets").EnumerateArray()) m[pos++] = offset.GetByte();
        Write(0x18de, 32);
        Write(0x18ee, 0x30000);
        Write(0x2794, 0x40000);
        m[0x2748] = 30;
        m[0x2749] = 31;
        for (int i = 0; i < 512; i++)
        {
            m[0x274e] = (byte)(i/8%8*5);
            m[0x274f] = (byte)(i/64*5);
            var result = OriginalPlacementEntries.Neighbour(m, (byte)(i%8));
            hash.AppendData(new byte[] { result.HasValue ? (byte)1 : (byte)0 });
            if (result is { } pair)
            {
                Add(pair.Map);
                Add(pair.Route);
            }
        }
        Compare("7B20");
    }
}
