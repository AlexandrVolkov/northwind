using Northwind;
using System.Security.Cryptography;
using System.Text.Json;
using static System.Buffers.Binary.BinaryPrimitives;

public partial class TestRunner
{
    private void OriginalSmackerBlocksChecks()
    {
        CheckSmackerFrames(false);
        CheckSmackerFrames(true);
        using var expected = GameData.Read<JsonDocument>("res://tests/fixtures/smacker-geometry.json");
        using var digest = IncrementalHash.CreateHash(HashAlgorithmName.SHA256);
        var memory = new byte[0x50000];
        var decoder = new OriginalSmackerBlocks(memory);
        int cases = 0;
        for (int flags = 0; flags < 4; flags++)
        foreach (int width in new[] { 4, 5, 6, 7, 320, 639, 640, 644 })
        foreach (int height in new[] { 4, 5, 6, 7, 200, 479, 480, 484 })
        {
            WriteInt32LittleEndian(memory.AsSpan(0x9a84), (flags & 1) != 0 ? -1 : 17);
            WriteInt32LittleEndian(memory.AsSpan(0x9a88), (flags & 2) != 0 ? -1 : 23);
            WriteInt32LittleEndian(memory.AsSpan(0x9a8c), 0x90000);
            WriteInt32LittleEndian(memory.AsSpan(0x9a90), 640);
            WriteInt32LittleEndian(memory.AsSpan(0x9a94), 480);
            WriteInt32LittleEndian(memory.AsSpan(0x40004), width);
            WriteInt32LittleEndian(memory.AsSpan(0x40008), height);
            memory.AsSpan(0x403f0, 50).Fill(0xaa);
            memory.AsSpan(0x9b48, 34).Fill(0x55);
            decoder.PrepareGeometry(0x40000);
            decoder.RestoreGeometry(0x40000);
            digest.AppendData(memory, 0x403f0, 50);
            digest.AppendData(memory, 0x9b48, 34);
            cases++;
        }
        Check(cases == expected.RootElement.GetProperty("cases").GetInt32() &&
            Convert.ToHexStringLower(digest.GetHashAndReset()) == expected.RootElement.GetProperty("sha256").GetString(),
            "Smacker geometry and copy match 183BA and 1847A");
    }

    private void CheckSmackerFrames(bool originalRuns)
    {
        string name = originalRuns ? "res://tests/fixtures/smacker-runs.json" : "res://tests/fixtures/smacker-blocks.json";
        using var fixture = GameData.Read<JsonDocument>(name);
        var memory = new byte[0x49000];
        var decoder = new OriginalSmackerBlocks(memory);
        void Words(int address, params int[] values)
        {
            foreach (int value in values)
            {
                WriteInt32LittleEndian(memory.AsSpan(address), value);
                address += 4;
            }
        }

        for (int tree = 0; tree < 4; tree++)
        {
            int node = 0xe000+tree*64;
            for (int j = 0; j < (tree == 3 ? 1024 : 4096); j++)
                Words(0x20010+tree*0x4000+j*4, ((node+j%4*12) << 8) | (2+tree));
            int history = 0x31000+tree*12;
            Words(0x2d014+tree*16, tree+123, history, history+4, history+8);
        }
        Words(0x2d010, 0xffff);
        if (originalRuns) decoder.InitializeRunLengths();
        else Words(0x9980, 1, 2, 3, 8);
        for (int mode = 0; mode < (originalRuns ? 7 : 5); mode++)
        {
            using var hash = IncrementalHash.CreateHash(HashAlgorithmName.SHA256);
            for (int i = 0; i < 64; i++)
            {
                int cols = i%5+1, rows = i/5%4+1;
                if (mode >= 5)
                {
                    cols = ReadInt32LittleEndian(memory.AsSpan(0x9980 + 4*i)) + 1;
                    rows = 1;
                }
                int pitch = cols*4+i%7;
                // The movie header is separate from the Huffman decoder context.
                Words(0x10004, cols*4, rows*4);
                Words(0x9a84, 0, 0, 0x40000, pitch, rows*4);
                decoder.PrepareGeometry(0x10000);
                decoder.RestoreGeometry(0x10000);
                int frameSize = System.Math.Max(512, 4*pitch + 16);
                memory.AsSpan(0x40000, frameSize).Fill(0xa5);
                for (int j = 0; j < 512; j++) memory[0x32000+j] = (byte)(j*73+i*41+mode*3);
                for (int tree = 0; tree < 4; tree++)
                for (int j = 0; j < 4; j++)
                {
                    int kind = mode == 4 ? j : mode >= 5 ? mode - 3 : mode;
                    int high = tree == 3 ? i*256+(originalRuns ? i : j)*4+kind : i*997+tree*325+j*71;
                    int leaf = high << 16;
                    Words(0x2e000+tree*64+j*12, i%2 == 1 ? 0x1ffff : leaf, leaf, leaf ^ 0x55000000);
                }
                decoder.Decode(0x20000, 0x32000);
                if (originalRuns)
                {
                    hash.AppendData(memory, 0x9980, 256);
                    hash.AppendData(memory, 0x9b1e, 4);
                }
                hash.AppendData(memory, 0x40000, frameSize);
                hash.AppendData(memory, 0x31000, 48);
                hash.AppendData(memory, 0x9abe, 100);
                hash.AppendData(memory, 0x9b32, 4);
                hash.AppendData(memory, 0x9b3e, 3);
                hash.AppendData(memory, 0x9b61, 8);
                hash.AppendData(memory, 0x9f69, 12);
            }
            Check(Convert.ToHexStringLower(hash.GetHashAndReset()) ==
                fixture.RootElement.GetProperty("hashes").GetProperty(mode.ToString()).GetString(),
                $"{name} mode {mode}, 64 native frames");
        }
    }
}
