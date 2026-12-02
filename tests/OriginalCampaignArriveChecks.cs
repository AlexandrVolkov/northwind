using System;
using System.Collections.Generic;
using System.Security.Cryptography;
using System.Text;
using System.Text.Json;
using Godot;
using Northwind;

public partial class TestRunner
{
    private sealed class ArriveStubs(List<byte> log, bool[] probe, bool[] alloc) : IArriveWorld
    {
        private int _probe, _alloc;
        public int Allocated => _alloc;
        public bool Allocate(uint eax, uint ebx, out uint edi)
        {
            int i = _alloc++; bool zf = alloc[i % 8];
            log.Add((byte)'S'); log.Add((byte)'A'); log.AddRange(BitConverter.GetBytes(eax)); log.AddRange(BitConverter.GetBytes(ebx));
            edi = zf ? 0x440000u + 0x100u * (uint)(i % 16) : 0; return zf;
        }
        public bool Probe(uint eax, uint ebx, uint ecx, uint edx)
        {
            int i = _probe++;
            log.Add((byte)'S'); log.Add((byte)'P'); log.AddRange(BitConverter.GetBytes(eax)); log.AddRange(BitConverter.GetBytes(ebx)); log.AddRange(BitConverter.GetBytes(ecx)); log.AddRange(BitConverter.GetBytes(edx));
            return probe[i % 8];
        }
        public void Occupy(uint eax, uint esi) { log.Add((byte)'S'); log.Add((byte)'4'); log.AddRange(BitConverter.GetBytes(esi)); log.AddRange(BitConverter.GetBytes(eax)); }
    }

    /// <summary>Replays tests/fixtures/campaign-arrive.json (tools/verify_campaign_arrive.py): the arrival of the objects on the map of destination, LE:1 0x10802..0x10B74.</summary>
    private void OriginalCampaignArriveChecks()
    {
        using var reference = GameData.Read<JsonDocument>("res://tests/fixtures/campaign-arrive.json");
        var root = reference.RootElement;
        using var digest = IncrementalHash.CreateHash(HashAlgorithmName.SHA256);
        int count = 0, firstMismatch = -1, arrived = 0;
        int only = int.TryParse(System.Environment.GetEnvironmentVariable("DEBUG_CASE"), out var d) ? d : -1;
        var ds = new byte[0x500000];
        const uint Templates = 0x401000, Buffer = 0x410000, Dest = 0x430000, New = 0x440000;
        byte[] saveName = Encoding.ASCII.GetBytes("save\\game_00 .sav\0");
        foreach (var c in root.GetProperty("cases").EnumerateArray())
        {
            int I(string k) => c.GetProperty(k).GetInt32();
            Array.Clear(ds, 0, 0x4000); Array.Clear(ds, 0x400000, 0x100000);
            var log = new List<byte>(); var dos = new TransferDosReplay(log);
            if (c.GetProperty("file").ValueKind != JsonValueKind.Null)
            {
                var file = new List<byte>(); var records = c.GetProperty("records");
                file.AddRange(BitConverter.GetBytes((uint)records.GetArrayLength()));
                foreach (var rec in records.EnumerateArray())
                {
                    var data = new List<byte>(); int kind = rec[0].GetInt32();
                    foreach (var item in rec[1].EnumerateArray()) { if (item.ValueKind == JsonValueKind.Number) data.AddRange(new byte[item.GetInt32()]); else data.AddRange(Convert.FromHexString(item.GetString()!)); }
                    uint key = kind == 0x11 ? (uint)((I("ppy") << 24) | (I("ppx") << 16) | kind) : (uint)((I("py") << 24) | (I("px") << 16) | kind);
                    file.AddRange(BitConverter.GetBytes((uint)data.Count)); file.AddRange(BitConverter.GetBytes(key)); file.AddRange(data);
                }
                dos.Files["save"] = file.ToArray();
            }
            dos.Files["obe"] = new byte[0x400]; dos.Files["size"] = [];
            var lcg = new Lcg((uint)c.GetProperty("seed").GetInt64());
            void W(int where, byte[] bytes) => bytes.CopyTo(ds, where);
            W(0x2b8, saveName); W(0x1cc7, [(byte)I("px"), (byte)I("py")]); W(0x6c6, [(byte)I("owners"), (byte)I("armies")]); W(0x1972, [(byte)I("current")]);
            W(0x696, BitConverter.GetBytes(Buffer)); W(0x6aa, BitConverter.GetBytes(0x400000u)); W(0x18e6, [.. BitConverter.GetBytes((uint)I("bx")), .. BitConverter.GetBytes((uint)I("by"))]);
            var table = new byte[256]; for (int i = 0; i < 256; i++) table[i] = lcg.Byte(); W(0x297e, table);
            W(0x19eb, [lcg.Byte(), lcg.Byte()]);
            var participants = new byte[0xf5 * 8]; for (int i = 0; i < participants.Length; i++) participants[i] = lcg.Byte(); W(0x97a, participants);
            var stat = new byte[12]; for (int i = 0; i < 12; i++) stat[i] = lcg.Byte(); W(0x1c62, stat);
            for (int army = 0; army < 3; army++)
            {
                int bse = 0x6ca + army * 0x56;
                W(bse + 4, BitConverter.GetBytes((uint)(Templates + army * 0x400))); W(bse, BitConverter.GetBytes((uint)(Dest + I("plen")))); W(bse + 0x51, BitConverter.GetBytes(Dest));
                for (int j = 0; j < 8; j++) if (bse + 0x15 + 4 * j < bse + 0x51) W(bse + 0x15 + 4 * j, BitConverter.GetBytes((uint)(Dest + (7 - j) * 0x100)));
            }
            for (int army = 0; army < 3; army++)
                for (int tmpl = 0; tmpl < 4; tmpl++)
                {
                    var t = new byte[0xab]; for (int i = 0; i < t.Length; i++) t[i] = lcg.Byte();
                    t[0] = (byte)I("size"); uint flags = BitConverter.ToUInt32(t, 0x40);
                    BitConverter.GetBytes(lcg.Byte() < 80 ? flags | 0x40000u : flags & ~0x40000u).CopyTo(t, 0x40);
                    W((int)Templates + army * 0x400 + tmpl * 0xab, t);
                }
            for (int i = 0; i < 16; i++) W((int)New + 0x100 * i + 0x10, BitConverter.GetBytes(lcg.U32()));
            bool[] Flags(string name) { var a = new bool[8]; int n = 0; foreach (var v in c.GetProperty(name).EnumerateArray()) a[n++] = v.GetBoolean(); return a; }
            var stubs = new ArriveStubs(log, Flags("zf_probe"), Flags("zf_alloc"));
            var box = new OriginalCampaignArrive(ds, dos, stubs);
            box.Arrive();
            var output = new List<byte>();
            foreach (var r in new[] { box.Eax, box.Ebx, box.Ecx, box.Edx, box.Esi, box.Edi, box.Ebp }) output.AddRange(BitConverter.GetBytes(r));
            output.AddRange(BitConverter.GetBytes(box.Zf ? 0x40u : 0u));
            output.AddRange(ds[0..0x4000]); output.AddRange(ds[(int)Buffer..((int)Buffer + 0x6000)]); output.AddRange(ds[(int)Dest..((int)Dest + 0x1000)]); output.AddRange(ds[(int)New..((int)New + 0x1000)]); output.AddRange(log);
            output.Add((byte)'F'); if (dos.Files.TryGetValue("save", out var saved)) output.AddRange(saved); else output.Add(0xff);
            var bytes = output.ToArray(); digest.AppendData(bytes);
            string hex = Convert.ToHexStringLower(SHA256.HashData(bytes))[..10];
            arrived += stubs.Allocated > 0 ? 1 : 0;
            if (hex != c.GetProperty("sha256_prefix").GetString()) { if (firstMismatch < 0) firstMismatch = count; if (only == count) GD.Print("CSHARP " + Convert.ToHexStringLower(bytes)); }
            count++;
        }
        GD.Print($"Campaign arrive: first mismatch {firstMismatch}; {arrived} cases with new objects");
        var summary = root.GetProperty("results").GetProperty("arrive");
        Check(count == summary.GetProperty("case_count").GetInt32() && arrived > 200, $"Campaign arrive reference coverage ({count} cases, {arrived} with objects)");
        Check(Convert.ToHexStringLower(digest.GetHashAndReset()) == summary.GetProperty("sha256").GetString(), "Campaign arrive LE:1 10802..10B74 matches original x86");
    }
}
