using System;
using System.Collections.Generic;
using System.Security.Cryptography;
using System.Text;
using System.Text.Json;
using Godot;
using Northwind;

public partial class TestRunner
{
    /// <summary>The memory fill of a case (the same generator as Lcg in tools/verify_campaign_transfer.py).</summary>
    private sealed class Lcg(uint seed)
    {
        private uint _state = seed;
        public byte Byte() { _state = unchecked(_state * 1103515245u + 12345u); return (byte)(_state >> 16); }
        public uint U32() { uint v = 0; for (int i = 0; i < 4; i++) v |= (uint)Byte() << (8 * i); return v; }
    }

    /// <summary>The DOS calls of the send (tools/verify_campaign_transfer.py): the save file, the map objects file and a file of a given size, found by the name at DS:EDX.</summary>
    private sealed class TransferDosReplay(List<byte> log) : ISaveDos
    {
        public Dictionary<string, byte[]> Files = new(); public Dictionary<uint, string> Open = new(); public Dictionary<uint, long> Pos = new();
        public void Int21(DosRegs r, byte[] ds)
        {
            byte ah = (byte)(r.Eax >> 8), al = (byte)r.Eax;
            if (ah == 0x3d)
            {
                int end = (int)r.Edx; while (ds[end] != 0) end++;
                var name = ds[(int)r.Edx..end];
                log.Add((byte)'I'); log.Add(ah); log.Add(al); log.AddRange(BitConverter.GetBytes(r.Ebx)); log.AddRange(BitConverter.GetBytes(r.Ecx)); log.AddRange(BitConverter.GetBytes(r.Edx)); log.AddRange(name);
                string text = Encoding.ASCII.GetString(name);
                string key = text == "save\\game_00 .sav" ? "save" : text == "data\\sizefile.bin" ? "size" : "obe";
                if (!Files.ContainsKey(key)) { r.Cf = true; r.Eax = 2; return; }
                uint handle = key == "save" ? 5u : key == "obe" ? 6u : 7u; Open[handle] = key; Pos[handle] = 0; r.Cf = false; r.Eax = handle; return;
            }
            log.Add((byte)'I'); log.Add(ah); log.Add(al); log.AddRange(BitConverter.GetBytes(r.Ebx)); log.AddRange(BitConverter.GetBytes(r.Ecx)); log.AddRange(BitConverter.GetBytes(r.Edx));
            if (ah == 0x3c) { Files["save"] = []; Open[5] = "save"; Pos[5] = 0; r.Cf = false; r.Eax = 5; return; }
            if (!Open.TryGetValue(r.Ebx, out var which)) { r.Cf = true; r.Eax = 6; return; }
            var f = Files[which];
            switch (ah)
            {
                case 0x3e: Open.Remove(r.Ebx); r.Cf = false; break;
                case 0x3f:
                {
                    long avail = f.Length - Pos[r.Ebx]; int n = (int)Math.Max(0, Math.Min((long)r.Ecx, avail)); if (n > 0) Array.Copy(f, Pos[r.Ebx], ds, (int)r.Edx, n); Pos[r.Ebx] += n; r.Cf = false; r.Eax = (uint)n;
                    break;
                }
                case 0x40:
                {
                    long p = Pos[r.Ebx];
                    if (p > 0x100000) { r.Cf = true; r.Eax = 5; break; }
                    int n = (int)r.Ecx; if (p + n > f.Length) { Array.Resize(ref f, (int)(p + n)); Files[which] = f; }
                    Array.Copy(ds, (int)r.Edx, f, (int)p, n); Pos[r.Ebx] = p + n; r.Cf = false; r.Eax = (uint)n;
                    break;
                }
                case 0x42:
                {
                    long offset = ((r.Ecx & 0xffff) << 16) | (r.Edx & 0xffff);
                    long p = al == 0 ? offset : al == 1 ? Pos[r.Ebx] + offset : f.Length + offset; Pos[r.Ebx] = p;
                    uint pos = (uint)(p & 0xffffffff); r.Cf = false; r.Eax = (r.Eax & ~0xffffu) | (pos & 0xffff); r.Edx = (r.Edx & ~0xffffu) | (pos >> 16);
                    break;
                }
                default: throw new InvalidOperationException($"DOS function {ah:X}");
            }
        }
    }

    private sealed class TransferStubs(List<byte> log) : ITransferWorld
    {
        public void LeaveWorld(uint esi, uint eax) { log.Add((byte)'S'); log.Add((byte)'9'); log.AddRange(BitConverter.GetBytes(esi)); log.AddRange(BitConverter.GetBytes(eax)); }
        public void ClearOccupancy(uint esi, uint eax) { log.Add((byte)'S'); log.Add((byte)'4'); log.AddRange(BitConverter.GetBytes(esi)); log.AddRange(BitConverter.GetBytes(eax)); }
    }

    /// <summary>Replays tests/fixtures/campaign-transfer.json (tools/verify_campaign_transfer.py): the send of an object to another map, LE:1 0x103EC..0x10798.</summary>
    private void OriginalCampaignTransferChecks()
    {
        using var reference = GameData.Read<JsonDocument>("res://tests/fixtures/campaign-transfer.json");
        var root = reference.RootElement;
        using var digest = IncrementalHash.CreateHash(HashAlgorithmName.SHA256);
        int count = 0, firstMismatch = -1, sent = 0, hero = 0;
        int only = int.TryParse(System.Environment.GetEnvironmentVariable("DEBUG_CASE"), out var d) ? d : -1;
        var ds = new byte[0x500000];
        const uint Object = 0x400100, Templates = 0x401000, Buffer = 0x410000;
        byte[] saveName = Encoding.ASCII.GetBytes("save\\game_00 .sav\0"), sizeName = Encoding.ASCII.GetBytes("data\\sizefile.bin\0");
        foreach (var c in root.GetProperty("cases").EnumerateArray())
        {
            int I(string k) => c.GetProperty(k).GetInt32(); long L(string k) => c.GetProperty(k).GetInt64();
            Array.Clear(ds, 0, 0x4000); Array.Clear(ds, 0x400000, 0x100000);
            var log = new List<byte>(); var dos = new TransferDosReplay(log);
            int cl = I("cl"), ch = I("ch"), owner = I("owner");
            if (c.GetProperty("file").ValueKind != JsonValueKind.Null)
            {
                var file = new List<byte>(); var records = c.GetProperty("records");
                file.AddRange(BitConverter.GetBytes((uint)records.GetArrayLength()));
                foreach (var rec in records.EnumerateArray())
                {
                    var data = new List<byte>();
                    foreach (var item in rec[1].EnumerateArray()) { if (item.ValueKind == JsonValueKind.Number) data.AddRange(new byte[item.GetInt32()]); else data.AddRange(Convert.FromHexString(item.GetString()!)); }
                    file.AddRange(BitConverter.GetBytes((uint)data.Count)); file.AddRange(BitConverter.GetBytes((uint)((ch << 24) | (cl << 16) | rec[0].GetInt32()))); file.AddRange(data);
                }
                dos.Files["save"] = file.ToArray();
            }
            var obe = new byte[0x400]; obe[1] = (byte)I("obe_k"); int at = I("obe_k") + 0xf + 0x72 * owner + 2; sizeName.CopyTo(obe, at);
            dos.Files["obe"] = obe; dos.Files["size"] = new byte[I("size_file")];
            var rng = new Lcg((uint)L("seed"));
            void W(int where, byte[] bytes) => bytes.CopyTo(ds, where);
            W(0x2b8, saveName); W(0x190, Encoding.ASCII.GetBytes("data\\MAP_00.OBE\0"));
            W(0x1cc5, [(byte)I("w"), (byte)I("h")]); W(0x6c6, [(byte)I("owners")]); W(0x1972, [(byte)I("current")]); W(0x696, BitConverter.GetBytes(Buffer));
            for (int i = 0; i < 0x30; i++) ds[0x1e2b + i] = (byte)(rng.Byte() % 100);
            var participants = new byte[0xf5 * 8]; for (int i = 0; i < participants.Length; i++) participants[i] = rng.Byte(); W(0x97a, participants);
            int k = 0; foreach (var v in c.GetProperty("counters").EnumerateArray()) BitConverter.GetBytes((uint)v.GetInt64()).CopyTo(ds, 0x1f45 + 4 * k++);
            ds[0x1f00] = rng.Byte(); ds[0x1f01] = rng.Byte();
            W(0x1cc7, BitConverter.GetBytes(rng.U32())); for (int i = 0; i < 16; i++) ds[0x19c7 + i] = rng.Byte();
            for (int army = 0; army < 3; army++) W(0x6ca + army * 0x56 + 4, BitConverter.GetBytes((uint)(Templates + army * 0x400)));
            var template = new byte[0xab]; for (int i = 0; i < template.Length; i++) template[i] = rng.Byte();
            template[0] = (byte)I("size"); BitConverter.GetBytes((uint)L("flags")).CopyTo(template, 0x40);
            W((int)Templates + I("army") * 0x400 + I("template") * 0xab, template);
            var record = new byte[0x100]; for (int i = 0; i < record.Length; i++) record[i] = rng.Byte();
            record[0] = (byte)I("army"); record[3] = (byte)owner; record[0xe] = (byte)I("template"); W((int)Object, record);
            var box = new OriginalCampaignTransfer(ds, dos, new TransferStubs(log));
            box.Send(Object, (byte)cl, (byte)ch, (uint)L("eax"), (uint)L("ebx"));
            var output = new List<byte>();
            output.AddRange(BitConverter.GetBytes(box.Eax)); output.AddRange(BitConverter.GetBytes((box.Cf ? 1u : 0u) | (box.Zf ? 0x40u : 0u) | (box.Sf ? 0x80u : 0u))); output.AddRange(BitConverter.GetBytes(box.Esi));
            output.AddRange(ds[0..0x4000]); output.AddRange(ds[(int)Buffer..((int)Buffer + 0x3000)]); output.AddRange(ds[(int)Object..((int)Object + 0x100)]); output.AddRange(log);
            output.Add((byte)'F'); if (dos.Files.TryGetValue("save", out var saved)) output.AddRange(saved); else output.Add(0xff);
            var bytes = output.ToArray(); digest.AppendData(bytes);
            string hex = Convert.ToHexStringLower(SHA256.HashData(bytes))[..10];
            if (box.Eax == 0 || (box.Eax & 0xff) == 0) { sent++; if (((L("flags") >> 8) & 15) == 15) hero++; }
            if (hex != c.GetProperty("sha256_prefix").GetString()) { if (firstMismatch < 0) firstMismatch = count; if (only == count) GD.Print("CSHARP " + Convert.ToHexStringLower(bytes)); }
            count++;
        }
        GD.Print($"Campaign transfer: first mismatch {firstMismatch}; {sent} objects sent, {hero} leaders");
        var summary = root.GetProperty("results").GetProperty("send");
        Check(count == summary.GetProperty("case_count").GetInt32() && sent > 100 && hero > 20, $"Campaign transfer reference coverage ({count} cases, {sent} sent, {hero} leaders)");
        Check(Convert.ToHexStringLower(digest.GetHashAndReset()) == summary.GetProperty("sha256").GetString(), "Campaign transfer LE:1 103EC..10798 matches original x86");
    }
}
