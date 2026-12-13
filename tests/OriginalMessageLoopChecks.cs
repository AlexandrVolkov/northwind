using Northwind;
using System.Security.Cryptography;
using System.Text.Json;
using static System.Buffers.Binary.BinaryPrimitives;

public partial class TestRunner
{
    private void OriginalMessageLoopChecks()
    {
        using var fixture = GameData.Read<JsonDocument>("res://tests/fixtures/message-loop.json");
        using var hash = IncrementalHash.CreateHash(HashAlgorithmName.SHA256);
        byte[] memory = new byte[0x2000];
        void Add(uint value) => hash.AppendData(BitConverter.GetBytes(value));
        void Capture()
        {
            hash.AppendData(memory, 0x1939, 20);
            hash.AppendData(memory, 0x1c34, 6);
        }
        void Menu(uint table, byte phase)
        {
            Add(0x18ec5);
            Add(table);
            hash.AppendData(new[] { phase });
            Capture();
        }
        void Draw(uint text, uint x, uint y)
        {
            Add(0x6c66);
            Add(text);
            Add(x);
            Add(y);
        }
        for (int i = 0; i < 128; i++)
        {
            int frame = 0;
            Array.Fill(memory, (byte)0xa5);
            var loop = new OriginalMessageLoop(memory, (uint)(0xdc3a+i), text =>
            {
                Add(0x156c5);
                Add(text);
                return (uint)i*7;
            });
            void Service(uint address)
            {
                Add(address);
                if (address != 0x114e8) return;
                frame++;
                memory[0x194b] = 1;
                WriteUInt16LittleEndian(memory.AsSpan(0x1c37), 0x403);
                if (frame != 1+i%5) return;
                if (i%3 != 0) WriteUInt32LittleEndian(memory.AsSpan(0x193a), 1u << (i%32));
                if (i%3 != 1) WriteUInt16LittleEndian(memory.AsSpan(0x1c35), (ushort)(1 << (i%16)));
            }
            for (int step = 0; step < 6; step++)
                if (loop.Frame(Service, Menu, Draw)) break;
            Capture();
        }
        Check(Convert.ToHexStringLower(hash.GetHashAndReset()) ==
            fixture.RootElement.GetProperty("sha256").GetString(), "1C3F6 message loop, 128 native traces");
    }
}
