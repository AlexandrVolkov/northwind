using System.Security.Cryptography;
using System.Text.Json;
using Northwind;

public partial class TestRunner
{
    // Only memory lookups are permitted by AE3A/6885. Every other service fails explicitly.
    private sealed class AppearanceWorld(byte[] template, byte index) : IUnitActionWorld
    {
        private static Exception Unexpected() => new InvalidOperationException("Unexpected AE3A world service");
        public uint ArmyTable(byte army) => army == 3 ? 0x500002u : throw Unexpected();
        public byte[] ObjectAt(uint address) => address == 0x500002u + index * 171u ? template : throw Unexpected();
        public byte[] Template => throw Unexpected(); public byte[] Stats => throw Unexpected();
        public uint PoolBase => throw Unexpected(); public uint G512 { get => throw Unexpected(); set => throw Unexpected(); }
        public uint G51A => throw Unexpected(); public uint G51E => throw Unexpected();
        public byte G1C9F { get => throw Unexpected(); set => throw Unexpected(); } public byte G522 => throw Unexpected();
        public uint G50E { get => throw Unexpected(); set => throw Unexpected(); }
        public byte[] PartOf(byte owner) => throw Unexpected(); public byte[] Ds => throw Unexpected();
        public uint PlanePointer(uint k) => throw Unexpected(); public uint PlaneRead(uint address) => throw Unexpected();
        public void PlaneWrite(uint address, uint value) => throw Unexpected(); public byte TableByte(uint address) => throw Unexpected();
        public byte Fs13D { get => throw Unexpected(); set => throw Unexpected(); }
        public byte Fs10 { get => throw Unexpected(); set => throw Unexpected(); }
        public uint Fs17F { get => throw Unexpected(); set => throw Unexpected(); }
        public byte G525 => throw Unexpected(); public byte G526 => throw Unexpected();
        public byte G1C61 { get => throw Unexpected(); set => throw Unexpected(); } public uint G2730 => throw Unexpected();
        public byte[] Route => throw Unexpected(); public uint TileDescriptor(uint tile) => throw Unexpected();
        public byte[] L3 => throw Unexpected(); public void CallHandler(uint mode, ActionRegs g) => throw Unexpected();
        public byte Peek(uint address) => throw Unexpected(); public void Poke(uint address, byte value) => throw Unexpected();
        public uint TileProperty(uint cell, int offset) => throw Unexpected(); public void SetG1CCB(int index, byte value) => throw Unexpected();
        public void Call(uint address, ActionRegs g) => throw Unexpected(); public void Out(ushort port, byte value) => throw Unexpected();
    }

    private void PhantomAppearanceChecks()
    {
        using var fixture = GameData.Read<JsonDocument>("res://tests/fixtures/phantom-appearance.json");
        var root = fixture.RootElement;
        var templates = GameData.Read<TemplatesData>("res://assets/imported/templates.json").Armies["ARMY__03.DAT"].Templates;
        var dat = new Dictionary<byte, byte[]>();
        foreach (byte index in new byte[] { 3, 32 })
        {
            dat[index] = Convert.FromHexString(templates[index].RawRecordHex);
            Check(Convert.ToHexStringLower(SHA256.HashData(dat[index])) == root.GetProperty("templates_sha256").GetProperty(index.ToString()).GetString(),
                $"C107 native ARMY__03:{index} template hash");
        }
        using var digest = IncrementalHash.CreateHash(HashAlgorithmName.SHA256);
        int count = 0, firstMismatch = -1;
        foreach (var c in root.GetProperty("cases").EnumerateArray())
        {
            byte B(string name) => c.GetProperty(name).GetByte();
            byte[] r = Enumerable.Range(0, 0x50).Select(i => unchecked((byte)(i * 29 + B("salt")))).ToArray();
            r[0] = 3; r[3] = B("owner"); r[0x0e] = B("template"); r[0x25] = B("previous");
            var world = new AppearanceWorld(dat[r[0x0e]], r[0x0e]);
            var regs = new ActionRegs { Eax = 0xabcdef00u | B("direction") };
            OriginalUnitActions.FAE3A(world, regs, r);
            digest.AppendData(r);
            if (Convert.ToHexStringLower(SHA256.HashData(r))[..10] != c.GetProperty("sha256_prefix").GetString() && firstMismatch < 0)
                firstMismatch = count;
            count++;
        }
        Check(count == 768 && firstMismatch == -1, $"C107 768 real-template phantom appearance cases match native AE3A; first mismatch {firstMismatch}");
        Check(Convert.ToHexStringLower(digest.GetHashAndReset()) == root.GetProperty("results").GetProperty("sha256").GetString(),
            "C107 AE3A + 6885 whole-record aggregate matches x86 for both phantoms");
    }
}
