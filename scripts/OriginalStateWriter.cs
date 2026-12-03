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
