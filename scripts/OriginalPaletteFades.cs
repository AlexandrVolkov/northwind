using System;
namespace Northwind;

/// <summary>The colours FFh, FEh and FDh of the palette, which C06E moves back and forth between two values (docs/unit-actions.md): the records DS:52E, 538 and 542 as they lie in the program
/// (tests/fixtures/palette-clock.json), stepped by the ported <see cref="OriginalUnitActions.FC06E"/>.</summary>
public sealed class OriginalPaletteFades
{
    private static readonly byte[] Records = [0xff, 10, 63, 0, 10, 63, 63, 40, 1, 0, 0xfe, 63, 40, 0, 63, 0, 40, 40, 1, 0, 0xfd, 10, 63, 0, 10, 0, 63, 40, 1, 0];
    public static ReadOnlySpan<byte> Start => Records;
    private readonly World _world = new(); private readonly ActionRegs _regs = new();
    public OriginalPaletteFades() => Records.CopyTo(_world.Ds, 0x52e);
    /// <summary>One pass of the mission loop with the timer counter [19E4].</summary>
    public void Pass(byte timer) { _world.Ds[0x19e4] = timer; OriginalUnitActions.FC06E(_world, _regs); }
    /// <summary>The colour in the DAC (RGB6), or null for one C06E does not touch or has not written yet.</summary>
    public (byte R, byte G, byte B)? Colour(int index) => index is >= 0xfd and <= 0xff && _world.Written[index - 0xfd] ? (_world.Dac[3 * (index - 0xfd)], _world.Dac[3 * (index - 0xfd) + 1], _world.Dac[3 * (index - 0xfd) + 2]) : null;

    private sealed class World() : StubActionWorld("C06E palette")
    {
        public override byte[] Ds { get; } = new byte[0x2000];
        public readonly byte[] Dac = new byte[9]; public readonly bool[] Written = new bool[3];
        private int _index, _component;
        public override byte Peek(uint address) => Ds[address];
        public override void Poke(uint address, byte value) => Ds[address] = value;
        public override void Out(ushort port, byte value)
        {
            if (port == 0x3c8) { _index = value - 0xfd; _component = 0; return; }
            Dac[3 * _index + _component++] = value; if (_component == 3) Written[_index] = true;
        }
    }
}
