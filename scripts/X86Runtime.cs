using System;
using System.Collections.Generic;

namespace Northwind;

/// <summary>The calls of a translated procedure to procedures that are not translated (recorded stubs in the checks).</summary>
public interface IX86World
{
    void Call(uint target, X86State s); void Int(byte number, X86State s);
    /// <summary>IN (size 1, 2 or 4) and OUT: a recorded port access, like Int.</summary>
    uint In(ushort port, int size, X86State s); void Out(ushort port, int size, uint value, X86State s);
}

/// <summary>The memory of the translated procedures in the checks: the byte at an address is a fixed function of the address until it is written.</summary>
public sealed class X86Memory
{
    private readonly Dictionary<uint, byte> _written = [];
    private readonly byte[]? _initial;
    private readonly Func<uint,uint>? _map;
    public X86Memory() { }
    /// <summary>A live DS backing for instruction translations; stack bytes remain separate.</summary>
    public X86Memory(byte[] initial) { _initial = initial; }
    internal X86Memory(byte[] initial, Func<uint,uint> map) { _initial = initial; _map = map; }
    private uint Address(uint a) => _map is null ? a : _map(a);
    /// <summary>The log of the check: every write (address, size, value) and every stubbed call, in order.</summary>
    public readonly List<byte> Log = [];
    private void Note(uint a, int size, uint v) { if (Stack(a)) return; Log.AddRange(BitConverter.GetBytes(a)); Log.Add((byte)size); Log.AddRange(BitConverter.GetBytes(v)); }
    public const uint StackLow = 0x20000000, StackHigh = 0x20010000;
    private static bool Stack(uint a) => a >= StackLow && a < StackHigh;
    public static byte Base(uint a) { uint v = unchecked(a * 0x9E3779B1u); return (byte)(((v >> 16) & 0xff) ^ (v >> 24)); }
    public byte Read8(uint a) { a = Address(a); return _written.TryGetValue(a, out var b) ? b : Stack(a) ? (byte)0 :
        _initial is null ? Base(a) : _initial[checked((int)a)]; }
    public ushort Read16(uint a) => (ushort)(Read8(a) | Read8(a + 1) << 8);
    public uint Read32(uint a) => (uint)(Read8(a) | Read8(a + 1) << 8 | Read8(a + 2) << 16 | Read8(a + 3) << 24);
    /// <summary>A seed of the check (an unlogged write of the memory before the run, like the writes of the oracle before its start).</summary>
    public void Seed(uint a, int size, uint v) { for (int i = 0; i < size; i++) _written[a + (uint)i] = (byte)(v >> (8 * i)); }
    /// <summary>A host read into the live DS. Remove instruction overlays overwritten by the read.</summary>
    internal void Load(uint at, ReadOnlySpan<byte> bytes)
    {
        if (_initial is null) throw new InvalidOperationException("Host reads require a live data segment");
        at=Address(at);
        bytes.CopyTo(_initial.AsSpan(checked((int)at), bytes.Length));
        ulong end = (ulong)at + (uint)bytes.Length;
        List<uint>? overwritten = null;
        foreach (uint key in _written.Keys)
            if (key >= at && key < end) (overwritten ??= []).Add(key);
        if (overwritten is not null)
            foreach (uint key in overwritten) _written.Remove(key);
    }
    internal void Flush()
    {
        if (_initial is null) throw new InvalidOperationException("Flush requires a live data segment");
        List<uint> committed = [];
        foreach (var entry in _written)
            if (!Stack(entry.Key)) { _initial[checked((int)entry.Key)] = entry.Value; committed.Add(entry.Key); }
        foreach (uint key in committed) _written.Remove(key);
    }
    public void Write8(uint a, byte v) { a=Address(a); _written[a] = v; Note(a, 1, v); }
    public void Write16(uint a, ushort v) { a=Address(a); _written[a] = (byte)v; _written[a + 1] = (byte)(v >> 8); Note(a, 2, v); }
    public void Write32(uint a, uint v) { a=Address(a); for (int i = 0; i < 4; i++) _written[a + (uint)i] = (byte)(v >> (8 * i)); Note(a, 4, v); }
}

/// <summary>The registers (EAX, ECX, EDX, EBX, ESP, EBP, ESI, EDI = 0..7) and the flags of a translated procedure.</summary>
public sealed class X86State
{
    public readonly uint[] R = new uint[8];
    /// <summary>The segment registers ES, CS, SS, DS, FS, GS of the check: all 0 (flat).</summary>
    public readonly uint[] Seg = new uint[6];
    public readonly uint[] SegBase = new uint[6];
    public bool Cf, Zf, Sf, Of, Af, Pf, Df, If;
    private uint _otherFlags;

    // Flat 32-bit model, with the fixed bit set and VM/RF cleared in PUSHFD.
    public uint Flags => _otherFlags | 2u | (Cf ? 1u : 0) | (Pf ? 4u : 0) | (Af ? 16u : 0) |
        (Zf ? 64u : 0) | (Sf ? 128u : 0) | (If ? 512u : 0) | (Df ? 1024u : 0) | (Of ? 2048u : 0);

    public void SetFlags(uint value)
    {
        Cf = (value & 1) != 0; Pf = (value & 4) != 0; Af = (value & 16) != 0;
        Zf = (value & 64) != 0; Sf = (value & 128) != 0; If = (value & 512) != 0;
        Df = (value & 1024) != 0; Of = (value & 2048) != 0;
        _otherFlags = value & 0x247100u; // TF, IOPL, NT, AC, ID
    }

    public void Push16(uint value) { R[4] -= 2; M.Write16(R[4], (ushort)value); }
    public uint Pop16() { uint value = M.Read16(R[4]); R[4] += 2; return value; }
    public void PopFlags16() => SetFlags((Flags & 0xffff0000u) | Pop16());
    public uint Step(int bytes) => unchecked((uint)(Df ? -bytes : bytes));
    public X86Memory M = new(); public IX86World W = null!;
    public uint G32(int r) => R[r];
    public uint G16(int r) => R[r] & 0xffff;
    public uint G8(int r) => R[r] & 0xff;
    public uint G8h(int r) => (R[r] >> 8) & 0xff;
    public void S32(int r, uint v) => R[r] = v;
    public void S16(int r, uint v) => R[r] = (R[r] & 0xffff0000u) | (v & 0xffff);
    public void S8(int r, uint v) => R[r] = (R[r] & 0xffffff00u) | (v & 0xff);
    public void S8h(int r, uint v) => R[r] = (R[r] & 0xffff00ffu) | ((v & 0xff) << 8);
    public void Push(uint v) { R[4] -= 4; M.Write32(R[4], v); }
    public uint Pop() { uint v = M.Read32(R[4]); R[4] += 4; return v; }
    public void PushAll() { uint esp = R[4]; Push(R[0]); Push(R[1]); Push(R[2]); Push(R[3]); Push(esp); Push(R[5]); Push(R[6]); Push(R[7]); }
    public void PopAll() { R[7] = Pop(); R[6] = Pop(); R[5] = Pop(); R[4] += 4; R[3] = Pop(); R[2] = Pop(); R[1] = Pop(); R[0] = Pop(); }
}

/// <summary>The x86 operations of the translated procedures with arithmetic flags and string direction.</summary>
public static class X86
{
    private static uint Mask(int bits) => bits == 32 ? 0xffffffffu : (1u << bits) - 1;
    private static uint Sign(int bits) => 1u << (bits - 1);
    private static uint Fin(X86State s, uint r, int bits, bool auxiliary = false)
    {
        r &= Mask(bits);
        s.Zf = r == 0;
        s.Sf = (r & Sign(bits)) != 0;
        s.Pf = (System.Numerics.BitOperations.PopCount(r & 255) & 1) == 0;
        s.Af = auxiliary;
        return r;
    }

    public static void AdjustAscii(X86State s, bool subtract)
    {
        bool adjust = (s.G8(0) & 15) > 9 || s.Af;
        if (adjust) s.S16(0, unchecked(subtract ? s.G16(0)-0x106u : s.G16(0)+0x106u));
        s.S8(0, s.G8(0) & 15);
        s.Cf = s.Af = adjust;
    }

    public static void AdjustDecimal(X86State s, bool subtract)
    {
        uint old = s.G8(0);
        bool low = (old & 15) > 9 || s.Af;
        bool high = old > 0x99 || s.Cf;
        uint adjustment = (low ? 6u : 0) + (high ? 0x60u : 0);
        s.Cf = high || (subtract && low && old < 6);
        s.S8(0, Fin(s, unchecked(subtract ? old-adjustment : old+adjustment), 8, low));
    }

    public static uint Add(X86State s, uint a, uint b, int bits, uint c = 0)
    {
        uint m = Mask(bits); a &= m; b &= m; ulong full = (ulong)a + b + c; uint r = (uint)full & m;
        s.Cf = full > m; s.Of = ((a ^ r) & (b ^ r) & Sign(bits)) != 0; return Fin(s, r, bits, ((a ^ b ^ r) & 16) != 0);
    }
    public static uint Sub(X86State s, uint a, uint b, int bits, uint c = 0)
    {
        uint m = Mask(bits); a &= m; b &= m; long full = (long)a - b - c; uint r = (uint)full & m;
        s.Cf = full < 0; s.Of = ((a ^ b) & (a ^ r) & Sign(bits)) != 0; return Fin(s, r, bits, ((a ^ b ^ r) & 16) != 0);
    }
    public static uint Logic(X86State s, uint r, int bits) { s.Cf = false; s.Of = false; return Fin(s, r, bits); }
    public static uint Inc(X86State s, uint a, int bits) { uint m = Mask(bits); a &= m; uint r = (a + 1) & m; s.Of = a == Sign(bits) - 1; return Fin(s, r, bits, (a & 15) == 15); }
    public static uint Dec(X86State s, uint a, int bits) { uint m = Mask(bits); a &= m; uint r = (a - 1) & m; s.Of = a == Sign(bits); return Fin(s, r, bits, (a & 15) == 0); }
    public static uint Neg(X86State s, uint a, int bits) { uint m = Mask(bits); a &= m; uint r = (0u - a) & m; s.Cf = a != 0; s.Of = a == Sign(bits); return Fin(s, r, bits, (a & 15) != 0); }
    public static uint Shl(X86State s, uint a, uint count, int bits)
    {
        count &= 0x1f; uint m = Mask(bits); a &= m; if (count == 0) return a;
        ulong full = (ulong)a << (int)count; uint r = (uint)full & m; s.Cf = count <= (uint)bits && ((full >> bits) & 1) != 0; s.Of = (((r & Sign(bits)) != 0) != s.Cf); return Fin(s, r, bits);
    }
    // OF of a shift by more than one bit is undefined: the oracle (QEMU) takes the top bit of the value shifted by count - 1.
    public static uint Shr(X86State s, uint a, uint count, int bits)
    {
        count &= 0x1f; uint m = Mask(bits); a &= m; if (count == 0) return a;
        s.Cf = count <= (uint)bits && ((a >> (int)(count - 1)) & 1) != 0; uint r = count >= 32 ? 0 : a >> (int)count; s.Of = count == 1 ? (a & Sign(bits)) != 0 : (((a >> (int)(count - 1)) & Sign(bits)) != 0); return Fin(s, r, bits);
    }
    public static uint Sar(X86State s, uint a, uint count, int bits)
    {
        count &= 0x1f; uint m = Mask(bits); a &= m; if (count == 0) return a;
        int v = bits == 32 ? (int)a : bits == 16 ? (short)a : (sbyte)a; s.Cf = ((v >> (int)Math.Min(count - 1, 31u)) & 1) != 0; uint r = (uint)(v >> (int)Math.Min(count, 31u)); s.Of = false; return Fin(s, r, bits);
    }
    public static uint Rcl(X86State s, uint a, uint count, int bits)
    {
        count &= 0x1f; if (bits < 32) count %= (uint)(bits + 1); uint m = Mask(bits); a &= m; if (count == 0) return a;
        uint r = a; bool cf = s.Cf;
        for (uint i = 0; i < count; i++) { bool top = (r & Sign(bits)) != 0; r = ((r << 1) | (cf ? 1u : 0u)) & m; cf = top; }
        s.Cf = cf; s.Of = (((a ^ r) & Sign(bits)) != 0); return r;
    }
    public static uint Rcr(X86State s, uint a, uint count, int bits)
    {
        count &= 0x1f; if (bits < 32) count %= (uint)(bits + 1); uint m = Mask(bits); a &= m; if (count == 0) return a;
        uint r = a; bool cf = s.Cf;
        for (uint i = 0; i < count; i++) { bool low = (r & 1) != 0; r = (r >> 1) | (cf ? Sign(bits) : 0u); cf = low; }
        s.Cf = cf; s.Of = (((a ^ r) & Sign(bits)) != 0); return r;
    }
    /// <summary>BSF: the index of the lowest set bit (the destination stays when the source is 0); the flags are those of a logic operation on the source (QEMU: CF = OF = 0, ZF, SF of the source).</summary>
    public static uint Bsf(X86State s, uint src, uint dst, int bits)
    {
        src &= Mask(bits); Logic(s, src, bits); if (src == 0) return dst;
        uint i = 0; while ((src & (1u << (int)i)) == 0) i++; return i;
    }
    public static uint Bsr(X86State s, uint src, uint dst, int bits)
    {
        src &= Mask(bits); Logic(s, src, bits); if (src == 0) return dst;
        uint i = (uint)bits - 1; while ((src & (1u << (int)i)) == 0) i--; return i;
    }
    public static uint Rol(X86State s, uint a, uint count, int bits)
    {
        count &= 0x1f; uint m = Mask(bits); a &= m; if (count == 0) return a; int k = (int)(count % (uint)bits);
        uint r = k == 0 ? a : ((a << k) | (a >> (bits - k))) & m; s.Cf = (r & 1) != 0; s.Of = (((r & Sign(bits)) != 0) != s.Cf); return r;
    }
    public static uint Ror(X86State s, uint a, uint count, int bits)
    {
        count &= 0x1f; uint m = Mask(bits); a &= m; if (count == 0) return a; int k = (int)(count % (uint)bits);
        uint r = k == 0 ? a : ((a >> k) | (a << (bits - k))) & m; s.Cf = (r & Sign(bits)) != 0; s.Of = (((r >> (bits - 1)) ^ (r >> (bits - 2))) & 1) != 0; return r;
    }
    /// <summary>ZF and SF after a multiplication: ZF/SF are undefined in the manual; the check oracle (QEMU) takes them from the low half of the product.</summary>
    private static void Low(X86State s, uint r, int bits) { r &= Mask(bits); s.Zf = r == 0; s.Sf = (r & Sign(bits)) != 0; }
    /// <summary>MUL r/m: AL·src → AX, AX·src → DX:AX, EAX·src → EDX:EAX; CF = OF = the high half is not zero.</summary>
    public static void Mul(X86State s, uint src, int bits)
    {
        if (bits == 8) { uint r = (s.R[0] & 0xff) * (src & 0xff); s.S16(0, r); s.Cf = s.Of = (r >> 8) != 0; Low(s, r, 8); }
        else if (bits == 16) { uint r = (s.R[0] & 0xffff) * (src & 0xffff); s.S16(0, r); s.S16(2, r >> 16); s.Cf = s.Of = (r >> 16) != 0; Low(s, r, 16); }
        else { ulong r = (ulong)s.R[0] * src; s.R[0] = (uint)r; s.R[2] = (uint)(r >> 32); s.Cf = s.Of = (r >> 32) != 0; Low(s, (uint)r, 32); }
    }
    public static void Imul1(X86State s, uint src, int bits)
    {
        if (bits == 8) { int r = (sbyte)(s.R[0] & 0xff) * (sbyte)(src & 0xff); s.S16(0, (uint)r); s.Cf = s.Of = r != (sbyte)r; Low(s, (uint)r, 8); }
        else if (bits == 16) { int r = (short)(s.R[0] & 0xffff) * (short)(src & 0xffff); s.S16(0, (uint)r); s.S16(2, (uint)r >> 16); s.Cf = s.Of = r != (short)r; Low(s, (uint)r, 16); }
        else { long r = (long)(int)s.R[0] * (int)src; s.R[0] = (uint)r; s.R[2] = (uint)(r >> 32); s.Cf = s.Of = r != (int)r; Low(s, (uint)r, 32); }
    }
    public static uint Imul(X86State s, uint a, uint b, int bits)
    {
        long r = bits == 32 ? (long)(int)a * (int)b : bits == 16 ? (long)(short)a * (short)b : (long)(sbyte)a * (sbyte)b;
        long t = bits == 32 ? (int)r : bits == 16 ? (short)r : (sbyte)r; s.Cf = s.Of = r != t; Low(s, (uint)r, bits); return (uint)r & Mask(bits);
    }
    public static void Div(X86State s, uint src, int bits)
    {
        if (src == 0 && bits == 32 || (src & Mask(bits)) == 0) throw new DivideByZeroException();
        if (bits == 8) { uint n = s.R[0] & 0xffff, d = src & 0xff; if (n / d > 0xff) throw new OverflowException(); s.S8(0, n / d); s.S8h(0, n % d); }
        else if (bits == 16) { uint n = (s.R[2] & 0xffff) << 16 | (s.R[0] & 0xffff), d = src & 0xffff; if (n / d > 0xffff) throw new OverflowException(); s.S16(0, n / d); s.S16(2, n % d); }
        else { ulong n = (ulong)s.R[2] << 32 | s.R[0]; if (n / src > 0xffffffffUL) throw new OverflowException(); s.R[0] = (uint)(n / src); s.R[2] = (uint)(n % src); }
    }
    public static void Idiv(X86State s, uint src, int bits)
    {
        if ((src & Mask(bits)) == 0) throw new DivideByZeroException();
        if (bits == 8) { int n = (short)(s.R[0] & 0xffff), d = (sbyte)src; int q = n / d; if (q != (sbyte)q) throw new OverflowException(); s.S8(0, (uint)q); s.S8h(0, (uint)(n % d)); }
        else if (bits == 16) { int n = (int)((s.R[2] & 0xffff) << 16 | (s.R[0] & 0xffff)), d = (short)src; long q = (long)n / d; if (q != (short)q) throw new OverflowException(); s.S16(0, (uint)q); s.S16(2, (uint)(n % d)); }
        else { long n = (long)((ulong)s.R[2] << 32 | s.R[0]); int d = (int)src; if (d == -1 && n == long.MinValue) throw new OverflowException(); long q = n / d; if (q != (int)q) throw new OverflowException(); s.R[0] = (uint)q; s.R[2] = (uint)(n % d); }
    }
    public static void Cdq(X86State s) => s.R[2] = (s.R[0] & 0x80000000u) != 0 ? 0xffffffffu : 0;
    public static void Cwde(X86State s) => s.R[0] = (uint)(int)(short)(s.R[0] & 0xffff);
    public static void Movs(X86State s, int bytes, bool rep)
    {
        do
        {
            if (rep && s.R[1] == 0) break;
            uint v = bytes == 1 ? s.M.Read8(s.R[6]) : bytes == 2 ? s.M.Read16(s.R[6]) : s.M.Read32(s.R[6]);
            if (bytes == 1) s.M.Write8(s.R[7], (byte)v); else if (bytes == 2) s.M.Write16(s.R[7], (ushort)v); else s.M.Write32(s.R[7], v);
            s.R[6] += s.Step(bytes); s.R[7] += s.Step(bytes); if (rep) s.R[1]--;
        } while (rep);
    }
    public static void Stos(X86State s, int bytes, bool rep)
    {
        do
        {
            if (rep && s.R[1] == 0) break;
            if (bytes == 1) s.M.Write8(s.R[7], (byte)s.R[0]); else if (bytes == 2) s.M.Write16(s.R[7], (ushort)s.R[0]); else s.M.Write32(s.R[7], s.R[0]);
            s.R[7] += s.Step(bytes); if (rep) s.R[1]--;
        } while (rep);
    }
    public static void Lods(X86State s, int bytes)
    {
        if (bytes == 1) s.S8(0, s.M.Read8(s.R[6])); else if (bytes == 2) s.S16(0, s.M.Read16(s.R[6])); else s.R[0] = s.M.Read32(s.R[6]);
        s.R[6] += s.Step(bytes);
    }
    /// <summary>SCAS (rep: 0 none, 1 REPE, 2 REPNE).</summary>
    public static void Scas(X86State s, int bytes, int rep)
    {
        do
        {
            if (rep != 0 && s.R[1] == 0) break;
            uint v = bytes == 1 ? s.M.Read8(s.R[7]) : bytes == 2 ? s.M.Read16(s.R[7]) : s.M.Read32(s.R[7]);
            Sub(s, s.R[0], v, bytes * 8); s.R[7] += s.Step(bytes); if (rep != 0) s.R[1]--;
            if (rep == 1 && !s.Zf) break; if (rep == 2 && s.Zf) break;
        } while (rep != 0);
    }
}
