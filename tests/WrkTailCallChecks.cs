using System.Security.Cryptography;
using System.Text.Json;
using Northwind;

public partial class TestRunner
{
    private sealed class WrkTailReplay(byte[] record, uint table, uint[] physical, uint[] live, bool leafZf) : IUnitActionWorld, IUnitScriptWorld
    {
        public readonly List<byte> Log = [];
        private static Exception Unexpected() => new InvalidOperationException("Unexpected service in C109 state-1 tail proof");
        public uint G50E { get; set; }
        public void Actions() => OriginalUnitActions.F8227(this, new ActionRegs { Esi = 0x400800 }, record, table, physical);
        public void Vitals() { }
        public void Call(uint address, ActionRegs g)
        {
            if (address != physical[1] || g.Al != 1) throw Unexpected();
            Log.AddRange(BitConverter.GetBytes(live[1])); Log.Add(g.Bl); Log.Add(g.Al); Log.Add(g.Esi == 0x400800 ? (byte)1 : (byte)0);
            g.Zf = leafZf;
        }
        public byte Random() => throw Unexpected(); public void Appearance(byte army) => throw Unexpected();
        public void Voice() => throw Unexpected(); public void Redraw() => throw Unexpected(); public void Service1BB() => throw Unexpected();
        public void Effect(byte al, byte bl, byte bh, uint x, uint y) => throw Unexpected();
        public byte[] Template => throw Unexpected(); public byte[] Stats => throw Unexpected(); public uint PoolBase => throw Unexpected();
        public uint G512 { get => throw Unexpected(); set => throw Unexpected(); } public uint G51A => throw Unexpected(); public uint G51E => throw Unexpected();
        public byte G1C9F { get => throw Unexpected(); set => throw Unexpected(); } public byte G522 => throw Unexpected();
        public byte[] PartOf(byte owner) => throw Unexpected(); public byte[] Ds => throw Unexpected();
        public uint PlanePointer(uint k) => throw Unexpected(); public uint PlaneRead(uint address) => throw Unexpected(); public void PlaneWrite(uint address, uint value) => throw Unexpected();
        public uint ArmyTable(byte army) => throw Unexpected(); public byte TableByte(uint address) => throw Unexpected();
        public byte Fs13D { get => throw Unexpected(); set => throw Unexpected(); } public byte Fs10 { get => throw Unexpected(); set => throw Unexpected(); }
        public uint Fs17F { get => throw Unexpected(); set => throw Unexpected(); } public byte G525 => throw Unexpected(); public byte G526 => throw Unexpected();
        public byte G1C61 { get => throw Unexpected(); set => throw Unexpected(); } public uint G2730 => throw Unexpected(); public byte[] Route => throw Unexpected();
        public uint TileDescriptor(uint tile) => throw Unexpected(); public byte[] L3 => throw Unexpected(); public void CallHandler(uint mode, ActionRegs g) => throw Unexpected();
        public byte Peek(uint address) => throw Unexpected(); public void Poke(uint address, byte value) => throw Unexpected();
        public uint TileProperty(uint cell, int offset) => throw Unexpected(); public void SetG1CCB(int index, byte value) => throw Unexpected();
        public void Out(ushort port, byte value) => throw Unexpected(); public byte[] ObjectAt(uint pointer) => throw Unexpected();
    }

    private void WrkTailCallChecks()
    {
        using var fixture = GameData.Read<JsonDocument>("res://tests/fixtures/wrk-tail-calls.json");
        var root = fixture.RootElement;
        using var digest = IncrementalHash.CreateHash(HashAlgorithmName.SHA256);
        uint[][] live = [Skirmish.HordeWorkerHandlers, Skirmish.HordeCarrierHandlers, Skirmish.HordeOreCarrierHandlers];
        int count = 0, firstMismatch = -1;
        foreach (var c in root.GetProperty("cases").EnumerateArray())
        {
            byte B(string name) => c.GetProperty(name).GetByte();
            int variant = B("variant"); var v = root.GetProperty("variants")[variant];
            byte[] r = Enumerable.Range(0, 80).Select(i => unchecked((byte)(i * 29 + B("salt")))).ToArray();
            r[0] = 1; r[0x0e] = new byte[] { 15, 16, 17 }[variant]; r[0x31] = new byte[] { 0, 3, 1 }[variant];
            r[0x14] = (byte)(1 | (B("request") << 3) | B("entry")); r[0x19] = B("hp"); r[0x2e] = B("counter"); r[0x17] = r[0x18] = 0;
            var world = new WrkTailReplay(r, v.GetProperty("table").GetUInt32(), v.GetProperty("handlers").EnumerateArray().Select(e => e.GetUInt32()).ToArray(), live[variant], B("zf") != 0);
            OriginalUnitScript.Worker(world, r, 1, 0, variant);
            byte[] output = [.. r, .. BitConverter.GetBytes(world.G50E), .. world.Log]; digest.AppendData(output);
            if (Convert.ToHexStringLower(SHA256.HashData(output))[..10] != c.GetProperty("sha256_prefix").GetString() && firstMismatch < 0) firstMismatch = count;
            count++;
        }
        Check(live.All(h => h[1] == 0x8273) && count == 384 && firstMismatch == -1,
            $"C109 three real horde tables route state 1 to 8273: {count} native cases; first mismatch {firstMismatch}");
        Check(Convert.ToHexStringLower(digest.GetHashAndReset()) == root.GetProperty("results").GetProperty("sha256").GetString(),
            "C109 FS:E9 tails, leaf ABI, 8227 continuation and whole records match native WRK");
    }
}
