using Northwind;
using System.Security.Cryptography;
using System.Text.Json;
using static System.Buffers.Binary.BinaryPrimitives;

public partial class TestRunner
{
    private void OriginalCallbackLoopsChecks()
    {
        using var fixture = GameData.Read<JsonDocument>("res://tests/fixtures/callback-loops.json");
        using var hash = IncrementalHash.CreateHash(HashAlgorithmName.SHA256);
        byte[] memory = new byte[0x4200];
        byte[] priorities = [0, 1, 127, 255];
        void Record(uint entry, uint target)
        {
            hash.AppendData(BitConverter.GetBytes(entry));
            hash.AppendData(BitConverter.GetBytes(target));
        }
        void Compare(string name) => Check(Convert.ToHexStringLower(hash.GetHashAndReset()) ==
            fixture.RootElement.GetProperty("hashes").GetProperty(name).GetString(), $"{name} native callbacks");

        for (int i = 0; i < 1024; i++)
        {
            for (int j = 0; j < 2; j++)
            {
                int pos = j * 6;
                memory[pos] = (byte)((i & (1 << j)) != 0 ? 2 : 3 * j);
                memory[pos+1] = priorities[(i >> (2+2*j)) & 3];
                WriteUInt32LittleEndian(memory.AsSpan(pos+2), (i & 64) != 0 && j == 0 ? 0 : 0x7000u + (uint)j);
            }
            OriginalCallbackLoops.Initialize(memory, priorities[i/256], target =>
            {
                int pos = (int)(target-0x7000)*6;
                if ((i & 128) != 0) memory[7-pos] = 0;
                Record(0x2dccu + (uint)pos, target);
                hash.AppendData(memory, pos, 6);
            });
            hash.AppendData(memory, 0, 12);
        }
        Compare("5AA");

        for (int i = 0; i < 64; i++)
        {
            int count = i % 16;
            WriteUInt32LittleEndian(memory.AsSpan(0xdce), (uint)(0x7f2+30*count-i/32));
            for (int j = 0; j < count; j++)
                WriteUInt32LittleEndian(memory.AsSpan(0x7f2+30*j+12), (uint)(0x7000+j%2));
            OriginalCallbackLoops.Panel(memory, (entry, target) =>
            {
                if ((i & 16) != 0) WriteUInt32LittleEndian(memory.AsSpan(0xdce), entry+1);
                Record(entry, target);
            });
            hash.AppendData(memory, 0xdce, 4);
        }
        Compare("E559");

        for (int i = 0; i < 64; i++)
        {
            int count = i % 16, stride = 10+i/32;
            for (int j = 0; j < count; j++)
            {
                var record = memory.AsSpan(0x4000+j*stride);
                WriteInt32LittleEndian(record, stride);
                WriteUInt16LittleEndian(record[4..], (ushort)j);
                WriteInt32LittleEndian(record[6..], 0x7000+j%2);
            }
            WriteInt32LittleEndian(memory.AsSpan(0x4000+count*stride), -1);
            OriginalCallbackLoops.Menu(memory, 0x4000, (entry, target) =>
            {
                if ((i & 16) != 0 && entry == 0x4000 && count >= 2)
                    WriteInt32LittleEndian(memory.AsSpan(0x4000), 2*stride);
                Record(entry, target);
            });
            hash.AppendData(memory, 0x4000, 4);
        }
        Compare("18EC5");
    }
}
