using System.Security.Cryptography;
using Godot;
using System.Text.Json;
using Northwind;

public partial class TestRunner
{
    /// <summary>The recorded stubs of the calls to the procedures that are not translated: EAX, ECX, EDX from a mix of the target and the number of the call (as tools/xlate_x86.py).</summary>
    private sealed class BlockWorld : IX86World
    {
        public HashSet<uint> Keep = [];
        private int _n;
        public void Int(byte number, X86State s)
        {
            uint x = unchecked((0x1000u + number) * 0x9E3779B1u + (uint)_n * 0x85EBCA6Bu + 7u); if (x == 0) x = 1; _n++;
            var v = new uint[3]; for (int i = 0; i < 3; i++) { x ^= x << 13; x ^= x >> 17; x ^= x << 5; v[i] = x; }
            s.M.Log.Add((byte)'I'); s.M.Log.Add(number); s.R[0] = v[0]; s.R[1] = v[1]; s.R[2] = v[2]; s.Cf = (v[0] & 1) != 0;
        }
        public uint In(ushort port, int size, X86State s)
        {
            uint x = unchecked((0x2000u + port) * 0x9E3779B1u + (uint)_n * 0x85EBCA6Bu + 7u); if (x == 0) x = 1; _n++;
            x ^= x << 13; x ^= x >> 17; x ^= x << 5;
            s.M.Log.Add((byte)'P'); s.M.Log.AddRange(BitConverter.GetBytes(port)); s.M.Log.Add((byte)size);
            return size == 1 ? x & 0xff : size == 2 ? x & 0xffff : x;
        }
        public void Out(ushort port, int size, uint value, X86State s)
        {
            _n++; s.M.Log.Add((byte)'O'); s.M.Log.AddRange(BitConverter.GetBytes(port)); s.M.Log.Add((byte)size);
            s.M.Log.AddRange(BitConverter.GetBytes(size == 1 ? value & 0xff : size == 2 ? value & 0xffff : value));
        }
        public void Call(uint target, X86State s)
        {
            uint x = unchecked(target * 0x9E3779B1u + (uint)_n * 0x85EBCA6Bu + 7u); if (x == 0) x = 1; _n++;
            var v = new uint[3]; for (int i = 0; i < 3; i++) { x ^= x << 13; x ^= x >> 17; x ^= x << 5; v[i] = x; }
            s.M.Log.Add((byte)'C'); s.M.Log.AddRange(BitConverter.GetBytes(target)); if (!Keep.Contains(target)) { s.R[0] = v[0]; s.R[1] = v[1]; s.R[2] = v[2]; }
        }
    }

    private static readonly uint[] Extreme = [0, 1, 0x7f, 0x80, 0xff, 0x7fff, 0x8000, 0xffff, 0x7fffffff, 0x80000000, 0xffffffff, 0xfffffffe];
    /// <summary>The seeds of the walkers of the object chains (the same list as seeds(k) of tools/xlate_x86.py).</summary>
    private static void SeedFor(X86State s, int k)
    {
        uint pool = 0x30000000, list = 0x30002000, n = (uint)(1 + k % 3), m = (uint)(1 + k % 4);
        s.M.Seed(0x6aa, 4, pool); s.M.Seed(0x6c6, 1, (uint)(1 + k % 2)); s.M.Seed(0x6b2, 4, list); s.M.Seed(0x19e0, 4, list + 0x22 * m); s.M.Seed(0xed10, 4, (uint)(1 + k % 2));
        for (uint q = 0; q < 2; q++) { s.M.Seed(0x97a + 0xf5 * q + 9, 4, 0x40 * n); s.M.Seed(0x97a + 0xf5 * q + 0xe, 4, 0); }
        for (uint i = 0; i < n; i++) s.M.Seed(pool + 0x40 * i + 0x10, 4, 0x40);
    }
    /// <summary>The list of the vertices that the polygon walkers read through ESI (seeds_vertices of tools/xlate_x86.py).</summary>
    private static void SeedVertices(X86State s, int k)
    {
        const uint list = 0x30004000; uint n = (uint)(1 + k % 4);
        for (uint j = 0; j < n; j++) s.M.Seed(list + 4 * j + 4, 2, 0x10);
        s.M.Seed(list + 4 * n + 4, 2, 0x8000); s.R[6] = list;
    }
    /// <summary>The copy loops of the screen (seeds_blit of tools/xlate_x86.py): small counts and two pointers into the memory of the check.</summary>
    private static void SeedBlit(X86State s, int k)
    {
        s.R[0] = (uint)(1 + k % 12); s.R[1] = (uint)(1 + k / 2 % 10); s.R[2] = (uint)(1 + k % 3); s.R[3] = (uint)(k % 8);
        s.R[6] = 0x30008000u + 0x40u * (uint)(k % 4); s.R[7] = 0x30009000u + 0x40u * (uint)(k % 3);
    }
    /// <summary>The RLE sprite blit (seeds_rle of tools/xlate_x86.py): the table of the rows, the screen, the dirty grid and per row two runs (a skip and a literal) that sum up to the width.</summary>
    private static void SeedRle(X86State s, int k)
    {
        uint w = (uint)(2 + k % 6), rows = (uint)(1 + k % 3); s.M.Seed(0x68e, 4, 0x30008000); s.M.Seed(0x64c, 4, 0x30020000);
        for (uint i = 0; i < 4; i++) s.M.Seed(0x91aeu + 4 * i, 4, 0x400 * i);
        uint d = 0x30009000, pos = 0;
        for (uint r = 0; r < rows; r++)
        {
            uint a = 1 + (r + (uint)k) % (w - 1);
            for (uint j = 0; j < 2; j++)
            {
                uint n = j == 0 ? a : w - a; bool lit = (r + (uint)k + j) % 2 == 0;
                s.M.Seed(d + pos, 1, lit ? (0x80 | n) : n); pos++;
                if (lit) for (uint q = 0; q < n; q++) { s.M.Seed(d + pos, 1, ((uint)k * 31 + r * 7 + j * 3 + q * 5) & 0xff); pos++; }
            }
        }
        s.R[0] = (uint)(k % 5); s.R[1] = w; s.R[2] = rows; s.R[3] = (uint)(k % 4); s.R[6] = d;
    }
    /// <summary>The list of the blocks of the heap of the runtime library (seeds_heap of tools/xlate_x86.py).</summary>
    private static void SeedHeap(X86State s, int k)
    {
        const uint n1 = 0x30006000, n2 = 0x30006100, p1 = 0x30007000, p2 = 0x30007100; bool free1 = k % 2 == 0, free2 = k % 3 == 0;
        s.M.Seed(0x2d44, 4, k % 5 == 0 ? 0u : n1); s.M.Seed(0x2d48, 4, k % 2 != 0 ? n1 : n2);
        void Node(uint n, uint p, uint v, bool f, uint prev, uint next) { s.M.Seed(n + 0x24, 4, p); s.M.Seed(p, 4, v); s.M.Seed(n, 4, f ? v + 0x2c : v + 1); s.M.Seed(n + 4, 4, prev); s.M.Seed(n + 8, 4, next); }
        Node(n1, p1, 0x100, free1, 0, k % 4 != 1 ? n2 : 0); Node(n2, p2, 0x200, free2, n1, 0);
    }
    /// <summary>The formatter of one conversion of the printf of the runtime library (seeds_fmt of tools/xlate_x86.py): the record of the specification, the cursor of the arguments, the arguments and the string; EAX, EDX, EBX are overridden.</summary>
    private static void SeedFmt(X86State s, int k)
    {
        const uint fmt = 0x30006000, ap = 0x30007000, args = 0x30007100, str = 0x30008000, outBuf = 0x30009000; byte conv = (byte)"diuxXospPcSeEfgGFZ"[k % 18];
        uint flags = (new uint[] { 0, 1, 2, 4, 0x10, 0x20, 0x40, 0x80 }[(k / 3) % 8]) | (k % 5 == 0 ? 1u : 0u);
        s.M.Seed(fmt + 4, 4, (uint)(3 + k % 9)); s.M.Seed(fmt + 8, 4, k % 3 == 0 ? 0xffffffffu : (uint)(k % 6)); s.M.Seed(fmt + 0xc, 4, 0); s.M.Seed(fmt + 0x14, 1, flags); s.M.Seed(fmt + 0x15, 1, conv); s.M.Seed(fmt + 0x16, 1, 0); s.M.Seed(fmt + 0x17, 4, 0); s.M.Seed(ap, 4, args);
        for (uint i = 0; i < 8; i++)
        {
            uint v = (i == 0 && (conv == (byte)'s' || conv == (byte)'S')) || (i % 2 == 0 && (flags & 0x80) != 0) ? str + (uint)(k % 4) : (i % 2 == 1 && (flags & 0x80) != 0) ? 0u : unchecked((uint)((ulong)k * 2654435761UL + i * 40503UL));
            s.M.Seed(args + 4 * i, 4, v);
        }
        byte[] text = { (byte)'H', (byte)'e', (byte)'l', (byte)'l', (byte)'o', (byte)',', (byte)' ', (byte)'w', (byte)'o', (byte)'r', (byte)'l', (byte)'d', 0 };
        for (uint i = 0; i < text.Length; i++) s.M.Seed(str + i, 1, text[i]);
        s.R[0] = outBuf; s.R[2] = ap; s.R[3] = fmt; s.R[6] = fmt;
    }
    /// <summary>The stamp of a 14 x 14 tile of the map (seeds_tile of tools/xlate_x86.py): the screen, the tile map, the tile set, the width of the map and the point.</summary>
    private static void SeedTile(X86State s, int k)
    {
        s.M.Seed(0x68e, 4, 0x30008000); s.M.Seed(0x18ee, 4, 0x30002000); s.M.Seed(0x18f2, 4, 0x30010000); s.M.Seed(0x18de, 4, 16); s.M.Seed(0x1906, 4, (uint)(k % 3)); s.M.Seed(0x190a, 4, (uint)(k % 2));
        for (int i = 0; i < 64; i++) s.M.Seed(0x30002000u + 2u * (uint)i, 2, (uint)((i + k) % 3));
    }
    /// <summary>The scan of the planes of occupancy (seeds_planes of tools/xlate_x86.py): the chains, the map 6 x 6, the base of the planes and the references in every fourth cell; the registers are overridden.</summary>
    private static void SeedPlanes(X86State s, int k)
    {
        const uint planes = 0x30010000; SeedFor(s, k); s.M.Seed(0x18de, 4, 6); s.M.Seed(0x18e2, 4, 6); s.M.Seed(0x18ce, 4, planes); uint n = (uint)(1 + k % 3);
        for (uint i = 0; i < 108; i++) s.M.Seed(planes + 4 * i, 4, i % 4 == (uint)(k % 4) ? 0x40 * (i % n) : 0);
        s.R[0] = (uint)(k % 2); s.R[1] = (uint)((k % 3) | ((k % 2) << 8)); s.R[2] = (uint)((1 + k % 3) | ((1 + k % 2) << 8));
    }
    /// <summary>The walkers of the chain of a participant that take a record through ESI/EDI (seeds_walk of tools/xlate_x86.py).</summary>
    private static void SeedWalk(X86State s, int k, bool zero = true)
    {
        const uint record = 0x30006000; SeedFor(s, k); if (!zero) { s.M.Seed(0x18de, 4, 8); s.M.Seed(0x18e2, 4, 8); } s.M.Seed(record, 1, (uint)(k % 2)); s.M.Seed(record + 0x20, 1, (uint)(1 + k % 3)); s.M.Seed(record + 0x21, 1, (uint)(2 + k % 2)); s.R[6] = record; s.R[7] = record; if (zero) { if (k % 2 == 0) { s.R[0] = 0; s.R[3] = 0; } } else { s.R[0] = 13 + (uint)(k % 5) * 6; s.R[3] = 13 + (uint)(k % 3) * 9; }
    }
    /// <summary>The list of the 52h-byte records at DS:1F45 (seeds_list of tools/xlate_x86.py).</summary>
    private static void SeedDdc(X86State s, int k)
    {
        SeedFor(s, k); s.M.Seed(0xddc6, 1, (uint)(k % 5)); s.M.Seed(0xddc7, 1, (uint)(k % 3)); s.M.Seed(0x30006000u + 0x24u, 4, (uint)(0x100 + k)); s.R[7] = 0x30006000u;
    }
    private static void SeedOvl(X86State s, int k)
    {
        SeedFor(s, k); uint n = (uint)(1 + k % 3), b = 0x30009000u;
        s.M.Seed(0x9091, 1, k % 5 == 0 ? 0u : 1u); s.M.Seed(0x9092, 1, k % 4 == 0 ? 0u : 1u); s.M.Seed(0x6c7, 1, (uint)(1 + k % 3)); s.M.Seed(0x6bf9, 4, 0x30008000u); s.M.Seed(0x18fe, 4, b); s.M.Seed(0x1902, 4, n);
        for (uint i = 0; i < n; i++) { s.M.Seed(b + 8 * i, 1, (uint)((k + 3 * (int)i) & 0xff)); s.M.Seed(b + 8 * i + 1, 1, (uint)((k * 37 + (int)i * 11) & 0xff)); }
    }
    private static void SeedArm(X86State s, int k)
    {
        SeedFor(s, k); uint n = (uint)(1 + k % 3), part = 0x30020000u, lst = 0x3000u, pool = 0x30000000u;
        s.M.Seed(0xed2d, 4, part); s.M.Seed(part + 0xe, 4, lst); s.M.Seed(part + 9, 4, lst + 0x20 * n);
        for (uint i = 0; i < n; i++) { s.M.Seed(pool + lst + 0x20 * i + 4, 4, (uint)(0x1000 + (k * 97 + (int)i * 31) % 0x400) * 4); s.M.Seed(pool + lst + 0x20 * i + 8, 4, (uint)(0x800 + (k * 53 + (int)i * 17) % 0x300) * 4); s.M.Seed(pool + lst + 0x20 * i + 0x10, 4, 0x20); }
        s.M.Seed(0x30006000u + 0x40, 4, new uint[] { 8, 9, 0x48, 0xa }[k % 4]); s.R[7] = 0x30006000u;
    }
    private static void SeedList(X86State s, int k)
    {
        SeedFor(s, k); uint n = (uint)(k % 3);
        for (uint i = 0; i < n; i++) s.M.Seed(0x1f45 + 0x52 * i, 4, 0x01010101 + i);
        s.M.Seed(0x1f45 + 0x52 * n, 4, 0); s.M.Seed(0x1f31, 4, (uint)(k % 4)); s.R[6] = 0x40u * (uint)(k % 2);
        uint a = (uint)(k % 4), b = (uint)((k / 2) % 3), o = 0x30000000u + 0x40u * (uint)(k % 2);
        s.M.Seed(o + 3, 1, a); s.M.Seed(o + 0x1b, 1, b);
        if (n > 0 && k % 5 < 3) s.M.Seed(0x1f45 + 0x52 * (n - 1), 4, 0x01010000u | a | (b << 8));
    }
    private void BlockPortCheck(string name, string fixture, Action<uint, X86State> run, uint[] addresses)
    {
        using var reference = GameData.Read<JsonDocument>(fixture);
        var root = reference.RootElement; string seedKind = !root.TryGetProperty("seed", out var sd) ? "" : sd.ValueKind == JsonValueKind.String ? sd.GetString()! : sd.ValueKind == JsonValueKind.True ? "chains" : ""; bool stackArgs = root.TryGetProperty("stack", out var stk) && stk.ValueKind == JsonValueKind.True; var keep = root.TryGetProperty("keep", out var kp) ? kp.EnumerateArray().Select(x => x.GetUInt32()).ToHashSet() : new HashSet<uint>(); int inputs = root.GetProperty("inputs").GetInt32(); int bad = 0, count = 0;
        bool extended = root.TryGetProperty("extended_flags", out var ext) && ext.GetBoolean();
        var list = root.GetProperty("addresses").EnumerateArray().Select(a => a.GetUInt32()).ToArray(); var valid = root.GetProperty("valid"); var per = root.GetProperty("per_function");
        using var total = IncrementalHash.CreateHash(HashAlgorithmName.SHA256);
        foreach (uint address in list)
        {
            using var each = IncrementalHash.CreateHash(HashAlgorithmName.SHA256); long mask = valid.GetProperty($"{address:x}").GetInt64();
            for (int k = 0; k < inputs; k++)
            {
                if ((mask & (1L << k)) == 0) continue;
                uint x = unchecked(address * 0x9E3779B1u + (uint)k * 0x85EBCA6Bu + 99u); if (x == 0) x = 1;
                var v = new uint[14]; for (int i = 0; i < 14; i++) { x ^= x << 13; x ^= x >> 17; x ^= x << 5; v[i] = x; }
                var regs = new uint[7];
                for (int j = 0; j < 7; j++) { uint r = v[7 + j]; uint c = v[j] & 7; regs[j] = c switch { 0 => r & 0xf, 1 => r & 0xff, 2 => r & 0x7f, 3 => (r & 0x3ffff) | 0x1000, 4 => r & 0xfff, 5 => r & 0x3fffffff, 6 => r, _ => Extreme[r % 12] }; }
                uint fl = v[13] & 7; var s = new X86State { W = new BlockWorld { Keep = keep } }; s.R[4] = X86Memory.StackLow + 0x8000; s.M.Write32(s.R[4], 0x7ffffff0);
                s.R[0] = regs[0]; s.R[1] = regs[1]; s.R[2] = regs[2]; s.R[3] = regs[3]; s.R[5] = regs[4]; s.R[6] = regs[5]; s.R[7] = regs[6]; s.Cf = (fl & 1) != 0; s.Zf = ((fl >> 1) & 1) != 0; s.Sf = ((fl >> 2) & 1) != 0;
                if (seedKind == "screen") SeedScreen(s, address, (uint)k);
                else if (seedKind == "chains") SeedFor(s, k); else if (seedKind == "vertices") SeedVertices(s, k); else if (seedKind == "planes") SeedPlanes(s, k); else if (seedKind == "blit") SeedBlit(s, k); else if (seedKind == "fmt") SeedFmt(s, k); else if (seedKind == "heap") SeedHeap(s, k); else if (seedKind == "tile") SeedTile(s, k); else if (seedKind == "rle") SeedRle(s, k); else if (seedKind == "walk") SeedWalk(s, k); else if (seedKind == "list") SeedList(s, k); else if (seedKind == "ddc") SeedDdc(s, k); else if (seedKind == "ovl") SeedOvl(s, k); else if (seedKind == "arm") SeedArm(s, k); else if (seedKind == "rec") SeedWalk(s, k, false);
                if (stackArgs) for (uint i = 0; i < 8; i++) s.M.Write32(s.R[4] + 4 + 4 * i, (address * 31 + (uint)k * 17 + i * 5) & 0x1f);   // the arguments above the return address (stack_args of tools/xlate_x86.py)
                run(address, s);
                var o = new List<byte>(); foreach (int r in new[] { 0, 1, 2, 3, 5, 6, 7 }) o.AddRange(BitConverter.GetBytes(s.R[r]));
                int status = (s.Cf ? 1 : 0) | (s.Zf ? 2 : 0) | (s.Sf ? 4 : 0) | (s.Of ? 8 : 0);
                if (extended) status |= (s.Af ? 16 : 0) | (s.Pf ? 32 : 0) | (s.If ? 64 : 0) | (s.Df ? 128 : 0);
                o.Add((byte)status); o.AddRange(BitConverter.GetBytes((uint)s.M.Log.Count)); o.AddRange(s.M.Log);
                if (OS.GetEnvironment("BLOCK_DEBUG") == $"{address:X}") GD.Print($"RUN {k} " + Convert.ToHexStringLower(o.ToArray()));
                each.AppendData(o.ToArray()); total.AppendData(o.ToArray()); count++;
            }
            if (Convert.ToHexStringLower(each.GetHashAndReset())[..10] != per.GetProperty($"{address:x}").GetString()) { bad++; GD.Print($"Block {name}: {address:X} differs"); }
        }
        Check(bad == 0 && list.Length == addresses.Length && Convert.ToHexStringLower(total.GetHashAndReset()) == root.GetProperty("sha256").GetString(), $"The translated procedures {name} match the original x86 ({list.Length} procedures, {count} runs, {bad} different)");
    }

    private void BlockPortChecks()
    {
        BlockPortCheck("Pixel", "res://tests/fixtures/block-pixel.json", OriginalBlockPixel.Run, OriginalBlockPixel.Addresses);
        BlockPortCheck("Start", "res://tests/fixtures/block-start.json", OriginalBlockStart.Run, OriginalBlockStart.Addresses);
        BlockPortCheck("Load", "res://tests/fixtures/block-load.json", OriginalBlockLoad.Run, OriginalBlockLoad.Addresses);
        BlockPortCheck("Save", "res://tests/fixtures/block-save.json", OriginalBlockSave.Run, OriginalBlockSave.Addresses);
        BlockPortCheck("Beacon", "res://tests/fixtures/block-beacon.json", OriginalBlockBeacon.Run, OriginalBlockBeacon.Addresses);
        BlockPortCheck("G1D227", "res://tests/fixtures/block-g1d227.json", OriginalBlockG1D227.Run, OriginalBlockG1D227.Addresses);
        BlockPortCheck("G1D970", "res://tests/fixtures/block-g1d970.json", OriginalBlockG1D970.Run, OriginalBlockG1D970.Addresses);
        BlockPortCheck("G1CB69", "res://tests/fixtures/block-g1cb69.json", OriginalBlockG1CB69.Run, OriginalBlockG1CB69.Addresses);
        BlockPortCheck("G37CC", "res://tests/fixtures/block-g37cc.json", OriginalBlockG37CC.Run, OriginalBlockG37CC.Addresses);
        BlockPortCheck("ScenarioAssets", "res://tests/fixtures/block-scenario-assets.json", OriginalBlockScenarioAssets.Run, OriginalBlockScenarioAssets.Addresses);
        BlockPortCheck("G1CA3A", "res://tests/fixtures/block-g1ca3a.json", OriginalBlockG1CA3A.Run, OriginalBlockG1CA3A.Addresses);
        BlockPortCheck("G1A7AC", "res://tests/fixtures/block-g1a7ac.json", OriginalBlockG1A7AC.Run, OriginalBlockG1A7AC.Addresses);
        BlockPortCheck("G68D9", "res://tests/fixtures/block-g68d9.json", OriginalBlockG68D9.Run, OriginalBlockG68D9.Addresses);
        BlockPortCheck("G2646", "res://tests/fixtures/block-g2646.json", OriginalBlockG2646.Run, OriginalBlockG2646.Addresses);
        BlockPortCheck("G1C93F", "res://tests/fixtures/block-g1c93f.json", OriginalBlockG1C93F.Run, OriginalBlockG1C93F.Addresses);
        BlockPortCheck("G126C", "res://tests/fixtures/block-g126c.json", OriginalBlockG126C.Run, OriginalBlockG126C.Addresses);
        BlockPortCheck("G176BF", "res://tests/fixtures/block-g176bf.json", OriginalBlockG176BF.Run, OriginalBlockG176BF.Addresses);
        BlockPortCheck("G23B8E", "res://tests/fixtures/block-g23b8e.json", OriginalBlockG23B8E.Run, OriginalBlockG23B8E.Addresses);
        BlockPortCheck("GC5D8", "res://tests/fixtures/block-gc5d8.json", OriginalBlockGC5D8.Run, OriginalBlockGC5D8.Addresses);
        BlockPortCheck("G3C62", "res://tests/fixtures/block-g3c62.json", OriginalBlockG3C62.Run, OriginalBlockG3C62.Addresses);
        BlockPortCheck("G1553E", "res://tests/fixtures/block-g1553e.json", OriginalBlockG1553E.Run, OriginalBlockG1553E.Addresses);
        BlockPortCheck("G152CA", "res://tests/fixtures/block-g152ca.json", OriginalBlockG152CA.Run, OriginalBlockG152CA.Addresses);
        BlockPortCheck("G186F7", "res://tests/fixtures/block-g186f7.json", OriginalBlockG186F7.Run, OriginalBlockG186F7.Addresses);
        BlockPortCheck("G19CD6", "res://tests/fixtures/block-g19cd6.json", OriginalBlockG19CD6.Run, OriginalBlockG19CD6.Addresses);
        BlockPortCheck("G19465", "res://tests/fixtures/block-g19465.json", OriginalBlockG19465.Run, OriginalBlockG19465.Addresses);
        BlockPortCheck("G1391B", "res://tests/fixtures/block-g1391b.json", OriginalBlockG1391B.Run, OriginalBlockG1391B.Addresses);
        BlockPortCheck("G1DF08", "res://tests/fixtures/block-g1df08.json", OriginalBlockG1DF08.Run, OriginalBlockG1DF08.Addresses);
        BlockPortCheck("G1E048", "res://tests/fixtures/block-g1e048.json", OriginalBlockG1E048.Run, OriginalBlockG1E048.Addresses);
        BlockPortCheck("G1DEFE", "res://tests/fixtures/block-g1defe.json", OriginalBlockG1DEFE.Run, OriginalBlockG1DEFE.Addresses);
        BlockPortCheck("G13C8", "res://tests/fixtures/block-g13c8.json", OriginalBlockG13C8.Run, OriginalBlockG13C8.Addresses);
        BlockPortCheck("G1852D", "res://tests/fixtures/block-g1852d.json", OriginalBlockG1852D.Run, OriginalBlockG1852D.Addresses);
        BlockPortCheck("G21A7D", "res://tests/fixtures/block-g21a7d.json", OriginalBlockG21A7D.Run, OriginalBlockG21A7D.Addresses);
        BlockPortCheck("G208AA", "res://tests/fixtures/block-g208aa.json", OriginalBlockG208AA.Run, OriginalBlockG208AA.Addresses);
        BlockPortCheck("G2182F", "res://tests/fixtures/block-g2182f.json", OriginalBlockG2182F.Run, OriginalBlockG2182F.Addresses);
        BlockPortCheck("G1535", "res://tests/fixtures/block-g1535.json", OriginalBlockG1535.Run, OriginalBlockG1535.Addresses);
        BlockPortCheck("G15D0", "res://tests/fixtures/block-g15d0.json", OriginalBlockG15D0.Run, OriginalBlockG15D0.Addresses);
        BlockPortCheck("G40C4B", "res://tests/fixtures/block-g40c4b.json", OriginalBlockG40C4B.Run, OriginalBlockG40C4B.Addresses);
        BlockPortCheck("G1509A", "res://tests/fixtures/block-g1509a.json", OriginalBlockG1509A.Run, OriginalBlockG1509A.Addresses);
        BlockPortCheck("G149C3", "res://tests/fixtures/block-g149c3.json", OriginalBlockG149C3.Run, OriginalBlockG149C3.Addresses);
        BlockPortCheck("G13545", "res://tests/fixtures/block-g13545.json", OriginalBlockG13545.Run, OriginalBlockG13545.Addresses);
        BlockPortCheck("G3C39", "res://tests/fixtures/block-g3c39.json", OriginalBlockG3C39.Run, OriginalBlockG3C39.Addresses);
        BlockPortCheck("G1569D", "res://tests/fixtures/block-g1569d.json", OriginalBlockG1569D.Run, OriginalBlockG1569D.Addresses);
        BlockPortCheck("G21BA4", "res://tests/fixtures/block-g21ba4.json", OriginalBlockG21BA4.Run, OriginalBlockG21BA4.Addresses);
        BlockPortCheck("G1C9ED", "res://tests/fixtures/block-g1c9ed.json", OriginalBlockG1C9ED.Run, OriginalBlockG1C9ED.Addresses);
        BlockPortCheck("G14838", "res://tests/fixtures/block-g14838.json", OriginalBlockG14838.Run, OriginalBlockG14838.Addresses);
        BlockPortCheck("G230ED", "res://tests/fixtures/block-g230ed.json", OriginalBlockG230ED.Run, OriginalBlockG230ED.Addresses);
        BlockPortCheck("G2481", "res://tests/fixtures/block-g2481.json", OriginalBlockG2481.Run, OriginalBlockG2481.Addresses);
        BlockPortCheck("GB94", "res://tests/fixtures/block-gb94.json", OriginalBlockGB94.Run, OriginalBlockGB94.Addresses);
        BlockPortCheck("Rest", "res://tests/fixtures/block-rest.json", OriginalBlockRest.Run, OriginalBlockRest.Addresses);
        BlockPortCheck("Extra", "res://tests/fixtures/block-extra.json", OriginalBlockExtra.Run, OriginalBlockExtra.Addresses);
        BlockPortCheck("Late", "res://tests/fixtures/block-late.json", OriginalBlockLate.Run, OriginalBlockLate.Addresses);
        BlockPortCheck("More", "res://tests/fixtures/block-more.json", OriginalBlockMore.Run, OriginalBlockMore.Addresses);
    }
}
