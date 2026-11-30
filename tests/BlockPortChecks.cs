using System.Security.Cryptography;
using Godot;
using System.Text.Json;
using Northwind;

public partial class TestRunner
{
    /// <summary>The recorded stubs of the calls to the procedures that are not translated: EAX, ECX, EDX from a mix of the target and the number of the call (as tools/xlate_x86.py).</summary>
    private sealed class BlockWorld : IX86World
    {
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
            s.M.Log.Add((byte)'C'); s.M.Log.AddRange(BitConverter.GetBytes(target)); s.R[0] = v[0]; s.R[1] = v[1]; s.R[2] = v[2];
        }
    }

    private static readonly uint[] Extreme = [0, 1, 0x7f, 0x80, 0xff, 0x7fff, 0x8000, 0xffff, 0x7fffffff, 0x80000000, 0xffffffff, 0xfffffffe];
    private void BlockPortCheck(string name, string fixture, Action<uint, X86State> run, uint[] addresses)
    {
        using var reference = GameData.Read<JsonDocument>(fixture);
        var root = reference.RootElement; int inputs = root.GetProperty("inputs").GetInt32(); int bad = 0, count = 0;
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
                uint fl = v[13] & 7; var s = new X86State { W = new BlockWorld() }; s.R[4] = X86Memory.StackLow + 0x8000; s.M.Write32(s.R[4], 0x7ffffff0);
                s.R[0] = regs[0]; s.R[1] = regs[1]; s.R[2] = regs[2]; s.R[3] = regs[3]; s.R[5] = regs[4]; s.R[6] = regs[5]; s.R[7] = regs[6]; s.Cf = (fl & 1) != 0; s.Zf = ((fl >> 1) & 1) != 0; s.Sf = ((fl >> 2) & 1) != 0;
                run(address, s);
                var o = new List<byte>(); foreach (int r in new[] { 0, 1, 2, 3, 5, 6, 7 }) o.AddRange(BitConverter.GetBytes(s.R[r]));
                o.Add((byte)((s.Cf ? 1 : 0) | (s.Zf ? 2 : 0) | (s.Sf ? 4 : 0) | (s.Of ? 8 : 0))); o.AddRange(BitConverter.GetBytes((uint)s.M.Log.Count)); o.AddRange(s.M.Log);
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
        BlockPortCheck("Rest", "res://tests/fixtures/block-rest.json", OriginalBlockRest.Run, OriginalBlockRest.Addresses);
        BlockPortCheck("Extra", "res://tests/fixtures/block-extra.json", OriginalBlockExtra.Run, OriginalBlockExtra.Addresses);
        BlockPortCheck("Late", "res://tests/fixtures/block-late.json", OriginalBlockLate.Run, OriginalBlockLate.Addresses);
        BlockPortCheck("More", "res://tests/fixtures/block-more.json", OriginalBlockMore.Run, OriginalBlockMore.Addresses);
    }
}
