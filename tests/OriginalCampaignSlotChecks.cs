using System;
using System.Collections.Generic;
using System.Security.Cryptography;
using System.Text.Json;
using Godot;
using Northwind;

public partial class TestRunner
{
    private sealed class SlotStubs(List<byte> log, bool[] cf) : ISlotWorld
    {
        private void Log(char tag, SlotRegs r)
        {
            log.Add((byte)'S'); log.Add((byte)tag);
            foreach (var v in new[] { r.Eax, r.Ebx, r.Ecx, r.Edx, r.Esi, r.Edi }) log.AddRange(BitConverter.GetBytes(v));
        }
        public void SaveState(SlotRegs r) => Log('F', r);
        public void Message(SlotRegs r) => Log('M', r);
        public void LoadPlace(SlotRegs r) => Log('3', r);
        public bool Check(uint eax) { log.Add((byte)'S'); log.Add((byte)'3'); log.Add((byte)'3'); log.AddRange(BitConverter.GetBytes(eax)); return cf[0]; }
    }

    /// <summary>Replays tests/fixtures/campaign-slot.json (tools/verify_campaign_slot.py): the slot record 0x99 written by FEC6 and read back by FF3A, LE:1 FEC6..10004.</summary>
    private void OriginalCampaignSlotChecks()
    {
        using var reference = GameData.Read<JsonDocument>("res://tests/fixtures/campaign-slot.json");
        var root = reference.RootElement;
        using var digest = IncrementalHash.CreateHash(HashAlgorithmName.SHA256);
        int count = 0, firstMismatch = -1, failed = 0, missing = 0;
        var ds = new byte[0x500000];
        const uint Regions = 0x420000;
        foreach (var c in root.GetProperty("cases").EnumerateArray())
        {
            int I(string k) => c.GetProperty(k).GetInt32(); long L(string k) => c.GetProperty(k).GetInt64();
            Array.Clear(ds, 0, 0x4000); Array.Clear(ds, 0x400000, 0x100000); Array.Clear(ds, 0x9000, 0x100);
            var log = new List<byte>(); var dos = new TransferDosReplay(log); var cf = new bool[1];
            var rng = new Lcg((uint)L("seed"));
            string before = c.GetProperty("before").GetString()!;
            if (before != "none")
            {
                var records = new List<(uint Key, int Size)> { ((uint)I("other"), 4) };
                if (before == "old") records.Insert(rng.Byte() % 2, (0x99, I("old_size")));
                var file = new List<byte>(BitConverter.GetBytes((uint)records.Count));
                foreach (var (key, size) in records) { file.AddRange(BitConverter.GetBytes((uint)size)); file.AddRange(BitConverter.GetBytes(key)); file.AddRange(new byte[size]); }
                dos.Files["save"] = file.ToArray();
            }
            void Fill(long message, Lcg r)
            {
                "save\\game_00 .sav\0"u8.CopyTo(ds.AsSpan(0x2b8)); ds[0x1972] = (byte)I("player"); BitConverter.GetBytes((uint)message).CopyTo(ds, 0x1cad);
                BitConverter.GetBytes(r.U32()).CopyTo(ds, 0x1cb1);
                for (int i = 0; i < 16; i++) ds[0x1cb5 + i] = r.Byte();
                for (int i = 0; i < 0x200; i++) ds[0x1cc5 + i] = r.Byte();
                ds[0x6c9] = (byte)I("count"); BitConverter.GetBytes(Regions).CopyTo(ds, 0x3e87);
                for (int i = 0; i < 0x20; i++) ds[0x1f45 + i] = r.Byte();
                BitConverter.GetBytes(r.U32()).CopyTo(ds, 0x1ca9);
                for (int i = 0; i < 0x16 * 8 + 2; i++) ds[0x1cdf + i] = r.Byte();
                ds[0x1f00] = r.Byte(); ds[0x1f01] = r.Byte(); ds[0x908d] = (byte)I("flag");
                for (int i = 0; i < 0x841 * Math.Max(I("count"), 1); i++) ds[(int)Regions + i] = r.Byte();
            }
            var output = new List<byte>();
            void Stage(bool write)
            {
                var box = new OriginalCampaignSlot(ds, dos, new SlotStubs(log, cf));
                if (write) box.Write(); else box.Read();
                foreach (var v in new[] { box.Eax, box.Ebx, box.Ecx, box.Edx, box.Esi, box.Edi }) output.AddRange(BitConverter.GetBytes(v));
                output.AddRange(BitConverter.GetBytes((box.Cf ? 1u : 0u) | (box.Zf ? 0x40u : 0u)));
                output.AddRange(ds[0..0x4000]); output.AddRange(ds[0x9000..0x9100]); output.AddRange(ds[(int)Regions..((int)Regions + 0x841 * Math.Max(I("count"), 1))]); output.AddRange(log);
                output.Add((byte)'F'); if (dos.Files.TryGetValue("save", out var saved)) output.AddRange(saved); else output.Add(0xff);
            }
            Fill(L("message"), rng);
            bool readFirst = c.GetProperty("read_first").GetBoolean();
            if (!readFirst) Stage(true);
            log.Clear(); Array.Clear(ds, 0, 0x4000); Array.Clear(ds, (int)Regions, 0x841 * 26);
            Fill(readFirst ? L("message") : (L("message") ^ 0x5a5a5a5a) & 0xffffffff, new Lcg((uint)L("seed") ^ 0x1234567u));
            cf[0] = c.GetProperty("read_cf").GetBoolean(); Stage(false);
            var bytes = output.ToArray(); digest.AppendData(bytes);
            string hex = Convert.ToHexStringLower(SHA256.HashData(bytes))[..10];
            if (cf[0]) failed++; if (before == "none" && readFirst) missing++;
            if (hex != c.GetProperty("sha256_prefix").GetString() && firstMismatch < 0) firstMismatch = count;
            count++;
        }
        GD.Print($"Campaign slot: first mismatch {firstMismatch}; {failed} failed checks, {missing} reads of a missing file");
        var summary = root.GetProperty("results").GetProperty("slot");
        Check(count == summary.GetProperty("case_count").GetInt32() && count > 600 && failed > 40 && missing > 5, $"Campaign slot reference coverage ({count} cases, {failed} failed checks, {missing} missing files)");
        Check(Convert.ToHexStringLower(digest.GetHashAndReset()) == summary.GetProperty("sha256").GetString(), "Campaign slot LE:1 FEC6..10004 matches original x86");
    }
}
