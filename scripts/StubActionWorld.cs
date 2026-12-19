using System;
namespace Northwind;

/// <summary>A world for a ported LE:1 function that uses only a few services of <see cref="IUnitActionWorld"/>: every member throws unless the subclass gives it, so a service the function was not
/// expected to call shows up as an error instead of a silent default.</summary>
public class StubActionWorld : IUnitActionWorld
{
    protected readonly string Function;
    public StubActionWorld(string function) => Function = function;
    protected T No<T>() => throw new InvalidOperationException($"not used by {Function}");
    public virtual void Call(uint address, ActionRegs g) => throw new InvalidOperationException($"{Function} calls {address:X}");
    public virtual byte[] Template => No<byte[]>();
    public virtual void Out(ushort port, byte value) => No<int>();
    public virtual byte[] ObjectAt(uint pointer) => No<byte[]>();
    public virtual byte[] Stats => No<byte[]>();
    public virtual uint PoolBase => No<uint>();
    public virtual uint G512 { get => No<uint>(); set => No<int>(); }
    public virtual uint G51A => No<uint>();
    public virtual uint G51E => No<uint>();
    public virtual byte G1C9F { get => No<byte>(); set => No<int>(); }
    public virtual byte G522 => No<byte>();
    public virtual uint G50E { get => No<uint>(); set => No<int>(); }
    public virtual byte[] PartOf(byte owner) => No<byte[]>();
    public virtual byte[] Ds => No<byte[]>();
    public virtual uint PlanePointer(uint k) => No<uint>();
    public virtual uint PlaneRead(uint address) => No<uint>();
    public virtual void PlaneWrite(uint address, uint value) => No<int>();
    public virtual uint ArmyTable(byte army) => No<uint>();
    public virtual byte TableByte(uint address) => No<byte>();
    public virtual byte Fs13D { get => No<byte>(); set => No<int>(); }
    public virtual byte Fs10 { get => No<byte>(); set => No<int>(); }
    public virtual uint Fs17F { get => No<uint>(); set => No<int>(); }
    public virtual byte G525 => No<byte>();
    public virtual byte G526 => No<byte>();
    public virtual byte G1C61 { get => No<byte>(); set => No<int>(); }
    public virtual uint G2730 => No<uint>();
    public virtual byte[] Route => No<byte[]>();
    public virtual uint TileDescriptor(uint tile) => No<uint>();
    public virtual byte[] L3 => No<byte[]>();
    public virtual void CallHandler(uint mode, ActionRegs g) => No<int>();
    public virtual byte Peek(uint address) => No<byte>();
    public virtual void Poke(uint address, byte value) => No<int>();
    public virtual uint TileProperty(uint cell, int offset) => No<uint>();
    public virtual void SetG1CCB(int index, byte value) => No<int>();
}
