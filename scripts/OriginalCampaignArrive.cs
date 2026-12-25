using System;
using System.Buffers.Binary;
namespace Northwind;

/// <summary>The services of the arrival that are not ported here: A758 (a new object: AL army, AH participant, BL template, BH plane; ZF = 1 and EDI the object), AC63 (can the object
/// stand on the cell ECX, EDX: ZF = 1) and 43B0 (occupancy of the object: EAX its offset in the pool, ESI its pointer).</summary>
public interface IArriveWorld { bool Allocate(uint eax, uint ebx, out uint edi); bool Probe(uint eax, uint ebx, uint ecx, uint edx); void Occupy(uint eax, uint esi);
    /// <summary>EXCEPTION of the port (docs/campaign-tour.md): after a search that found nothing, a place the world refused although AC63 takes it. The original has none.</summary>
    bool Refused(out uint x, out uint y) { x = y = 0; return false; } }

/// <summary>The arrival of the objects on the map of destination (LE:1 0x10802..0x10B74, docs/campaign-transition.md): the record (place, 0x22) of the save file gives the resources and
/// the relations of the participant of the player and the objects of every participant, which get a place (10AD2: a search around the position) and a new object; the counters are cleared;
/// the tables of the armies are read from the record of the previous place. Follows the instructions with the registers; verified with tests/fixtures/campaign-arrive.json
/// (tools/verify_campaign_arrive.py).</summary>
public sealed class OriginalCampaignArrive(byte[] ds, ISaveDos dos, IArriveWorld world)
{
    public uint Eax, Ebx, Ecx, Edx, Esi, Edi, Ebp; public bool Cf, Zf, Sf;
    private readonly OriginalSaveContainer _box = new(ds, dos);
    private uint G(uint at) => BinaryPrimitives.ReadUInt32LittleEndian(ds.AsSpan((int)at));
    private void P(uint at, uint v) => BinaryPrimitives.WriteUInt32LittleEndian(ds.AsSpan((int)at), v);
    private void Call(Action<OriginalSaveContainer> f)
    {
        _box.Eax = Eax; _box.Ebx = Ebx; _box.Ecx = Ecx; _box.Edx = Edx; _box.Esi = Esi; _box.Edi = Edi; _box.Cf = Cf; _box.Zf = Zf;
        f(_box);
        Eax = _box.Eax; Ebx = _box.Ebx; Ecx = _box.Ecx; Edx = _box.Edx; Esi = _box.Esi; Edi = _box.Edi; Cf = _box.Cf; Zf = _box.Zf;
    }
    private void MulByte(byte b) => Eax = (Eax & ~0xffffu) | ((Eax & 0xff) * b);   // MUL r/m8: AX = AL * b
    private static uint Lo(uint v, byte b) => (v & ~0xffu) | b;
    private static uint Hi(uint v, byte b) => (v & ~0xff00u) | ((uint)b << 8);

    /// <summary>6885: EBX = DS:6CA + 0x56 * army, EDI = the template of the object ESI, EAX = 0xAB * template.</summary>
    private void Template()
    {
        Eax = (ds[Esi] * 0x56u) & 0xffff; Ebx = Eax + 0x6ca; Eax = Lo(Eax, ds[Esi + 0xe]); Eax = (Eax & ~0xffffu) | ((ds[Esi + 0xe] * 0xabu) & 0xffff); Edi = G(Ebx + 4) + Eax;
    }

    /// <summary>10A1E..10A32: the key (place left, 0x11) of the record whose trees the player takes over; 0 when the leader did not come (the word +3 of the participant in the record 0x22 is 0).</summary>
    public uint TreeKey { get; private set; }
    public void Arrive()
    {
        var stack = new System.Collections.Generic.Stack<uint>();
        Edx = ((uint)ds[0x1cc8] << 24) | ((uint)ds[0x1cc7] << 16) | 0x22; Call(b => b.Find(Edx));
        if (Cf) return;
        Edx = G(0x696); Ecx = 0xf50; Call(b => b.Read(Ecx, Edx));
        Eax = 0xf5; MulByte(ds[0x1972]); Ecx = Eax + 0x97a; Edx = G(0x696) + Eax;
        stack.Push(G(Edx + 1));
        Eax = G(Edx + 0x18); P(Ecx + 0x18, G(Ecx + 0x18) + Eax); Eax++; P(0x1c62, Eax);
        Eax = G(Edx + 0x1c); P(Ecx + 0x1c, G(Ecx + 0x1c) + Eax); Eax++; P(0x1c66, Eax);
        Eax = G(Edx + 0x20); P(Ecx + 0x20, G(Ecx + 0x20) + Eax); Eax++; P(0x1c6a, Eax);
        for (Ebp = 0; Ebp != 0x14; Ebp++)
        {
            Eax = Lo(Eax, ds[Edx + Ebp + 0xcd]);
            if ((byte)Eax == 0) continue;
            uint saved = Ebp;
            for (Ebp = 0; ; )
            {
                if (ds[Ecx + Ebp + 0xcd] == 0) { ds[Ecx + Ebp + 0xcd] = (byte)Eax; break; }
                Ebp++; if (Ebp == 0x14) break;
            }
            Ebp = saved;
        }
        Eax = 0xf5; MulByte(ds[0x1972]); Edx = Eax; Call(b => b.SeekIn(Edx));
        Edi = G(0x696); Edx = Edi; Ecx = 0xf5; Eax = 0; Array.Clear(ds, (int)Edi, 0xf5); Edi += 0xf5; Ecx = 0xf5; Call(b => b.Write(Ecx, Edx));
        Edx = 0xf50; Call(b => b.SeekIn(Edx)); Edx = 0x1f45; Ecx = 0x40; Call(b => b.Read(Ecx, Edx));
        Ecx = ds[0x6c6];
        do
        {
            stack.Push(Ecx); Ebp = G(Ecx * 4 + 0x1f45);
            if (Ebp != 0)
            {
                stack.Push(Ebp); Eax = 0x2000; ulong product = (ulong)Eax * Ecx; Eax = (uint)product; Edx = (uint)(product >> 32);
                Edx = Eax + 0xf90; Call(b => b.SeekIn(Edx));
                Edx = G(0x696); Ecx = 0x2000; Esi = Edx + Ecx; Call(b => b.Read(Ecx, Edx));
                Ebp = stack.Pop(); Esi -= Ebp;
                do
                {
                    stack.Push(Ebp); Template(); P(0x1c49, Edi); Eax = G(Edi + 3); ds[0x273f] = (byte)Eax; ds[0x2740] = (byte)(Eax >> 8);
                    Eax = G(0x18e6) - 0x40; if (G(Esi + 4) > Eax) { P(Esi + 4, G(Esi + 4) & 0x10); P(Esi + 4, G(Esi + 4) + Eax); }
                    Eax = G(0x18ea) - 0x40; if (G(Esi + 8) > Eax) { P(Esi + 8, G(Esi + 8) & 0x10); P(Esi + 8, G(Esi + 8) + Eax); }
                    bool skip = false;
                    if ((G(Edi + 0x40) & 0x40000) == 0)
                    {
                        Ecx = G(Esi + 4); Edx = G(Esi + 8); Eax = Hi(Eax, ds[Esi]); Eax = Lo(Eax, ds[Esi + 0xe]);
                        Ebx = Lo(Ebx, (byte)(ds[Edi + 0x77] & 3)); stack.Push(Esi); FindPlace(); Esi = stack.Pop();
                        if (!Zf) skip = true; else { P(Esi + 4, Ecx); P(Esi + 8, Edx); }
                    }
                    if (!skip)
                    {
                        Edi = G(0x1c49); Eax = Lo(Eax, ds[Esi]); Eax = Hi(Eax, ds[Esi + 3]); Ebx = Lo(Ebx, ds[Esi + 0xe]); Ebx = Hi(Ebx, (byte)(ds[Edi + 0x77] & 3));
                        stack.Push(0); Zf = world.Allocate(Eax, Ebx, out var created); if (Zf) Edi = created; Eax = stack.Pop();
                        if (Zf)
                        {
                            Eax = G(Edi + 0x10); Edx = G(0x1c49); Ecx = ds[Edx]; uint old = Esi, fresh = Edi;
                            for (uint i = 0; i < Ecx; i++) ds[fresh + i] = ds[old + i];
                            Esi = fresh + 0; Edi = fresh + Ecx; Esi = fresh; Ecx = 0;
                            P(Esi + 0x10, Eax); ds[Esi + 0x14] = 0x80;
                            if ((G(Edx + 0x40) & 0x40000) == 0) { Eax = Esi - G(0x6aa); world.Occupy(Eax, Esi); }
                            Esi = old;
                            Zf = true;
                        }
                    }
                    Ebp = stack.Pop(); Edi = G(0x1c49); Eax = ds[Edi]; Esi += Eax; Ebp -= Eax;
                } while (Ebp != 0);
            }
            Ecx = stack.Pop(); Ecx--;
        } while ((int)Ecx >= 0);
        Edx = 0xf50; Call(b => b.SeekIn(Edx)); Edi = 0x1f45; Edx = Edi; Ecx = 0x10; Eax = 0; Array.Clear(ds, (int)Edi, 0x40); Edi += 0x40; Ecx = 0x40; Call(b => b.Write(Ecx, Edx));
        Call(b => b.Finish());
        Edx = stack.Pop();
        Zf = (Edx & 0xffff0000u) == 0; if (Zf) return;
        Edx <<= 16; Edx = (Edx & ~0xffffu) | 0x11; TreeKey = Edx; Call(b => b.Find(Edx));
        if (Cf) return;
        Edx = 0; Ecx = 0xf9d; Edx = G(0x696); Esi = Edx; Call(b => b.Read(Ecx, Edx));
        Eax = ds[Esi + 0x22]; MulByte(ds[Esi + 0x23]); Ebx = Eax; Ebx <<= 4; Ebx += Eax;
        Eax = ds[Esi + 0x2c]; Eax <<= 16; Ebx += Eax; Eax = ds[Esi + 0x2c]; Edx = 0x2000; Eax *= Edx; Ebx += Eax; Ebx += 0x8f9d;
        Eax = ds[Esi + 0x2e]; Edx = 0x1a35; Eax *= Edx; Edx = Eax + Ebx; Call(b => b.SeekIn(Edx));
        Ebp = 0x6ca; Eax = ds[0x6c7];
        do
        {
            stack.Push(Eax); Ecx = G(Ebp) - G(Ebp + 0x51); Edx = G(0x696); Call(b => b.Read(Ecx, Edx));
            Eax = ds[0x1972]; Edi = G(Ebp + Eax * 4 + 0x15); Esi = Edi - G(Ebp + 0x51) + G(0x696); Ecx = G(Ebp + 0x15) - G(Ebp + 0x19);
            for (uint i = 0; i < Ecx; i++) ds[Edi + i] = ds[Esi + i];
            Esi += Ecx; Edi += Ecx; Ecx = 0;
            Eax = stack.Pop(); Ebp += 0x56; Eax--;
        } while (Eax != 0);
        Zf = true;
    }

    /// <summary>10AD2: a free place for the object (AL template, AH army, BL plane) around the position ECX, EDX: rings of growing radius BH, the random offsets 9E41/9E55 from the table
    /// DS:297E (the counters DS:19EB, 19EC); ZF = 1 found (ECX, EDX the place).</summary>
    private void FindPlace()
    {
        var s = new System.Collections.Generic.Stack<uint>();
        s.Push(Eax); s.Push(Ebx);
        { uint ecx = Ecx; Ecx = Lo(Ecx, (byte)Eax); Eax &= 0xffff; Eax = Lo(Eax, 0x56); MulByte((byte)(Eax >> 8)); Ebx = Eax + 0x6ca; Eax = Lo(Eax, 0xab); MulByte((byte)Ecx); Edi = G(Ebx + 4) + Eax; Ecx = ecx; }
        Eax = Lo(Eax, ds[Edi + 3]); Eax = Lo(Eax, (byte)(((byte)Eax) << 4)); Eax &= 0x10; Ecx &= 0xffffffe0u; Ecx += Eax;
        Eax = Lo(Eax, ds[Edi + 4]); Eax = Lo(Eax, (byte)(((byte)Eax) << 4)); Eax &= 0x10; Edx &= 0xffffffe0u; Edx += Eax;
        uint baseX = Ecx, baseY = Edx; s.Push(Ecx); s.Push(Edx);
        Ebx = Hi(Ebx, 1);
        for (; ; )
        {
            Eax = 0; Eax = Lo(Eax, (byte)(Ebx >> 8)); MulByte((byte)(Ebx >> 8));
            if ((byte)(Eax >> 8) != 0) { Zf = false; break; }
            Ebx = Lo(Ebx, (byte)Eax);
            for (; ; )
            {
                s.Push(Ebx);
                byte bh = (byte)(Ebx >> 8);
                Eax = 0; Eax = Lo(Eax, ds[ds[0x19eb] + 0x297eu]); ds[0x19eb]++;
                MulByte(bh); byte half = (byte)(bh >> 1); byte ah = (byte)(((Eax >> 8) - half) & 0xff); Eax = Hi(Eax, ah);   // AL = BH >> 1 then AH -= AL
                Edx = (uint)((int)(sbyte)ah << 5) + baseY;
                Eax = 0; Eax = Lo(Eax, ds[ds[0x19ec] + 0x297eu]); ds[0x19ec]++;
                MulByte(bh); bh >>= 1; Ebx = Hi(Ebx, bh); ah = (byte)(((Eax >> 8) - bh) & 0xff); Eax = Hi(Eax, ah);
                Ecx = (uint)((int)(sbyte)ah << 5) + baseX;
                Cmp(Ecx, 0x20);
                if (!(Ecx < 0x20))
                {
                    uint limit = G(0x18e6) - 0x20; Cmp(Ecx, limit);
                    if (!(Ecx >= limit))
                    {
                        Cmp(Edx, 0x20);
                        if (!(Edx < 0x20))
                        {
                            limit = G(0x18ea) - 0x20; Cmp(Edx, limit);
                            if (!(Edx >= limit))
                            {
                                uint ebxPlane = s.ToArray()[3], eaxIn = s.ToArray()[4];
                                Ebx = ebxPlane; Eax = eaxIn; Zf = world.Probe(Eax, Ebx, Ecx, Edx);
                            }
                        }
                    }
                }
                Ebx = s.Pop();
                if (Zf) { Finish(s); return; }
                byte bl = (byte)(Ebx - 1); Ebx = Lo(Ebx, bl);
                if (bl == 0) break;
            }
            Ebx = Hi(Ebx, (byte)((Ebx >> 8) + 1));
        }
        if (world.Refused(out uint x, out uint y)) { Ecx = x; Edx = y; Zf = true; }   // nobody is lost because of the exception
        Finish(s);
    }
    private void Cmp(uint a, uint b) { Zf = a == b; }
    private void Finish(System.Collections.Generic.Stack<uint> s) { s.Pop(); s.Pop(); Ebx = s.Pop(); Eax = s.Pop(); }
}
