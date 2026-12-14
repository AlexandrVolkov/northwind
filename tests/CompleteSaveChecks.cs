using System;
using System.IO;
using System.Security.Cryptography;
using System.Text.Json;
using Northwind;
using static System.Buffers.Binary.BinaryPrimitives;

public partial class TestRunner
{
    private const int CompleteRegions = 0x4f4000, CompleteStates = 0x4da000;

    /// <summary>Bridge the translated FEC6 to the state writer and the in-memory DOS file.</summary>
    private sealed class CompleteWorld(byte[] ds, TransferDosReplay dos, JsonElement c) : IStateWorld, ISlotWorld, IX86World
    {
        public void Snapshot(SlotRegs r)
        {
            int n = ds[0x6c6];
            var regions = ds.AsSpan(CompleteRegions, ds[0x6c9]*0x841).ToArray();
            OriginalCampaignRegions.Snapshot(regions, ds.AsSpan(CompleteStates, n*0x1a35).ToArray(),
                ds.AsSpan(0x97a, n*245).ToArray(), n, ds[0x1cc8], ds[0x1cc5], ds[0x1cc7], new RegionReplay(c, []));
            regions.CopyTo(ds, CompleteRegions);
        }

        public void SaveState(SlotRegs r) => new OriginalStateWriter(ds, dos, this).Write();

        public void Call(uint target, X86State s)
        {
            if (target != 0xfab4) throw new InvalidOperationException($"Unexpected service {target:X}");
            SaveState(default);
            // FEC6 and the translated container use sparse memory. FAB4 has
            // already written the large map buffers through the shared DOS object.
            for (uint p = 0; p < 0x4000; p++) s.M.Seed(p, 1, ds[p]);
            int end = CompleteRegions+ds[0x6c9]*0x841;
            for (uint p = CompleteRegions; p < end; p++) s.M.Seed(p, 1, ds[p]);
        }

        public void Int(byte number, X86State s)
        {
            if (number != 0x21) throw new InvalidOperationException();
            var r = new DosRegs { Eax = s.R[0], Ebx = s.R[3], Ecx = s.R[1], Edx = s.R[2], Cf = s.Cf };
            byte ah = (byte)(r.Eax>>8);
            uint p = r.Edx;
            if (ah == 0x40)
                for (uint j = 0; j < r.Ecx; j++) ds[p+j] = s.M.Read8(p+j);
            dos.Int21(r, ds);
            if (ah == 0x3f && !r.Cf)
                for (uint j = 0; j < r.Eax; j++) s.M.Seed(p+j, 1, ds[p+j]);
            s.R[0] = r.Eax; s.R[3] = r.Ebx; s.R[1] = r.Ecx; s.R[2] = r.Edx; s.Cf = r.Cf;
        }

        public void Message(SlotRegs r) => throw new InvalidOperationException();
        public bool Check(uint eax) => throw new InvalidOperationException();
        public void LoadPlace(SlotRegs r) => throw new InvalidOperationException();
        public uint In(ushort port, int size, X86State s) => throw new InvalidOperationException();
        public void Out(ushort port, int size, uint value, X86State s) => throw new InvalidOperationException();
    }

    private static void PrepareCompleteSave(byte[] ds, TransferDosReplay dos, JsonElement c)
    {
        int I(string key) => c.GetProperty(key).GetInt32();
        int i = I("index"), seed = I("seed"), count = I("count"), n = I("players"), place = I("place");
        Array.Clear(ds);
        StateFill(ds, I("w"), I("h"), 1, I("armies"), 1, place, new Lcg((uint)seed));
        ds[0x6c6] = ds[0x6c8] = (byte)n;
        ds[0x6c9] = (byte)count;
        ds[0x1972] = (byte)(i%n);
        CampaignFill(seed+3, 536).CopyTo(ds, 0x1cad);
        ds[0x1cc5] = 3; ds[0x1cc6] = (byte)((count+2)/3);
        WriteUInt16LittleEndian(ds.AsSpan(0x1cc7), (ushort)place);
        WriteInt32LittleEndian(ds.AsSpan(0x3e87), CompleteRegions);
        CampaignFill(seed, count*0x841).CopyTo(ds, CompleteRegions);
        void Fill(int field, int start, int length)
        {
            WriteInt32LittleEndian(ds.AsSpan(field), start);
            for (int j = 0; j < length; j++) ds[start+j] = (byte)(j*13+seed+field);
        }
        Fill(0x6aa, (int)StatePool, n*65536);
        Fill(0x6b6, 0x4c0000, n*8192);
        Fill(0x6b2, 0x4d2000, 32768);
        Fill(0x6ba, CompleteStates, n*0x1a35);
        for (int j = 0; j < I("armies"); j++)
        {
            int start = 0x4ea000+0x2000*j, length = (seed+j*117)%1024;
            WriteInt32LittleEndian(ds.AsSpan(0x6ca+86*j), start+length);
            WriteInt32LittleEndian(ds.AsSpan(0x6ca+86*j+81), start);
            CampaignFill(seed+j, length).CopyTo(ds, start);
        }
        for (int j = 0; j < 2; j++)
            WriteInt32LittleEndian(ds.AsSpan((int)StatePool+0x804+4*j), c.GetProperty("obj")[j].GetInt32());
        if (i%3 == 0) return;
        using var stream = new MemoryStream();
        using var writer = new BinaryWriter(stream);
        writer.Write(i%3 == 2 ? 3 : 1);
        if (i%3 == 2)
        {
            void Old(int key, int size) { writer.Write(size); writer.Write(key); writer.Write(new byte[size]); }
            Old((place<<16)|0x11, i >= 12 ? 0xe0000 : 256);
            Old(0x99, i >= 12 ? 0x6800 : 512);
        }
        writer.Write(4); writer.Write(0x22); writer.Write(0x04030201);
        dos.Files["save"] = stream.ToArray();
    }

    private void CompleteSaveChecks()
    {
        using var fixture = GameData.Read<JsonDocument>("res://tests/fixtures/complete-save.json");
        string? dump = Environment.GetEnvironmentVariable("NORTHWIND_SAVE_REFERENCE");
        var ds = new byte[0x500000];
        foreach (var c in fixture.RootElement.GetProperty("cases").EnumerateArray())
        foreach (bool translated in new[] { false, true })
        {
            int i = c.GetProperty("index").GetInt32();
            var dos = new TransferDosReplay([]);
            PrepareCompleteSave(ds, dos, c);
            var world = new CompleteWorld(ds, dos, c);
            if (translated)
            {
                var s = new X86State { W = world };
                s.R[4] = X86Memory.StackHigh-0x100;
                OriginalBlockSave.FFEC6(s);
            }
            else new OriginalCampaignSlot(ds, dos, world).Write();
            var bytes = dos.Files["save"];
            string tag = $"Complete save {i}, translated={translated}";
            Check(dos.Open.Count == 0 && bytes.Length == c.GetProperty("size").GetInt32() &&
                Convert.ToHexStringLower(SHA256.HashData(bytes)) == c.GetProperty("sha256").GetString(), tag);
            if (string.IsNullOrEmpty(dump)) continue;
            byte[] expected = File.ReadAllBytes(Path.Combine(dump, $"{i}.sav"));
            int at = 0;
            while (at < Math.Min(bytes.Length, expected.Length) && bytes[at] == expected[at]) at++;
            Check(at == expected.Length && at == bytes.Length, $"{tag} first differing byte {at:X}");
        }
    }
}
