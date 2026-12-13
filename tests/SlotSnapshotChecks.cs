using System;
using System.Security.Cryptography;
using System.Text.Json;
using Northwind;
using static System.Buffers.Binary.BinaryPrimitives;

public partial class TestRunner
{
    private sealed class SnapshotWorld(byte[] ds, JsonElement c) : ISlotWorld
    {
        public void SaveState(SlotRegs r)
        {
            int n = ds[0x6c6], seed = c.GetProperty("seed").GetInt32();
            byte[] regions = ds.AsSpan(0x420000, ds[0x6c9]*0x841).ToArray();
            OriginalCampaignRegions.Snapshot(regions, CampaignFill(seed+1, n*OriginalCampaignRegions.State),
                CampaignFill(seed+2, n*OriginalCampaignRegions.Participant), n, ds[0x1cc8], ds[0x1cc5],
                ds[0x1cc7], new RegionReplay(c, []));
            regions.CopyTo(ds, 0x420000);
        }

        public void Message(SlotRegs r) => throw new InvalidOperationException();
        public bool Check(uint eax) => throw new InvalidOperationException();
        public void LoadPlace(SlotRegs r) => throw new InvalidOperationException();
    }

    private void SlotSnapshotChecks()
    {
        using var fixture = GameData.Read<JsonDocument>("res://tests/fixtures/slot-snapshot.json");
        byte[] ds = new byte[0x500000];
        foreach (var c in fixture.RootElement.GetProperty("cases").EnumerateArray())
        {
            Array.Clear(ds);
            int seed = c.GetProperty("seed").GetInt32(), pos = c.GetProperty("pos").GetInt32();
            byte count = c.GetProperty("count").GetByte();
            "save\\game_00 .sav\0"u8.CopyTo(ds.AsSpan(0x2b8));
            ds[0x1972] = c.GetProperty("player").GetByte();
            CampaignFill(seed+3, 536).CopyTo(ds, 0x1cad);
            ds[0x1cc5] = 3;
            ds[0x1cc6] = (byte)((count+2)/3);
            ds[0x1cc7] = (byte)(pos%3);
            ds[0x1cc8] = (byte)(pos/3);
            ds[0x6c9] = count;
            ds[0x6c6] = c.GetProperty("armies").GetByte();
            WriteInt32LittleEndian(ds.AsSpan(0x3e87), 0x420000);
            CampaignFill(seed, count*0x841).CopyTo(ds, 0x420000);
            var dos = new TransferDosReplay([]);
            new OriginalCampaignSlot(ds, dos, new SnapshotWorld(ds, c)).Write();
            Check(Convert.ToHexStringLower(SHA256.HashData(dos.Files["save"])) ==
                c.GetProperty("sha256").GetString(), $"Slot 99h after region snapshot {seed}");
        }
    }
}
