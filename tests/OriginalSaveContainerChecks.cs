using System;
using System.Collections.Generic;
using System.Security.Cryptography;
using System.Text.Json;
using Godot;
using Northwind;

public partial class TestRunner
{
    /// <summary>The DOS calls of the save container over one file in memory (tools/verify_save_container.py): every call is written to the log with its registers.</summary>
    private sealed class SaveDosReplay(List<byte> log) : ISaveDos
    {
        public byte[]? File; public long Position;
        public void Int21(DosRegs r, byte[] ds)
        {
            byte ah = (byte)(r.Eax >> 8), al = (byte)r.Eax;
            log.Add((byte)'I'); log.Add(ah); log.Add(al); log.AddRange(BitConverter.GetBytes(r.Ebx)); log.AddRange(BitConverter.GetBytes(r.Ecx)); log.AddRange(BitConverter.GetBytes(r.Edx));
            if (ah is 0x3e or 0x3f or 0x40 or 0x42 && File == null) { r.Cf = true; r.Eax = 6; return; }
            switch (ah)
            {
                case 0x3d:
                    if (File == null) { r.Cf = true; r.Eax = 2; } else { Position = 0; r.Cf = false; r.Eax = 5; }
                    break;
                case 0x3c: File = []; Position = 0; r.Cf = false; r.Eax = 5; break;
                case 0x3e: r.Cf = false; break;
                case 0x3f:
                {
                    long avail = File!.Length - Position; int n = (int)Math.Max(0, Math.Min((long)r.Ecx, avail)); if (n > 0) Array.Copy(File, Position, ds, (int)r.Edx, n); Position += n; r.Cf = false; r.Eax = (uint)n;
                    break;
                }
                case 0x40:
                {
                    if (Position > 0x100000) { r.Cf = true; r.Eax = 5; break; }
                    int n = (int)r.Ecx; if (Position + n > File!.Length) Array.Resize(ref File, (int)(Position + n));
                    Array.Copy(ds, (int)r.Edx, File, (int)Position, n); Position += n; r.Cf = false; r.Eax = (uint)n;
                    break;
                }
                case 0x42:
                {
                    long offset = ((r.Ecx & 0xffff) << 16) | (r.Edx & 0xffff);
                    Position = al == 0 ? offset : al == 1 ? Position + offset : File!.Length + offset;
                    uint pos = (uint)(Position & 0xffffffff); r.Cf = false; r.Eax = (r.Eax & ~0xffffu) | (pos & 0xffff); r.Edx = (r.Edx & ~0xffffu) | (pos >> 16);
                    break;
                }
                default: throw new InvalidOperationException($"DOS function {ah:X}");
            }
        }
    }

    /// <summary>Replays tests/fixtures/save-container.json (tools/verify_save_container.py): the container of the saves, LE:1 F8E1..FA88.</summary>
    private void OriginalSaveContainerChecks()
    {
        using var reference = GameData.Read<JsonDocument>("res://tests/fixtures/save-container.json");
        var root = reference.RootElement;
        using var digest = IncrementalHash.CreateHash(HashAlgorithmName.SHA256);
        int count = 0, firstMismatch = -1, found = 0;
        int only = int.TryParse(System.Environment.GetEnvironmentVariable("DEBUG_CASE"), out var d) ? d : -1;
        int[] globals = [0x3cfc, 0x3d00, 0x3d04, 0x3d08, 0x3d0c, 0x3d10];
        foreach (var c in root.GetProperty("cases").EnumerateArray())
        {
            var ds = new byte[0x7000]; var log = new List<byte>(); var dos = new SaveDosReplay(log);
            dos.File = c.GetProperty("file").ValueKind == JsonValueKind.Null ? null : Convert.FromHexString(c.GetProperty("file").GetString()!);
            System.Text.Encoding.ASCII.GetBytes("save\\game_00 .sav\0").CopyTo(ds, 0x2b8);
            int g = 0; foreach (var v in c.GetProperty("g").EnumerateArray()) BitConverter.GetBytes((uint)v.GetInt64()).CopyTo(ds, globals[g++]);
            Array.Fill(ds, (byte)c.GetProperty("fill").GetInt32(), 0x6000, 256);
            var output = new List<byte>();
            foreach (var op in c.GetProperty("ops").EnumerateArray())
            {
                string kind = op[0].GetString()!; log.Clear(); var box = new OriginalSaveContainer(ds, dos);
                switch (kind)
                {
                    case "find": box.Find((uint)op[1].GetInt64()); break;
                    case "create": box.Create((uint)op[1].GetInt64()); break;
                    case "findorcreate": box.FindOrCreate((uint)op[1].GetInt64()); break;
                    case "seek": box.SeekIn((uint)op[1].GetInt64()); break;
                    case "close": box.Finish(); break;
                    case "read": box.Read((uint)op[1].GetInt64(), 0x6000); break;
                    case "write": { var data = Convert.FromHexString(op[1].GetString()!); data.CopyTo(ds, 0x6000); box.Write((uint)data.Length, 0x6000); break; }
                }
                if (kind == "find" && !box.Cf) found++;
                output.AddRange(BitConverter.GetBytes(box.Eax)); output.AddRange(BitConverter.GetBytes((box.Cf ? 1u : 0u) | (box.Zf ? 0x40u : 0u))); output.AddRange(BitConverter.GetBytes(box.Ecx));
                foreach (int at in globals) output.AddRange(ds[at..(at + 4)]);
                output.AddRange(ds[0x6000..0x6040]); output.AddRange(log);
            }
            output.Add((byte)'F'); if (dos.File != null) output.AddRange(dos.File); else output.Add(0xff);
            var bytes = output.ToArray(); digest.AppendData(bytes);
            string hex = Convert.ToHexStringLower(SHA256.HashData(bytes))[..10];
            if (hex != c.GetProperty("sha256_prefix").GetString()) { if (firstMismatch < 0) firstMismatch = count; if (only == count) GD.Print("CSHARP " + Convert.ToHexStringLower(bytes)); }
            count++;
        }
        GD.Print($"Save container: first mismatch {firstMismatch}; {found} records found");
        var summary = root.GetProperty("results").GetProperty("save");
        Check(count == summary.GetProperty("case_count").GetInt32() && found > 100, $"Save container reference coverage ({count} cases, {found} records found)");
        Check(Convert.ToHexStringLower(digest.GetHashAndReset()) == summary.GetProperty("sha256").GetString(), "Save container LE:1 F8E1..FA88 matches original x86");
    }
}
