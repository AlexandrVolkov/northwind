using System;
using System.Collections.Generic;
using System.Security.Cryptography;
using System.Text.Json;
using Godot;
using Northwind;

public partial class TestRunner
{
    private sealed class StateReadStubs(List<byte> log, bool[] cf) : IStateReadWorld, IStateWorld
    {
        private void Log(string tag, SlotRegs r)
        {
            log.Add((byte)'S'); foreach (char ch in tag) log.Add((byte)ch);
            foreach (var v in new[] { r.Eax, r.Ebx, r.Ecx, r.Edx, r.Esi, r.Edi }) log.AddRange(BitConverter.GetBytes(v));
        }
        public void Snapshot(SlotRegs r) => Log("10", r);
        public void Message(SlotRegs r) => Log("M", r);
        public bool LoadMap(SlotRegs r) { Log("2D", r); return cf[0]; }
    }

    /// <summary>Replays tests/fixtures/state-reader.json (tools/verify_state_reader.py): the state record written by FAB4 and read back by FC63, LE:1 FC63..FEC5.</summary>
    private void OriginalStateReaderChecks()
    {
        using var reference = GameData.Read<JsonDocument>("res://tests/fixtures/state-reader.json");
        var root = reference.RootElement;
        using var digest = IncrementalHash.CreateHash(HashAlgorithmName.SHA256);
        int count = 0, firstMismatch = -1, rejected = 0, read = 0, cut = 0;
        var ds = new byte[0x500000];
        foreach (var c in root.GetProperty("cases").EnumerateArray())
        {
            int I(string k) => c.GetProperty(k).GetInt32(); long L(string k) => c.GetProperty(k).GetInt64();
            Array.Clear(ds, 0, 0x4000); Array.Clear(ds, 0x400000, 0x100000); Array.Clear(ds, 0x9000, 0x100);
            var log = new List<byte>(); var dos = new TransferDosReplay(log); var cf = new bool[1];
            var rng = new Lcg((uint)L("seed")); int place = I("place");
            StateFill(ds, I("w"), I("h"), I("segments"), I("armies"), I("players"), place, rng); ds[0x1972] = (byte)I("player");
            new OriginalStateWriter(ds, dos, new StateReadStubs(log, cf)).Write();
            int cutBytes = I("cut"); if (cutBytes != 0) { var f = dos.Files["save"]; Array.Resize(ref f, Math.Max(f.Length - cutBytes, 1)); dos.Files["save"] = f; cut++; }
            log.Clear(); Array.Clear(ds, 0, 0x4000); Array.Clear(ds, 0x400000, 0x100000);
            int w = I("w"), h = I("h"), segments = I("segments"), armies = I("armies"), players = I("players"); string spoil = c.GetProperty("spoil").GetString()!;
            if (spoil == "w" || spoil == "h") { if (spoil == "w") w = w % 6 + 1; else h = h % 6 + 1; }
            if (spoil == "segments") segments = segments % 2 + 1; if (spoil == "armies") armies = armies % 2 + 1; if (spoil == "players") players = players % 8 + 1;
            int spoiledPlace = spoil == "place" ? place ^ 0x0101 : place;
            StateFill(ds, w, h, segments, armies, players, spoiledPlace, new Lcg((uint)L("noise"))); ds[0x1972] = (byte)I("player"); cf[0] = c.GetProperty("map_cf").GetBoolean();
            var box = new OriginalStateReader(ds, dos, new StateReadStubs(log, cf)); bool ok = box.Read();
            if (ok) read++; else rejected++;
            var output = new List<byte>();
            foreach (var v in new[] { box.Eax, box.Ebx, box.Ecx, box.Edx, box.Esi, box.Edi }) output.AddRange(BitConverter.GetBytes(v));
            output.AddRange(BitConverter.GetBytes((box.Cf ? 1u : 0u) | (box.Zf ? 0x40u : 0u)));
            output.AddRange(ds[0..0x4000]); output.AddRange(ds[0x9000..0x9100]); output.AddRange(ds[(int)StateHeader..((int)StateHeader + 0xf9d)]); output.AddRange(ds[(int)StateFog..((int)StateFog + 0x100)]);
            output.AddRange(ds[(int)StatePool..((int)StatePool + 0x400)]); output.AddRange(ds[(int)StateParticipants..((int)StateParticipants + 0x1a35)]); output.AddRange(log);
            var bytes = output.ToArray(); digest.AppendData(bytes);
            if (Convert.ToHexStringLower(SHA256.HashData(bytes))[..10] != c.GetProperty("sha256_prefix").GetString() && firstMismatch < 0) firstMismatch = count;
            count++;
        }
        GD.Print($"State reader: first mismatch {firstMismatch}; {read} read, {rejected} rejected, {cut} cut files");
        var summary = root.GetProperty("results").GetProperty("state");
        Check(count == summary.GetProperty("case_count").GetInt32() && count > 400 && read > 100 && rejected > 100, $"State reader reference coverage ({count} cases, {read} read, {rejected} rejected)");
        Check(Convert.ToHexStringLower(digest.GetHashAndReset()) == summary.GetProperty("sha256").GetString(), "State reader LE:1 FC63..FEC5 matches original x86");
    }
}
