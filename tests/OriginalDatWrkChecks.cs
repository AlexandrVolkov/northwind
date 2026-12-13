using Northwind;
using System.Security.Cryptography;
using System.Text.Json;
using static System.Buffers.Binary.BinaryPrimitives;
using static Northwind.OriginalDatWrk;

public partial class TestRunner
{
    private void OriginalDatWrkChecks()
    {
        using var fixture = GameData.Read<JsonDocument>("res://tests/fixtures/dat-wrk.json");
        using var hash = IncrementalHash.CreateHash(HashAlgorithmName.SHA256);
        byte[] memory = new byte[0x5100];
        void Add(uint value) => hash.AppendData(BitConverter.GetBytes(value));
        void Capture(Registers r)
        {
            Add(r.Eax);
            Add(r.Ebx);
            Add(r.Edx);
        }
        void Compare(string name) => Check(Convert.ToHexStringLower(hash.GetHashAndReset()) ==
            fixture.RootElement.GetProperty("hashes").GetProperty(name).GetString(), $"{name} DAT/WRK");

        for (uint i = 0; i < 256; i++)
        {
            uint size = i switch { 255 => 65535, 254 => 43776, 253 => 43775, _ => i*171+i%171 };
            memory.AsSpan(0x3000, 86).Fill(0xa5);
            WriteUInt16LittleEndian(memory.AsSpan(0x5000), (ushort)size);
            WriteUInt32LittleEndian(memory.AsSpan(0x1f31), 0x7000+i);
            try
            {
                Capture(OriginalDatWrk.Load(memory, 0x3000, 0x5000, i+7, regs =>
                {
                    Capture(regs);
                    return 0xabcd0000+i;
                }));
            }
            catch (OverflowException) when (size >= 43776)
            {
                // DIV DL overflow leaves the two pointers, but does not write the count.
            }
            hash.AppendData(memory, 0x3000, 86);
        }
        Compare("3593");

        for (uint i = 0; i < 256; i++)
        {
            uint work = i%2 == 0 ? 0x6000u : 0x8000u;
            WriteUInt32LittleEndian(memory.AsSpan(0x303b), unchecked(0x7000+i-work));
            uint saved = OriginalDatWrk.Dispatch(memory, 0x3000, work, 0x1234ff00+i, 0x5000+i,
                (target, eax, esi) => { Add(target); Add(eax); Add(esi); });
            hash.AppendData(memory, 0x19c3, 4);
            Add(saved);
        }
        Compare("433A");
    }
}
