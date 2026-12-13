using System;
using Northwind;
using System.Security.Cryptography;
using System.Text.Json;
using static System.Buffers.Binary.BinaryPrimitives;

public partial class TestRunner
{
    private void CampaignRolesChecks()
    {
        using var fixture = GameData.Read<JsonDocument>("res://tests/fixtures/campaign-roles.json");
        using var data = GameData.Read<JsonDocument>("res://data/campaign_roles.json");
        using var hash = IncrementalHash.CreateHash(HashAlgorithmName.SHA256);
        void Compare(string key) => Check(Convert.ToHexStringLower(hash.GetHashAndReset()) ==
            fixture.RootElement.GetProperty("hashes").GetProperty(key).GetString(), $"Campaign roles {key}");

        var scenarios = data.RootElement.GetProperty("scenarios");
        Check(scenarios.GetArrayLength() == 12, "Campaign scenario count");
        byte[] row = new byte[22];
        foreach (var scenario in scenarios.EnumerateArray())
        {
            var slots = scenario.GetProperty("participants");
            for (int player = 0; player < slots.GetArrayLength(); player++)
                foreach (var slot in slots.EnumerateArray())
                {
                    row[0] = slot.GetProperty("army").GetByte();
                    WriteUInt32LittleEndian(row.AsSpan(1), slot.GetProperty("war_mask").GetUInt32());
                    row[5] = OriginalCampaignRoles.Character(slot.GetProperty("slot").GetInt32(),
                        slot.GetProperty("character").GetByte(), player);
                    for (int j = 0; j < 16; j++) row[6+j] = slot.GetProperty("relations")[j].GetByte();
                    hash.AppendData(row);
                }
            Compare(scenario.GetProperty("map").GetInt32().ToString());
        }
        Check(OriginalCampaignRoles.AtWar(0x100, 8) && !OriginalCampaignRoles.AtWar(0x100, 7)
            && !OriginalCampaignRoles.AtWar(1, 32), "Directional war mask");
        byte[] regions = new byte[9 * 0x841];
        for (int i = 0; i < 512; i++)
        {
            System.Array.Clear(regions);
            for (int r = 0; r < 6+i%3; r++) regions[r*0x841] = 1;
            regions[2*0x841] = (byte)(i%11 == 0 ? 0 : 1);
            WriteInt32LittleEndian(regions.AsSpan(2*0x841+1+0x17), 1999+i%2);
            byte player = (byte)(i/17%3);
            const int rec = 1+0x84;
            regions[rec] = i%5 == 0 ? player : (byte)6;
            regions[rec+1+player] = (byte)(i/3%6);
            regions[rec+0x59] = (byte)(i%7 == 0 ? 1 : 0);
            WriteInt32LittleEndian(regions.AsSpan(rec+0x17), 1999+i/2%2);
            row[0] = OriginalCampaignRegions.End(regions, 9, 8, player, 0);
            hash.AppendData(row, 0, 1);
        }
        Compare("victory");
        for (int i = 0; i < 64; i++)
        {
            byte state = (byte)(i%5 == 0 ? 4 : 0);
            uint leader = i%3 == 0 ? 0u : 0x60000u;
            int timer = i%4 < 2 ? -1 : 10;
            for (int step = 0; step < 2; step++)
            {
                (state, leader, timer) = OriginalCampaignRoles.CheckLeader(state, leader,
                    (sbyte)(i%3 == 1 ? 1 : i%7 == 0 ? 0 : -1), timer, (byte)(i%2));
                row[0] = state;
                WriteUInt32LittleEndian(row.AsSpan(1), leader);
                WriteInt32LittleEndian(row.AsSpan(5), timer);
                hash.AppendData(row, 0, 9);
            }
        }
        Compare("defeat");
    }
}
