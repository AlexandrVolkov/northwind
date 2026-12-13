using Northwind;
using System.Security.Cryptography;
using System.Text.Json;
using static Northwind.OriginalRuntimeEntries;

public partial class TestRunner
{
    private void OriginalRuntimeEntriesChecks()
    {
        using var fixture = GameData.Read<JsonDocument>("res://tests/fixtures/runtime-entries.json");
        using var hash = IncrementalHash.CreateHash(HashAlgorithmName.SHA256);
        void Add(uint value) => hash.AppendData(BitConverter.GetBytes(value));
        void Compare(string name) => Check(Convert.ToHexStringLower(hash.GetHashAndReset()) ==
            fixture.RootElement.GetProperty("hashes").GetProperty(name).GetString(), $"{name} runtime entry");

        int traps = 0;
        Trap(() => { Add(3); return ++traps < 3; });
        Compare("0");
        foreach (uint fail in new uint[] { 0, 0x26f8, 0x285e, 0x6b14, 0x3aab, 0x3c08 })
            Add(OriginalRuntimeEntries.Initialize((address, value) =>
            {
                Add(address);
                Add(value);
                return address == fail ? 0xaabb1234u : 0;
            }));
        Compare("10");

        uint Call(uint address, uint value)
        {
            Add(address);
            Add(value);
            return value ^ address;
        }
        for (uint i = 0; i < 64; i++) Add(Start(i*65537, Call));
        Compare("451");
        for (uint i = 0; i < 64; i++) Add(FinalizeExit(i*65537, Call));
        Compare("126B");
        byte[] code = new byte[0x244];
        Array.Fill(code, (byte)0xff);
        code[0x240] = code[0x241] = 0;
        Add(0x240);
        Add(2);
        Add(DataSelector(code));
        Compare("497");

        byte[] descriptor = new byte[28];
        foreach (string name in new[] { "AE4", "AFD" })
        {
            for (uint i = 0; i < 256; i++)
            {
                descriptor[20] = (byte)i;
                Add(Length(descriptor, name == "AFD", (byte)(i%2 == 1 ? 104 : 105), uint.MaxValue-i, i));
                hash.AppendData(descriptor, 20, 1);
            }
            Compare(name);
        }
    }
}
