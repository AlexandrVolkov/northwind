using Northwind;
using System.Text.Json;

public partial class TestRunner
{
    private void AiScenarioOracleChecks()
    {
        using var doc = GameData.Read<JsonDocument>("res://tests/fixtures/ai-scenario-oracle.json");
        var root = doc.RootElement;
        var templates = GameData.Read<TemplatesData>("res://assets/imported/templates.json")
            .Armies["ARMY__02.DAT"].Templates.Select(t => Convert.FromHexString(t.RawRecordHex)).ToArray();
        var rng = Convert.FromHexString(root.GetProperty("rng").GetString()!);
        var tree = Convert.FromHexString(root.GetProperty("tree").GetString()!);
        var world = new AiTurnProbe(2);
        var ai = world.Block(1);
        var me = world.Participant(1);
        ai[0] = ai[0x1a34] = 1;
        me[0xb9] = 4;
        BitConverter.TryWriteBytes(me[24..], 301);
        me[28] = 100;
        me[32] = 73;
        me[36] = 8;
        world.Participant(0)[14] = 64;
        world.Participant(0)[9] = 128;
        me[14] = 128;
        BitConverter.TryWriteBytes(me[9..], 320);
        byte[] kinds = [0, 2, 10, 10];
        var records = new List<(byte[] Record, byte[] Template)>();
        for (int j = 0; j < 4; j++)
        {
            var r = new byte[64];
            r[0] = 2;
            r[3] = (byte)(j > 0 ? 1 : 0);
            r[4] = (byte)(80+32*j);
            r[8] = 144;
            r[14] = kinds[j];
            r[15] = 2;
            r[16] = 64;
            r[25] = (byte)(j == 1 ? 110 : 5);
            records.Add((r, templates[r[14]]));
        }
        var chain = records.Skip(1).ToArray();
        for (int j = 0; j < 20; j++) ai[0x34f+j*21] = ai[0x83b+j*21] = 255;
        byte index = 250;
        int step = 0, draws = 0;
        var expected = new byte[0x1a35+490+256];
        foreach (var frame in root.GetProperty("frames").EnumerateArray())
        {
            ai[0x1a14] = (byte)(step < 192 ? 1 : 2);
            if (step%23 == 0)
            {
                ai[0x83b] = ai[0x843] = ai[0x845] = 2;
                ai[0x844] = 9;
            }
            uint turn = BitConverter.ToUInt32(ai[1..])+1;
            BitConverter.TryWriteBytes(ai[1..], turn);
            if ((turn & 31) == 0)
                OriginalAiRules.Census(ai, me, chain, 32, 32, c => unchecked((byte)c));
            OriginalAiRules.Upkeep(ai, chain);
            if (OriginalAiTurn.Decide(world, 1, 0, 32, new uint[16])) throw new InvalidDataException();
            int calls = 0;
            // 2323A leaves ECX = [ED2D] = A6Fh (the record of participant 1); the harness puts the tree at 40000h, the pool at 60000h (C95)
            var registers = new ResearchRegisters { Ecx = 0xa6f };
            OriginalAiResearch.Step(ai, 1, 2, tree, templates, chain, () =>
            {
                var call = frame[2][calls++];
                if (call[0].GetInt32() != 0x9e41 || call[1].GetInt32() != 0x23d43 ||
                    call[2].GetByte() != index || call[3].GetByte() != rng[index])
                    throw new InvalidDataException($"AI random call at turn {turn}");
                draws++;
                return rng[index++];
            }, new ResearchAddresses(0, 0x40000, 0), ref registers);
            foreach (var delta in frame[0].EnumerateArray()) expected[delta[0].GetInt32()] = delta[1].GetByte();
            int offset = 0;
            void Compare(ReadOnlySpan<byte> bytes, int address)
            {
                for (int j = 0; j < bytes.Length; j++)
                {
                    byte native = expected[offset+j];
                    if (bytes[j] != native) throw new InvalidDataException($"AI turn {turn} at {address+j:X} expected {native:X2}, got {bytes[j]:X2}");
                }
                offset += bytes.Length;
            }
            Compare(ai, 0x72000);
            Compare(world.Participant(0), 0x97a);
            Compare(me, 0xa6f);
            for (int j = 0; j < 4; j++)
            {
                Compare(records[j].Record, 0x60040+j*64);
                Check(records[j].Record[20] == frame[1][j].GetByte(), $"AI command {turn}/{j}");
            }
            Check(calls == frame[2].GetArrayLength(), $"AI random count {turn}");
            step++;
        }
        Check(step == 384 && draws == 17, "Complete AI scenario");
    }
}
