using System;
using System.Buffers.Binary;
namespace Northwind;

/// <summary>The services of the dialog that finds a record to load (LE:1 12E57..12FDB) that are not ported here: 12E20 (locks the code), 15501 (a message), the three ways to get the record 12FDC / 1310C /
/// 131D0 (CF = failure; EAX = the record), 1346C (loads it, CF = failure), 13849, 15450, 14AA7, 13AFA (a number into a field) and the handlers of the table at DS:6A3D.</summary>
public interface ILoadDialogWorld
{
    void Lock();
    void Message(uint eax);
    bool Stage(int which, ref uint eax);
    bool Finish(uint eax);
    void Failed();
    void Close();
    void Reset();
    void Field(uint eax, uint esi, uint ebx);
    void Handler(int kind);
}

/// <summary>The dialog that finds a record to load (LE:1 12E57..12FDB): when [9091] is set the record comes from the three ways in turn (12FDC, 1310C, 131D0; messages 60h, 83h, 85h, 88h between them);
/// if none gives one, or none was asked, the globals are cleared ([69E5], [9090..9092], 25 bytes at 90AE = FFh), message 69h, 14AA7, and the dialog ends with CF. Otherwise [69E5] is the record, 25 bytes
/// from +18h are copied to 90AE, four numbers (words at 90AE, 90B0, 90B2, 90C7) go into the fields at 6A49, 6A50, 6A5D, 6A69, the handler of the kind [record+30h] (up to 2; 12FC2) runs, message 8Ah, 1346C
/// loads, message 68h; a failure of the handler (kind over 2) or of the load calls 13849 and starts again from the cleared state. 15450 always follows. True = CF. Verified with
/// tests/fixtures/load-dialog.json (tools/verify_load_dialog.py); the services are recorded stubs.</summary>
public static class OriginalLoadDialog
{
    public static bool Run(byte[] m, ILoadDialogWorld world)
    {
        uint G(uint at) => BinaryPrimitives.ReadUInt32LittleEndian(m.AsSpan((int)at));
        void P(uint at, uint v) => BinaryPrimitives.WriteUInt32LittleEndian(m.AsSpan((int)at), v);
        world.Lock();
        bool cf; uint eax = 0; bool have = false;
        if (m[0x9091] != 0)
        {
            world.Message(0x60); world.Message(0x83);
            eax = 0; cf = world.Stage(0, ref eax);
            if (cf)
            {
                world.Message(eax); world.Message(0x85);
                cf = world.Stage(1, ref eax);
                if (cf)
                {
                    world.Message(eax); world.Message(0x88);
                    cf = world.Stage(2, ref eax);
                    if (cf) world.Message(eax); else have = true;
                }
                else have = true;
            }
            else have = true;
        }
        while (true)
        {
            if (!have)
            {
                P(0x69e5, 0); m[0x9090] = 0; m[0x9091] = 0; m[0x9092] = 0;
                Array.Fill(m, (byte)0xff, 0x90ae, 0x19);
                world.Message(0xffffff69); world.Reset();   // MOV AL after EAX = -1
                cf = true; break;
            }
            P(0x69e5, eax);
            Array.Copy(m, eax + 0x18, m, 0x90ae, 0x19);
            world.Field(BinaryPrimitives.ReadUInt16LittleEndian(m.AsSpan(0x90ae)), 0x6a49, 0x10 | 2u << 8);
            world.Field(BinaryPrimitives.ReadUInt16LittleEndian(m.AsSpan(0x90b0)), 0x6a50, 0x10 | 2u << 8);
            world.Field(BinaryPrimitives.ReadUInt16LittleEndian(m.AsSpan(0x90b2)), 0x6a5d, 0x10 | 2u << 8);
            world.Field(BinaryPrimitives.ReadUInt16LittleEndian(m.AsSpan(0x90c7)), 0x6a69, 0x10 | 2u << 8);
            uint record = G(0x69e5); uint kind = m[record + 0x30];
            bool failed = kind > 2;
            if (!failed) world.Handler((int)kind);
            if (!failed)
            {
                world.Message(0x8a);
                failed = world.Finish(G(0x69e5));
                if (!failed) { world.Message((G(0x69e5) & ~0xffu) | 0x68); cf = false; break; }   // MOV AL: the record pointer keeps its high bytes
            }
            world.Failed(); have = false;
        }
        world.Close();
        return cf;
    }
}
