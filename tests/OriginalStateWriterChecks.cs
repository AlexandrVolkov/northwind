using System;
using System.Collections.Generic;
using System.Security.Cryptography;
using System.Text.Json;
using Godot;
using Northwind;

public partial class TestRunner
{
    private const uint StateHeader = 0x410000, StateFog = 0x420000, StateTable = 0x421000, StatePlanes = 0x422000, StatePool = 0x430000, StateRoutes = 0x450000, StateExtra = 0x460000, StateParticipants = 0x470000, StateArmies = 0x480000;

    /// <summary>The memory of a case of the state writer/reader (the same generator as sw.fill in tools/verify_state_writer.py).</summary>
    private static void StateFill(byte[] ds, int w, int h, int segments, int armies, int players, int place, Lcg rng)
    {
        const uint Header = StateHeader, Fog = StateFog, Table = StateTable, Planes = StatePlanes, Pool = StatePool, Routes = StateRoutes, Extra = StateExtra, Participants = StateParticipants, Armies = StateArmies;
        void P32(int at, uint v) => BitConverter.GetBytes(v).CopyTo(ds, at);
        "save\\game_00 .sav\0"u8.CopyTo(ds.AsSpan(0x2b8));
        P32(0x696, Header); P32(0x18da, Fog); P32(0x18ee, Table); P32(0x18ce, Planes); P32(0x6aa, Pool); P32(0x6b6, Routes); P32(0x6b2, Extra); P32(0x6ba, Participants);
        P32(0x18de, (uint)w); P32(0x18e2, (uint)h); ds[0x6c6] = (byte)segments; ds[0x6c7] = (byte)armies; ds[0x6c8] = (byte)players;
        void Rand(int at, int n) { for (int i = 0; i < n; i++) ds[at + i] = rng.Byte(); }
        Rand(0x9099, 0x13); Rand(0x180, 0xd); Rand(0x97a, 0xf50);
        ds[0x1ec5] = rng.Byte(); P32(0x190e, rng.U32()); P32(0x1912, rng.U32()); P32(0x1ca9, rng.U32()); P32(0x3cda, rng.U32());
        Rand(0x19e8, 5); Rand(0x1c8e, 9); Rand(0x1c97, 8);
        ds[0x1cc7] = (byte)(place & 255); ds[0x1cc8] = (byte)(place >> 8);
        int cells = w * h;
        Rand((int)Fog, cells); Rand((int)Table, 4 * cells); Rand((int)Planes, 12 * cells);
        Rand((int)Pool, segments * 0x10000); Rand((int)Routes, segments * 0x2000); Rand((int)Extra, 0x8000); Rand((int)Participants, players * 0x1a35);
        for (int k = 0; k < armies; k++)
        {
            uint start = Armies + (uint)k * 0x2000, size = rng.U32() % 0x300;
            P32(0x6ca + 0x56 * k, start + size); P32(0x6ca + 0x56 * k + 0x51, start); Rand((int)start, (int)size);
        }
    }

    private sealed class StateStubs(List<byte> log) : IStateWorld
    {
        public void Snapshot(SlotRegs r)
        {
            log.Add((byte)'S'); log.Add((byte)'1'); log.Add((byte)'0');
            foreach (var v in new[] { r.Eax, r.Ebx, r.Ecx, r.Edx, r.Esi, r.Edi }) log.AddRange(BitConverter.GetBytes(v));
        }
    }

    /// <summary>Replays tests/fixtures/state-writer.json (tools/verify_state_writer.py): the writer of the state record 0x11, LE:1 FAB4..FC62.</summary>
    private void OriginalStateWriterChecks()
    {
        using var reference = GameData.Read<JsonDocument>("res://tests/fixtures/state-writer.json");
        var root = reference.RootElement;
        using var digest = IncrementalHash.CreateHash(HashAlgorithmName.SHA256);
        int count = 0, firstMismatch = -1, replaced = 0;
        var ds = new byte[0x500000];
        const uint Header = StateHeader;
        foreach (var c in root.GetProperty("cases").EnumerateArray())
        {
            int I(string k) => c.GetProperty(k).GetInt32(); long L(string k) => c.GetProperty(k).GetInt64();
            Array.Clear(ds, 0, 0x4000); Array.Clear(ds, 0x400000, 0x100000); Array.Clear(ds, 0x9000, 0x100);
            var log = new List<byte>(); var dos = new TransferDosReplay(log);
            var rng = new Lcg((uint)L("seed")); int place = I("place"); string before = c.GetProperty("before").GetString()!;
            if (before != "none")
            {
                var records = new List<(uint Key, int Size)> { (0x22, 4) };
                if (before == "old") records.Insert(rng.Byte() % 2, (((uint)(place >> 8) << 24) | ((uint)(place & 255) << 16) | 0x11, I("old_size")));
                var file = new List<byte>(BitConverter.GetBytes((uint)records.Count));
                foreach (var (key, size) in records) { file.AddRange(BitConverter.GetBytes((uint)size)); file.AddRange(BitConverter.GetBytes(key)); file.AddRange(new byte[size]); }
                dos.Files["save"] = file.ToArray(); if (before == "old") replaced++;
            }
            StateFill(ds, I("w"), I("h"), I("segments"), I("armies"), I("players"), place, rng);
            var box = new OriginalStateWriter(ds, dos, new StateStubs(log)); box.Write();
            var output = new List<byte>();
            foreach (var v in new[] { box.Eax, box.Ebx, box.Ecx, box.Edx, box.Esi, box.Edi }) output.AddRange(BitConverter.GetBytes(v));
            output.AddRange(BitConverter.GetBytes((box.Cf ? 1u : 0u) | (box.Zf ? 0x40u : 0u)));
            output.AddRange(ds[0..0x4000]); output.AddRange(ds[0x9000..0x9100]); output.AddRange(ds[(int)Header..((int)Header + 0xf9d)]); output.AddRange(log);
            output.Add((byte)'F'); if (dos.Files.TryGetValue("save", out var saved)) output.AddRange(saved); else output.Add(0xff);
            var bytes = output.ToArray(); digest.AppendData(bytes);
            if (Convert.ToHexStringLower(SHA256.HashData(bytes))[..10] != c.GetProperty("sha256_prefix").GetString() && firstMismatch < 0) firstMismatch = count;
            count++;
        }
        GD.Print($"State writer: first mismatch {firstMismatch}; {replaced} cases with an old record");
        var summary = root.GetProperty("results").GetProperty("state");
        Check(count == summary.GetProperty("case_count").GetInt32() && count > 300 && replaced > 60, $"State writer reference coverage ({count} cases, {replaced} with an old record)");
        Check(Convert.ToHexStringLower(digest.GetHashAndReset()) == summary.GetProperty("sha256").GetString(), "State writer LE:1 FAB4..FC62 matches original x86");
    }
}
