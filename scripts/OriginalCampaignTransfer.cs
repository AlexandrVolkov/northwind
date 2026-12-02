using System;
using System.Buffers.Binary;
namespace Northwind;

/// <summary>The effects of the send that are not ported here: 9A8E (the object leaves the world: ESI the object, EAX) and 43B0 (the occupancy of its cells: EAX = 0, ESI the object).</summary>
public interface ITransferWorld { void LeaveWorld(uint esi, uint eax); void ClearOccupancy(uint esi, uint eax); }

/// <summary>The send of an object to another map of the campaign (LE:1 0x103EC..0x10798, docs/campaign-transition.md): the object image goes into the segment of its participant in
/// the record (place, 0x22) of the save file, and the leader of the player also takes half of the resources. Follows the instructions of the function with the registers; the memory is the
/// flat data memory of the original (DS = 0): the pointer of the buffer DS:696, the template table DS:6CA, the staging object DS:2139. Verified with tests/fixtures/campaign-transfer.json
/// (tools/verify_campaign_transfer.py).</summary>
public sealed class OriginalCampaignTransfer(byte[] ds, ISaveDos dos, ITransferWorld world)
{
    public uint Eax, Ebx, Ecx, Edx, Esi, Edi, Ebp; public bool Cf, Zf, Sf;
    private readonly OriginalSaveContainer _box = new(ds, dos);
    private uint G(uint at) => BinaryPrimitives.ReadUInt32LittleEndian(ds.AsSpan((int)at));
    private void P(uint at, uint v) => BinaryPrimitives.WriteUInt32LittleEndian(ds.AsSpan((int)at), v);
    private ushort G16(uint at) => BinaryPrimitives.ReadUInt16LittleEndian(ds.AsSpan((int)at));
    private void P16(uint at, ushort v) => BinaryPrimitives.WriteUInt16LittleEndian(ds.AsSpan((int)at), v);

    private void Call(Action<OriginalSaveContainer> f)
    {
        _box.Eax = Eax; _box.Ebx = Ebx; _box.Ecx = Ecx; _box.Edx = Edx; _box.Esi = Esi; _box.Edi = Edi; _box.Cf = Cf; _box.Zf = Zf;
        f(_box);
        Eax = _box.Eax; Ebx = _box.Ebx; Ecx = _box.Ecx; Edx = _box.Edx; Esi = _box.Esi; Edi = _box.Edi; Cf = _box.Cf; Zf = _box.Zf;
    }
    private void Int21()
    {
        var r = new DosRegs { Eax = Eax, Ebx = Ebx, Ecx = Ecx, Edx = Edx, Cf = Cf };
        dos.Int21(r, ds); Eax = r.Eax; Ebx = r.Ebx; Ecx = r.Ecx; Edx = r.Edx; Cf = r.Cf;
    }
    private void AhIs(byte ah) => Eax = (Eax & ~0xff00u) | ((uint)ah << 8);
    private void MulByte(byte b) { Eax = (Eax & ~0xffffu) | ((Eax & 0xff) * b); }   // MUL r/m8: AX = AL * b

    /// <summary>6885: EBX = DS:6CA + 0x56 * army, EDI = the template (pointer at +4 of the army entry, 0xAB per template), EAX = 0xAB * template.</summary>
    private void Template()
    {
        Eax = ds[Esi]; Eax = (Eax & ~0xffffu) | (ds[Esi] * 0x56u & 0xffff); Ebx = Eax + 0x6ca;
        Eax = (Eax & ~0xffu) | ds[Esi + 0xe]; Eax = (Eax & ~0xffffu) | (ds[Esi + 0xe] * 0xabu & 0xffff);
        Edi = G(Ebx + 4) + Eax;
    }

    /// <summary>36F0: opens the file named at EDX, EAX = its size (DX:AX of the seek to the end), closes it; CF = 1 when it cannot be opened.</summary>
    private void FileSize()
    {
        Eax = (Eax & ~0xffffu) | 0x3d00; Int21(); if (Cf) return;
        uint name = Edx; Ebx = Eax; Eax = (Eax & ~0xffffu) | 0x4202; Ecx = 0; Edx = 0; Int21();
        Edx <<= 16; Edx = (Edx & ~0xffffu) | (Eax & 0xffff); uint size = Edx;
        Edx = 0; AhIs(0x42); Eax &= ~0xffu; Int21(); AhIs(0x3e); Int21(); Eax = size; Edx = name;
    }

    /// <summary>The send of the object ESI (the pointer into the pool) to the map (CL, CH) at the position (EAX, EBX); AL = 0 sent, 0xFF not sent.</summary>
    public void Send(uint esi, byte cl, byte ch, uint eax, uint ebx)
    {
        Esi = esi; Ecx = (Ecx & ~0xffffu) | cl | ((uint)ch << 8); Eax = eax; Ebx = ebx; uint obj = esi;
        if (cl >= ds[0x1cc5] || ch >= ds[0x1cc6]) { Exit(obj); return; }
        ds[0x1f00] = cl; ds[0x1f01] = ch;
        uint savedEax = Eax, savedEbx = Ebx;
        Template(); Edx = Edi; Ecx = ds[Edx]; Edi = 0x2139;
        for (uint i = 0; i < Ecx; i++) ds[Edi + i] = ds[Esi + i];
        Esi += Ecx; Edi += Ecx; Ecx = 0;
        Ebx = savedEbx; Eax = savedEax; Esi = 0x2139; P(Esi + 4, Eax); P(Esi + 8, Ebx);
        Eax = 0;
        if ((G(Edx + 0x40) & 0x40000) == 0) { ds[Esi + 0x14] = 0; ds[Esi + 0x15] = 0; ds[Esi + 0x1b] = 0; P(Esi + 0x1c, Eax); ds[Esi + 0x2d] = 0; ds[Esi + 0x24] = 0; }
        Edx = Key(0x11); Call(b => b.Find(Edx));
        if (!Cf)
        {
            Edx = G(0x696); Edi = Edx; Ecx = 0xf9d; Call(b => b.Read(Ecx, Edx));
            Esi = obj; Eax = 0xf5; MulByte(ds[Esi + 3]);
            uint a = G(Edi + Eax + 0x56), b2 = G(Edi + Eax + 0x5b);
            Eax = ds[Edi + 0x22]; MulByte(ds[Edi + 0x23]);
            Edx = Eax; Edx <<= 4; Edx += Eax; Edx += 0xf9d; Eax = ds[Esi + 3]; Eax <<= 16; uint segment = Eax; Edx += Eax;
            Call(b => b.SeekIn(Edx));
            Ecx = 0x10000; Edx = Edi; Call(b => b.Read(Ecx, Edx)); Call(b => b.Finish());
            Eax = segment; Esi = b2; Ebp = a; Esi -= Eax; Ebp -= Eax; Ebp += G(0x696); Esi += G(0x696); Edx = 0;
            while (Esi != Ebp)
            {
                Eax = G(Esi + 0x10); Esi += Eax; Edx += 0x31;
                if (Eax <= 0x62) Edx = Edx + Eax - 0x31;
            }
            Eax = Edx;
        }
        else
        {
            Ebx = ds[0x1f00]; Eax = ds[0x1f01]; MulByte(ds[0x1cc5]); Eax += Ebx; Eax = (Eax & ~0xffu) | ds[Eax + 0x1e2b];
            Ebx = 0x3a2f; bool borrow;
            do { Ebx = (Ebx & ~0xffu) | ((Ebx + 1) & 0xff); borrow = (Eax & 0xff) < 0xa; Eax = (Eax & ~0xffu) | ((Eax - 0xa) & 0xff); } while (!borrow);
            Ebx = (Ebx & ~0xff00u) | ((((Ebx >> 8) + Eax) & 0xff) << 8);
            Edx = 0x190; P16(Edx + 6, (ushort)Ebx); Eax = 0x3d00; Int21();
            if (Cf) { Exit(obj); return; }
            Ebx = Eax; Edx = G(0x696); Ecx = 0x400; AhIs(0x3f); Int21(); AhIs(0x3e); Int21();
            Eax = ds[Edx + 1]; Edx = Edx + Eax + 0xf; Esi = obj; Eax = 0x72; MulByte(ds[Esi + 3]); Edx = Edx + Eax + 2;
            FileSize();
            if (Cf) { Exit(obj); return; }
        }
        Ebx = 0x10000 - Eax; uint free = Ebx;
        uint key22 = Key(0x22); Edx = key22; Call(b => b.Find(Edx)); Edx = key22;
        if (Cf)
        {
            Call(b => b.Create(Edx));
            Edi = G(0x696); Edx = Edi; Eax = 0; Array.Clear(ds, (int)Edi, 0x3d5 * 4); Ecx = 0; Edi += 0x3d5 * 4; Ecx = 0xf50; Call(b => b.Write(Ecx, Edx));
            Edi = G(0x696); Eax = 0; Array.Clear(ds, (int)Edi, 0x800 * 4); Edi += 0x800 * 4; Ecx = 0; Edi = ds[0x6c6];
            do { Edx = G(0x696); Ecx = 0x2000; Call(b => b.Write(Ecx, Edx)); Edi--; } while (Edi != 0);
            Edx = 0x1f45; Ecx = 0x40; Call(b => b.Write(Ecx, Edx)); Edx = 0; Call(b => b.SeekIn(Edx));
        }
        Edx = 0xf50; Call(b => b.SeekIn(Edx)); Edx = 0x1f45; Ecx = 0x40; Call(b => b.Read(Ecx, Edx));
        Esi = obj; Template(); Eax = free;
        Ebx = ds[Esi + 3]; Edx = 0x2000 - G(Ebx * 4 + 0x1f45);
        if (Edx <= Eax) Eax = Edx;
        Edx = G(Edi + 0x40);
        if (((Edx >> 8) & 0xf) != 0xf) { bool borrow2 = Eax < 0x100; Eax -= 0x100; if (borrow2) { Call(b => b.Finish()); Exit(obj); return; } }
        Esi = 0x2139; Ecx = ds[Edi]; P(Ebx * 4 + 0x1f45, G(Ebx * 4 + 0x1f45) + Ecx);
        if (G(Ebx * 4 + 0x1f45) > Eax) { Call(b => b.Finish()); Exit(obj); return; }
        Eax = 0x2000 * Ebx; Edx = 0; Eax += 0x2000; Eax -= G(Ebx * 4 + 0x1f45); Edx = Eax + 0xf90; Call(b => b.SeekIn(Edx));
        Edx = Esi; Ecx = ds[Edi]; Call(b => b.Write(Ecx, Edx)); Edx = 0xf50; Call(b => b.SeekIn(Edx)); Edx = 0x1f45; Ecx = 0x40; Call(b => b.Write(Ecx, Edx));
        Eax = G(Edi + 0x40);
        if (((Eax >> 8) & 0xf) == 0xf)
        {
            Eax = 0x16; MulByte(ds[0x1972]); Ebx = (Ebx & ~0xffffu) | G16(0x1f00); P16(Eax + 0x1cdf, (ushort)Ebx);
            Eax = (Eax & ~0xffu) | ds[0x1972];
            if ((byte)Eax == ds[Esi + 3])
            {
                Eax = 0xf5; MulByte(ds[0x1972]); Esi = Eax + 0x97a; Edi = G(0x696); Ecx = 0xf5;
                for (uint i = 0; i < Ecx; i++) ds[Edi + i] = ds[Esi + i];
                Esi += Ecx; Edi += Ecx; Ecx = G(0x696);
                P(Ecx + 0x18, G(Ecx + 0x18) >> 1); P(Ecx + 0x1c, G(Ecx + 0x1c) >> 1); P(Ecx + 0x20, G(Ecx + 0x20) >> 1);
                Eax = G(0x1cc7) | 0xffff0000u; P(Ecx + 1, Eax);
                Eax = 0xf5; MulByte(ds[0x1972]); Edx = Eax; Call(b => b.SeekIn(Edx)); Edx = G(0x696); Ecx = 0xf5; Call(b => b.Write(Ecx, Edx));
                Eax = 0xf5; MulByte(ds[0x1972]); Ecx = Eax + 0x97a;
                P(Ecx + 0x18, G(Ecx + 0x18) >> 1); P(Ecx + 0x1c, G(Ecx + 0x1c) >> 1); P(Ecx + 0x20, G(Ecx + 0x20) >> 1);
                for (Ebp = 0; Ebp != 0x14; Ebp++) ds[Ecx + Ebp + 0xcd] = 0;
                ds[0x1ec6] = 1;
            }
        }
        Call(b => b.Finish());
        Esi = obj; Template();
        if ((G(Edi + 0x40) & 0x40000) == 0)
        {
            world.LeaveWorld(Esi, Eax); Eax = 0; world.ClearOccupancy(Esi, Eax);
            P16(Esi + 0x17, (ushort)(G16(Esi + 0x17) & 0xfd7f)); P16(Esi + 0x17, (ushort)(G16(Esi + 0x17) | 0x280)); ds[Esi + 0x19] = 0;
        }
        Eax &= ~0xffu; Zf = true; Cf = false; Sf = false; Esi = obj;
    }

    private uint Key(uint kind) => ((uint)ds[0x1f01] << 24) | ((uint)ds[0x1f00] << 16) | kind;
    private void Exit(uint obj) { Eax |= 0xff; Zf = false; Cf = false; Sf = true; Esi = obj; }
}
