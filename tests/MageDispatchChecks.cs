using System.Security.Cryptography;
using Northwind;

public partial class TestRunner
{
    private sealed class MageDispatchReplay(byte[] r, IncrementalHash hash, int i) : IUnitActionWorld
    {
        public void Service(int slot, ActionRegs g)
        {
            hash.AppendData(BitConverter.GetBytes((ushort)slot));
            hash.AppendData(BitConverter.GetBytes(g.Eax));
            hash.AppendData(BitConverter.GetBytes(g.Ebx));
            g.Eax = 0x12345678;
            g.Zf = (i&1) != 0;
        }
        public void Call(uint address, ActionRegs g)
            => OriginalMageDispatch.Handler(address-0x20000, g, r, Service, regs => Service(0xed, regs));

        public uint G50E { get; set; }
        public byte[] Template => No<byte[]>();
        private static T No<T>() => throw new InvalidOperationException("not used by 8227");
        public void Out(ushort port, byte value) => No<int>();
        public byte[] ObjectAt(uint pointer) => No<byte[]>();
        public byte[] Stats => No<byte[]>();
        public uint PoolBase => No<uint>();
        public uint G512 { get => No<uint>(); set => No<int>(); }
        public uint G51A => No<uint>();
        public uint G51E => No<uint>();
        public byte G1C9F { get => No<byte>(); set => No<int>(); }
        public byte G522 => No<byte>();
        public byte[] PartOf(byte owner) => No<byte[]>();
        public byte[] Ds => No<byte[]>();
        public uint PlanePointer(uint k) => No<uint>();
        public uint PlaneRead(uint address) => No<uint>();
        public void PlaneWrite(uint address, uint value) => No<int>();
        public uint ArmyTable(byte army) => No<uint>();
        public byte TableByte(uint address) => No<byte>();
        public byte Fs13D { get => No<byte>(); set => No<int>(); }
        public byte Fs10 { get => No<byte>(); set => No<int>(); }
        public uint Fs17F { get => No<uint>(); set => No<int>(); }
        public byte G525 => No<byte>();
        public byte G526 => No<byte>();
        public byte G1C61 { get => No<byte>(); set => No<int>(); }
        public uint G2730 => No<uint>();
        public byte[] Route => No<byte[]>();
        public uint TileDescriptor(uint tile) => No<uint>();
        public byte[] L3 => No<byte[]>();
        public void CallHandler(uint mode, ActionRegs g) => No<int>();
        public byte Peek(uint address) => No<byte>();
        public void Poke(uint address, byte value) => No<int>();
        public uint TileProperty(uint cell, int offset) => No<uint>();
        public void SetG1CCB(int index, byte value) => No<int>();
    }

    private void MageDispatchChecks()
    {
        var hashes = GameData.Read<Dictionary<string, string>>("res://tests/fixtures/mage-dispatch.json");
        Check(hashes.Count == 12, "ARMY__03 tables");
        foreach (var (name, expected) in hashes)
        {
            uint table = Convert.ToUInt32(name, 16);
            using var hash = IncrementalHash.CreateHash(HashAlgorithmName.SHA256);
            foreach (uint address in OriginalMageDispatch.Targets(table))
                hash.AppendData(BitConverter.GetBytes(address-table));
            for (int i = 0; i < 96; i++)
            {
                var r = new byte[64];
                r[0x14] = (byte)((i/2)%6 | (i%8 << 3) | ((i/12 & 1) << 6));
                r[0x15] = (byte)(7+i); r[0x30] = 0xab;
                r[0x19] = (byte)(i >= 84 ? 0 : 80);
                r[0x17] = (byte)(i is >= 72 and < 84 ? 128 : 0);
                var g = new ActionRegs { Eax = 0x100 };
                var world = new MageDispatchReplay(r, hash, i);
                OriginalMageDispatch.Step(world, g, r, table, 0x20000, world.Service);
                hash.AppendData(r);
                hash.AppendData(BitConverter.GetBytes(world.G50E));
                hash.AppendData(BitConverter.GetBytes(g.Eax));
                hash.AppendData(new byte[] { g.Zf ? (byte)1 : (byte)0 });
            }
            Check(Convert.ToHexStringLower(hash.GetHashAndReset()) == expected, $"Mage dispatch {name}");
        }
    }
}
