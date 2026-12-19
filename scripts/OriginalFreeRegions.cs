namespace Northwind;

/// <summary>FS:18B = 11CC9 over the region table of the port's campaign (<see cref="CampaignState.Regions"/>): the table is laid into a DS image at [3E87] with
/// [6C9] = the number of regions and [6C6] = the number of armies, and the ported <see cref="OriginalUnitActions.FS18B"/> (verified in tests/fixtures/unit-actions.json) counts the free areas.</summary>
public static class OriginalFreeRegions
{
    private const int Base = 0x4000;

    /// <summary>The number of areas whose army entries are all settled for the participant (AL of 11CC9).</summary>
    public static byte Count(byte[] regions, int regionCount, int armies, byte participant)
    {
        if (regionCount <= 0 || armies <= 0) return 0;   // the loops of 11CC9 are do-while: the port's skirmish outside the campaign has no table
        var ds = new byte[Base + regions.Length + 0x100];
        regions.CopyTo(ds, Base);
        BitConverter.GetBytes((uint)Base).CopyTo(ds, 0x3e87);
        ds[0x6c9] = (byte)regionCount; ds[0x6c6] = (byte)armies;
        var g = new ActionRegs { Eax = participant };
        OriginalUnitActions.FS18B(new DsWorld(ds), g);
        return g.Al;
    }

    private sealed class DsWorld(byte[] ds) : IUnitActionWorld
    {
        public void Call(uint address, ActionRegs g) => throw new InvalidOperationException($"11CC9 calls {address:X}");
        public byte[] Template => No<byte[]>();
        private static T No<T>() => throw new InvalidOperationException("not used by 11CC9");
        public void Out(ushort port, byte value) => No<int>();
        public byte[] ObjectAt(uint pointer) => No<byte[]>();
        public byte[] Stats => No<byte[]>();
        public uint PoolBase => No<uint>();
        public uint G512 { get => No<uint>(); set => No<int>(); }
        public uint G51A => No<uint>();
        public uint G51E => No<uint>();
        public byte G1C9F { get => No<byte>(); set => No<int>(); }
        public byte G522 => No<byte>();
        public uint G50E { get => No<uint>(); set => No<int>(); }
        public byte[] PartOf(byte owner) => No<byte[]>();
        public byte[] Ds => ds;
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

}
