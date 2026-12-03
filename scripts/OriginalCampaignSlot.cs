using System;
using System.Buffers.Binary;
namespace Northwind;

/// <summary>The registers a service of the slot gets (EAX..EDI at the call).</summary>
public readonly record struct SlotRegs(uint Eax, uint Ebx, uint Ecx, uint Edx, uint Esi, uint Edi);

/// <summary>The services of the slot that are not ported here: FAB4 (the state record 0x11, which begins with the snapshot 10CA0), 15501 (a message, AL its number), 33C0 (the check of the tables after
/// the reading: true = CF, an error) and 3321 (the load of the place [1F00]/[1F01]).</summary>
public interface ISlotWorld { void SaveState(SlotRegs r); void Message(SlotRegs r); bool Check(uint eax); void LoadPlace(SlotRegs r); }

/// <summary>The slot record 0x99 of the save file (LE:1 FEC6..FF39 write, FF3A..10004 read; docs/campaign-slot.md): after the state record (FAB4) the record holds 0x19 bytes of the header (DS:1F45: the
/// participant [1972], the message counter [1CAD], [1CB1], 16 bytes of [1CB5]), 0x200 bytes of the grid of the campaign (DS:1CC5: columns, rows, the place, the table of the places) and
/// [6C9] regions of 0x841 bytes (DS:3E87, the table of <see cref="OriginalCampaignRegions"/>). Follows the instructions with the registers and flags; verified with tests/fixtures/campaign-slot.json
/// (tools/verify_campaign_slot.py).</summary>
public sealed class OriginalCampaignSlot(byte[] ds, ISaveDos dos, ISlotWorld world)
{
    public const uint Key = 0x99;
    public uint Eax, Ebx, Ecx, Edx, Esi, Edi, Ebp; public bool Cf, Zf;
    private readonly OriginalSaveContainer _box = new(ds, dos);
    private uint G(uint at) => BinaryPrimitives.ReadUInt32LittleEndian(ds.AsSpan((int)at));
    private void P(uint at, uint v) => BinaryPrimitives.WriteUInt32LittleEndian(ds.AsSpan((int)at), v);
    private SlotRegs Regs => new(Eax, Ebx, Ecx, Edx, Esi, Edi);
    private void Call(Action<OriginalSaveContainer> f)
    {
        _box.Eax = Eax; _box.Ebx = Ebx; _box.Ecx = Ecx; _box.Edx = Edx; _box.Esi = Esi; _box.Edi = Edi; _box.Cf = Cf; _box.Zf = Zf;
        f(_box);
        Eax = _box.Eax; Ebx = _box.Ebx; Ecx = _box.Ecx; Edx = _box.Edx; Esi = _box.Esi; Edi = _box.Edi; Cf = _box.Cf; Zf = _box.Zf;
    }
    private void Mul32(uint b) { ulong p = (ulong)Eax * b; Eax = (uint)p; Edx = (uint)(p >> 32); Cf = Edx != 0; Zf = Eax == 0; }   // MUL r/m32: EDX:EAX; ZF from the low result (the emulator's flags)
    private void Cmp(uint a, uint b) { Zf = a == b; Cf = a < b; }
    private void MoveBytes(uint to, uint from, uint count) { Array.Copy(ds, from, ds, to, count); Edi = to + count; Esi = from + count; Ecx = 0; }   // REP MOVSB

    /// <summary>FEC6: the state is written (FAB4), then the record 0x99.</summary>
    public void Write()
    {
        world.SaveState(Regs);
        Edx = Key; Call(b => b.FindOrCreate(Edx));
        Edx = 0x1f45; Eax = (Eax & ~0xffu) | ds[0x1972]; ds[Edx] = (byte)Eax;
        Eax = G(0x1cad); P(Edx + 1, Eax); Eax = G(0x1cb1); P(Edx + 5, Eax);
        MoveBytes(Edx + 9, 0x1cb5, 0x10);
        Ecx = 0x19; Call(b => b.Write(Ecx, Edx));
        Edx = 0x1cc5; Ecx = 0x200; Call(b => b.Write(Ecx, Edx));
        Eax = ds[0x6c9]; Ebx = 0x841; Mul32(Ebx); Ecx = Eax; Edx = G(0x3e87); Call(b => b.Write(Ecx, Edx));
        Call(b => b.Finish());
    }

    /// <summary>FF3A..10004: the record 0x99 is read into the globals; a message counter of -1 is kept; then the place of the participant is loaded (3321). [908D] is the flag of the end.</summary>
    public void Read()
    {
        Cmp(G(0x1cad), 0xffffffff); if (!Zf) ds[0x908d] = 0;
        Edx = Key; Call(b => b.Find(Edx));
        Eax = 0x48; if (Cf) { ds[0x908d] = 1; return; }
        Eax = (Eax & ~0xffu) | 0x47; world.Message(Regs);
        Edx = 0x1f45; Ecx = 0x19; Call(b => b.Read(Ecx, Edx));
        Eax = G(Edx + 1); P(0x1cad, Eax); Cmp(Eax, 0xffffffff);
        if (!Zf) { Eax = (Eax & ~0xffu) | ds[Edx]; ds[0x1972] = (byte)Eax; }
        Eax = G(Edx + 5); P(0x1cb1, Eax);
        MoveBytes(0x1cb5, Edx + 9, 0x10);
        Edx = 0x1cc5; Ecx = 0x200; Call(b => b.Read(Ecx, Edx));
        Cf = world.Check(Eax);
        if (Cf) { ds[0x908d] = 1; return; }
        Eax = ds[0x6c9]; Ecx = 0x841; Mul32(Ecx); Ecx = Eax; Edx = G(0x3e87); Call(b => b.Read(Ecx, Edx));
        Call(b => b.Finish());
        Eax = 0x16; uint product = (Eax & 0xff) * ds[0x1972]; Eax = (Eax & ~0xffffu) | (product & 0xffff); Cf = (product >> 8) != 0; Zf = (product & 0xff) == 0;   // MUL r/m8
        Eax = (Eax & ~0xffffu) | BinaryPrimitives.ReadUInt16LittleEndian(ds.AsSpan((int)(Eax + 0x1cdf)));
        BinaryPrimitives.WriteUInt16LittleEndian(ds.AsSpan(0x1f00), (ushort)Eax); P(0x1ca9, 0);
        world.LoadPlace(Regs); ds[0x908d] = 1;
    }
}
