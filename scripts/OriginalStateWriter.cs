using System;
using System.Buffers.Binary;
namespace Northwind;

/// <summary>The service of the state record that is not ported here: 10CA0 (the snapshot of the running mission into its region of the campaign, <see cref="OriginalCampaignRegions.Snapshot"/>).</summary>
public interface IStateWorld { void Snapshot(SlotRegs r); }

/// <summary>The writer of the state record 0x11 of the save file (LE:1 FAB4..FC62, docs/state-record.md): after the snapshot of the campaign (10CA0) the record is the header of 0F9Dh bytes (at [696]: 19 bytes of
/// DS:9099 and FFh, 13 of DS:180, the participants 0F50h of DS:97A, the place and the sizes of the map, the cameras, the random generators and the counters), then the fog (w*w), the table of the cells (4*w*w),
/// the three planes of occupancy (12*w*w), the pool of the objects ([6C6] segments of 10000h), the routes ([6C6]*2000h), 8000h bytes, the participants ([6C8] of 1A35h) and the tables of the armies ([6C7] of [+0]-[+51h]).
/// The key is (place y &lt;&lt; 24 | place x &lt;&lt; 16 | 11h). Follows the instructions with the registers and flags; verified with tests/fixtures/state-writer.json (tools/verify_state_writer.py).</summary>
public sealed class OriginalStateWriter(byte[] ds, ISaveDos dos, IStateWorld world)
{
    public uint Eax, Ebx, Ecx, Edx, Esi, Edi, Ebp; public bool Cf, Zf;
    private readonly OriginalSaveContainer _box = new(ds, dos);
    private uint G(uint at) => BinaryPrimitives.ReadUInt32LittleEndian(ds.AsSpan((int)at));
    private void P(uint at, uint v) => BinaryPrimitives.WriteUInt32LittleEndian(ds.AsSpan((int)at), v);
    private void Call(Action<OriginalSaveContainer> f)
    {
        _box.Eax = Eax; _box.Ebx = Ebx; _box.Ecx = Ecx; _box.Edx = Edx; _box.Esi = Esi; _box.Edi = Edi; _box.Cf = Cf; _box.Zf = Zf;
        f(_box);
        Eax = _box.Eax; Ebx = _box.Ebx; Ecx = _box.Ecx; Edx = _box.Edx; Esi = _box.Esi; Edi = _box.Edi; Cf = _box.Cf; Zf = _box.Zf;
    }
    private void MoveBytes(uint to, uint from, uint count) { Array.Copy(ds, from, ds, to, count); Edi = to + count; Esi = from + count; Ecx = 0; }   // REP MOVSB
    private void Write(uint at, uint count) { Edx = at; Ecx = count; Call(b => b.Write(Ecx, Edx)); }

    public void Write()
    {
        world.Snapshot(new SlotRegs(Eax, Ebx, Ecx, Edx, Esi, Edi));
        Edx = G(0x696);
        MoveBytes(Edx, 0x9099, 0x13); ds[Edi] = 0xff;
        MoveBytes(Edx + 0x14, 0x180, 0xd);
        MoveBytes(Edx + 0x4d, 0x97a, 0xf50);
        ds[Edx + 0x21] = ds[0x1ec5]; ds[Edx + 0x22] = (byte)G(0x18de); ds[Edx + 0x23] = (byte)G(0x18e2); P(Edx + 0x24, G(0x190e)); P(Edx + 0x28, G(0x1912));
        ds[Edx + 0x2c] = ds[0x6c6]; ds[Edx + 0x2d] = ds[0x6c7]; ds[Edx + 0x2e] = ds[0x6c8]; P(Edx + 0x2f, G(0x1ca9)); P(Edx + 0x33, G(0x3cda));
        Eax = (Eax & ~0xffu) | ds[0x19ec];
        for (uint i = 0; i < 5; i++) ds[Edx + 0x37 + i] = ds[0x19e8 + i];
        MoveBytes(Edx + 0x3c, 0x1c8e, 9); MoveBytes(Edx + 0x45, 0x1c97, 8);
        Edx = ((uint)ds[0x1cc8] << 24) | ((uint)ds[0x1cc7] << 16) | 0x11;
        Call(b => b.FindOrCreate(Edx));
        Write(G(0x696), 0xf9d);
        uint width = G(0x18de); Eax = width; Eax = (Eax & ~0xffffu) | ((width & 0xff) * (width & 0xff) & 0xffff);   // MUL r/m8: AX = AL * [18DE]
        Ecx = Eax; Write(G(0x18da), Ecx);
        Ecx *= 4; Write(G(0x18ee), Ecx);
        Ecx += Ecx * 2; Write(G(0x18ce), Ecx);
        Write(G(0x6aa), (uint)ds[0x6c6] << 16);
        Eax = ds[0x6c6] * 0x2000u; Edx = 0x2000; Ecx = Eax; Write(G(0x6b6), Ecx);
        Write(G(0x6b2), 0x8000);
        Eax = ds[0x6c8] * 0x1a35u; Ecx = Eax; Write(G(0x6ba), Ecx);
        Esi = 0x6ca; Edi = ds[0x6c7];
        do { Edx = G(Esi + 0x51); Ecx = G(Esi); Ecx -= Edx; Write(Edx, Ecx); Esi += 0x56; Edi--; Zf = Edi == 0; } while (!Zf);
        Call(b => b.Finish());
    }
}

/// <summary>The services of the reader that are not ported here: 15501 (a message, AL its number) and 2D9E (the load of the files of the map after the number [1EC5]: true = CF, an error).</summary>
public interface IStateReadWorld { void Message(SlotRegs r); bool LoadMap(SlotRegs r); }

/// <summary>The reader of the state record 0x11 (LE:1 FC63..FEC5, docs/state-record.md): the mirror of <see cref="OriginalStateWriter"/>. The record of the place ([1CC8], [1CC7]) is found (else CF, EAX = 48h),
/// the first 4Dh bytes of the header are read to DS:1F45, the place [1EC5] is taken and its number written as two digits into the name of the map ([196]), the map is loaded (2D9E); the cameras, the time and the
/// counters are restored, the sizes of the map and the numbers of the segments, tables and participants must agree with the current ones (else CF, EAX = 49h), then the rest of the header, the participants
/// (16 copies of 0ECh bytes into DS:97A, the counters [1C62..1C6A] from the participant [1972] plus one), the fog, the cells, the planes, the pool, the routes, 8000h bytes ([19E0] its end - 21h), the participants and the
/// tables of the armies are read. Verified with tests/fixtures/state-reader.json (tools/verify_state_reader.py).</summary>
public sealed class OriginalStateReader(byte[] ds, ISaveDos dos, IStateReadWorld world)
{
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
    private void Cmp(uint a, uint b) { Zf = a == b; Cf = a < b; }
    private static uint Lo(uint v, byte b) => (v & ~0xffu) | b;
    private void MoveBytes(uint to, uint from, uint count) { Array.Copy(ds, from, ds, to, count); Edi = to + count; Esi = from + count; Ecx = 0; }
    private void Read(uint at, uint count) { Edx = at; Ecx = count; Call(b => b.Read(Ecx, Edx)); }
    private bool Fail() { Cf = true; return false; }   // STC at FEC4

    /// <summary>Returns true when the state is read (EAX = 0, CF = 0); false with CF = 1 otherwise.</summary>
    public bool Read()
    {
        Edx = ((uint)ds[0x1cc8] << 24) | ((uint)ds[0x1cc7] << 16) | 0x11; Call(b => b.Find(Edx));
        Eax = 0x48; if (Cf) return Fail();
        Eax = Lo(Eax, 0x4c); world.Message(Regs);
        Read(0x1f45, 0x4d);
        Eax = Lo(Eax, ds[0x1f66]); ds[0x1ec5] = (byte)Eax; ds[0x1ec6] = 0;
        Ebx = 0x3a2f;
        do { Ebx = (Ebx & ~0xffu) | ((Ebx + 1) & 0xff); byte al = (byte)Eax; Cf = al < 10; Eax = Lo(Eax, (byte)(al - 10)); } while (!Cf);
        int sum = (byte)(Ebx >> 8) + (byte)Eax; Ebx = (Ebx & ~0xff00u) | ((uint)(byte)sum << 8); Cf = sum > 255; Zf = (byte)sum == 0;   // ADD BH, AL
        System.Buffers.Binary.BinaryPrimitives.WriteUInt16LittleEndian(ds.AsSpan(0x196), (ushort)Ebx);
        Cf = world.LoadMap(Regs); if (Cf) return Fail();
        Esi = 0x1f45;
        Eax = G(Esi + 0x24); P(0x190e, Eax); P(0x1906, Eax >> 5); Eax = G(Esi + 0x28); P(0x1912, Eax); P(0x190a, Eax >> 5);
        Eax = G(Esi + 0x2f); P(0x1ca9, Eax); Eax = G(Esi + 0x33); P(0x3cda, Eax);
        for (uint i = 0; i < 5; i++) ds[0x19e8 + i] = ds[Esi + 0x37 + i];
        Eax = Lo(Eax, ds[Esi + 0x3b]);
        MoveBytes(0x1c8e, 0x1f81, 9); MoveBytes(0x1c97, 0x1f8a, 8);
        Esi = 0x1f45; Eax = 0x49;
        Ebx = ds[Esi + 0x22]; Cmp(Ebx, G(0x18de)); if (!Zf) return Fail();
        Ebx = ds[Esi + 0x23]; Cmp(Ebx, G(0x18e2)); if (!Zf) return Fail();
        Ebx = Lo(Ebx, ds[Esi + 0x2c]); Cmp((byte)Ebx, ds[0x6c6]); if (!Zf) return Fail();
        Ebx = Lo(Ebx, ds[Esi + 0x2d]); Cmp((byte)Ebx, ds[0x6c7]); if (!Zf) return Fail();
        Ebx = Lo(Ebx, ds[Esi + 0x2e]); Cmp((byte)Ebx, ds[0x6c8]); if (!Zf) return Fail();
        Read(G(0x696), 0xf50);
        Edi = 0x97a; Esi = G(0x696); Eax = Lo(Eax, 0x10);
        do { Edi += 9; Esi += 9; MoveBytes(Edi, Esi, 0xec); Eax = Lo(Eax, (byte)(Eax - 1)); } while ((byte)Eax != 0);
        Eax = 0xf5 * (uint)ds[0x1972]; Esi = Eax + 0x97a;
        P(0x1c62, G(Esi + 0x18) + 1); P(0x1c66, G(Esi + 0x1c) + 1); P(0x1c6a, G(Esi + 0x20) + 1);
        Ebx = G(0x3cfc);
        uint width = G(0x18de); Eax = width; Eax = (Eax & ~0xffffu) | ((width & 0xff) * (width & 0xff) & 0xffff);
        Ecx = Eax; Read(G(0x18da), Ecx);
        Ecx *= 4; Read(G(0x18ee), Ecx);
        Ecx += Ecx * 2; Read(G(0x18ce), Ecx);
        Read(G(0x6aa), (uint)ds[0x6c6] << 16);
        Eax = ds[0x6c6] * 0x2000u; Edx = 0x2000; Ecx = Eax; Read(G(0x6b6), Ecx);
        Edx = G(0x6b2); Ecx = 0x8000; Eax = Edx + Ecx - 0x21; P(0x19e0, Eax); Read(Edx, Ecx);
        Eax = ds[0x6c8] * 0x1a35u; Ecx = Eax; Read(G(0x6ba), Ecx);
        Esi = 0x6ca; Edi = ds[0x6c7];
        do { Edx = G(Esi + 0x51); Ecx = G(Esi); Ecx -= Edx; Read(Edx, Ecx); Esi += 0x56; Edi--; Zf = Edi == 0; } while (!Zf);
        Call(b => b.Finish());
        Eax = 0; Cf = false; Zf = true;
        return true;
    }
}
