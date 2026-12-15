using Northwind;
using System.Security.Cryptography;
using System.Text.Json;
using static System.Buffers.Binary.BinaryPrimitives;

public partial class TestRunner
{
    private void OriginalInputInterruptsChecks()
    {
        KeyTranslationChecks();
        using var fixture = GameData.Read<JsonDocument>("res://tests/fixtures/input-interrupts.json");
        using var hash = IncrementalHash.CreateHash(HashAlgorithmName.SHA256);
        byte[] memory = new byte[0x2000];
        void Event(uint code, uint value)
        {
            hash.AppendData(BitConverter.GetBytes(code));
            hash.AppendData(BitConverter.GetBytes(value));
        }
        void Compare(string name) => Check(Convert.ToHexStringLower(hash.GetHashAndReset()) ==
            fixture.RootElement.GetProperty("hashes").GetProperty(name).GetString(), $"{name} IRQ trace");

        void Scan(byte scan)
        {
            OriginalInputInterrupts.Keyboard(memory, () => { Event(0x60, scan); return scan; }, Event);
            hash.AppendData(memory, 0x1c34, 14);
        }
        for (byte enabled = 0; enabled < 2; enabled++)
        {
            memory.AsSpan(0x1c34, 14).Clear();
            memory[0x1c34] = enabled;
            foreach (byte scan in new byte[] { 0xe0, 0x48, 0x20, 0xe0, 0xc8, 0xa0, 1, 2, 0x81, 0x82 })
                Scan(scan);
            for (int scan = 0; scan < 256; scan++) Scan((byte)scan);
        }
        OriginalInputInterrupts.DebugExit(0, Event);
        OriginalInputInterrupts.DebugExit(1, Event);
        Compare("40EE");

        for (int tick = 0; tick < 256; tick++)
        {
            memory[0x19e4] = (byte)tick;
            OriginalInputInterrupts.Timer(memory, Event);
            hash.AppendData(memory, 0x19e4, 1);
        }
        Compare("41C6");

        foreach (bool timer in new[] { false, true })
        foreach (uint target in new uint[] { 0, 1, 0xabcdef01 })
        {
            WriteUInt32LittleEndian(memory.AsSpan(timer ? 0x1c42 : 0x1c3b), target);
            OriginalInputInterrupts.Restore(memory, timer, Event);
        }
        Compare("restore");
    }
}
