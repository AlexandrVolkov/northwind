using System.Buffers.Binary;
namespace Northwind;

/// <summary>The registers of a DOS call (int 21h): the function is AH, the file functions use EBX the handle, ECX the count, EDX the buffer or the offset.</summary>
public sealed class DosRegs { public uint Eax, Ebx, Ecx, Edx; public bool Cf; }

/// <summary>The DOS services of the container of the saves (open 3Dh, create 3Ch, close 3Eh, read 3Fh, write 40h, seek 42h); the file name is DS:2B8.</summary>
public interface ISaveDos { void Int21(DosRegs r, byte[] ds); }

/// <summary>The save container of the original (LE:1 F8E1..FA88, docs/save-format.md): a file of records (size, key, data) after the count; the globals DS:3CFC handle, 3D00 cursor in the record,
/// 3D04 offset of the header of the record, 3D08 size, 3D0C key, 3D10 count. Each method follows the instructions of one function, with the registers and the flags it leaves
/// (tests/fixtures/save-container.json, tools/verify_save_container.py).</summary>
public sealed class OriginalSaveContainer(byte[] ds, ISaveDos dos)
{
    public const int Handle = 0x3cfc, Cursor = 0x3d00, HeaderAt = 0x3d04, Size = 0x3d08, Key = 0x3d0c, Count = 0x3d10, Name = 0x2b8;
    public uint Eax, Ebx, Ecx, Edx, Esi, Edi; public bool Cf, Zf;
    private uint G(int at) => BinaryPrimitives.ReadUInt32LittleEndian(ds.AsSpan(at));
    private void P(int at, uint v) => BinaryPrimitives.WriteUInt32LittleEndian(ds.AsSpan(at), v);
    private void AhIs(byte ah) => Eax = (Eax & ~0xff00u) | ((uint)ah << 8);
    private void AlIs(byte al) => Eax = (Eax & ~0xffu) | al;
    private void Int()
    {
        var r = new DosRegs { Eax = Eax, Ebx = Ebx, Ecx = Ecx, Edx = Edx, Cf = Cf };
        dos.Int21(r, ds); Eax = r.Eax; Ebx = r.Ebx; Ecx = r.Ecx; Edx = r.Edx; Cf = r.Cf;
    }
    private void Shl16() { Cf = ((Edx >> 16) & 1) != 0; Edx <<= 16; Zf = Edx == 0; }   // SHL EDX, 16
    private void Shr16() { Cf = ((Ecx >> 15) & 1) != 0; Ecx >>= 16; Zf = Ecx == 0; }   // SHR ECX, 16
    private void Seek(byte mode) { Eax = 0x4200u | mode; Int(); }

    /// <summary>F8E1: the record with the key EDX; found: the cursor 0 and ZF = 1, not found or no file: CF = 1.</summary>
    public void Find(uint key)
    {
        Edx = key; uint pushed = Edx;
        Edx = Name; AhIs(0x3d); AlIs(2); Int(); Esi = pushed;
        if (Cf) return;
        P(Handle, Eax); Ebx = Eax; Edx = Count; Ecx = 4; AhIs(0x3f); Int();
        Edi = G(Count); Zf = Edi == 0; Cf = false;
        if (Zf) { Close(); return; }
        P(HeaderAt, 4);
        for (; ; )
        {
            Edx = Size; Ecx = 8; AhIs(0x3f); Int();
            Zf = G(Key) == Esi; Cf = G(Key) < Esi;
            if (Zf) { Eax = 0; P(Cursor, 0); Cf = false; Zf = true; return; }
            Edi--; Zf = Edi == 0;
            if (Zf) { Close(); return; }
            Ecx = G(Size); Edx = Ecx & 0xffff; Shr16(); Seek(1); Shl16(); Edx = (Edx & ~0xffffu) | (Eax & 0xffff);
            P(HeaderAt, Edx);
        }
    }
    private void Close() { Ebx = G(Handle); AhIs(0x3e); Int(); Cf = true; }   // F95B: close and STC

    /// <summary>F967: back to the header of the record, the 8 bytes (size, key) are written, the file is closed.</summary>
    public void Finish()
    {
        Ebx = G(Handle); Ecx = G(HeaderAt); Edx = Ecx & 0xffff; Shr16(); Seek(0); 
        if (!Cf) { Edx = Size; Ecx = 8; AhIs(0x40); Int(); }
        AhIs(0x3e); Int();
    }

    /// <summary>F995: reads ECX bytes into the buffer EDX, not more than the rest of the record.</summary>
    public void Read(uint count, uint buffer)
    {
        Ecx = count; Edx = buffer;
        Eax = G(Size) - G(Cursor); Cf = G(Size) < G(Cursor); Zf = Eax == 0;
        Cf = Ecx < Eax; Zf = Ecx == Eax;
        if (!(Ecx <= Eax)) Ecx = Eax;
        Ebx = G(Handle); AhIs(0x3f); Int();
        ulong sum = (ulong)G(Cursor) + Eax; P(Cursor, (uint)sum); Cf = sum > 0xffffffff; Zf = (uint)sum == 0;
    }

    /// <summary>F9B7: writes ECX bytes from the buffer EDX at the cursor; the cursor and the size grow.</summary>
    public void Write(uint count, uint buffer)
    {
        Ecx = count; Edx = buffer;
        ulong sum = (ulong)G(Cursor) + Ecx; P(Cursor, (uint)sum);
        Eax = G(Cursor); Cf = Eax < G(Size); Zf = Eax == G(Size);
        if (!(Eax <= G(Size))) P(Size, Eax);
        Ebx = G(Handle); AhIs(0x40); Int();
    }

    /// <summary>F9DA: a new record with the key EDX: the file is opened or created, the count grows, the header (size 0, key) is appended at the end.</summary>
    public void Create(uint key)
    {
        Edx = key; P(Key, Edx); P(Size, 0); P(Cursor, 0);
        Edx = Name; AhIs(0x3d); AlIs(2); Int();
        if (Cf)
        {
            Edx = Name; AhIs(0x3c); Ecx = 0; Zf = true; Cf = false; Int(); P(Handle, Eax); Ebx = Eax; P(Count, 1);
        }
        else
        {
            P(Handle, Eax); Ebx = Eax; Edx = Count; Ecx = 4; AhIs(0x3f); Int();
            Ecx = 0; Edx = 0; Zf = true; Cf = false; Seek(0);
            uint count = G(Count) + 1; P(Count, count); Zf = count == 0;
        }
        Edx = Count; Ecx = 4; AhIs(0x40); Int();
        Ecx = 0; Edx = 0; Eax = 0x4202; Int(); Shl16(); Edx = (Edx & ~0xffffu) | (Eax & 0xffff); P(HeaderAt, Edx);
        Edx = Size; Ecx = 8; AhIs(0x40); Int();
    }

    /// <summary>FA79: finds the record with the key EDX or creates it.</summary>
    public void FindOrCreate(uint key)
    {
        uint pushed = key; Find(key);
        Edx = pushed;
        if (!Cf) return;
        Create(pushed);
    }

    /// <summary>FA88: the cursor goes to the offset EDX of the record (when the record is not shorter).</summary>
    public void SeekIn(uint offset)
    {
        Edx = offset; Cf = G(Size) < Edx; Zf = G(Size) == Edx;
        if (Cf) return;
        P(Cursor, Edx); Ebx = G(Handle); Ecx = G(HeaderAt) + Edx + 8; Edx = Ecx & 0xffff; Shr16(); Seek(0);
    }
}
