using System.Buffers.Binary;
using System.Security.Cryptography;
using System.Text.Json;
using Northwind;

public partial class TestRunner
{
    private void LeaderFeedbackChecks()
    {
        var rules = new OriginalDiplomacyRules(GameData.Read<OriginalDiplomacyData>("res://data/original_diplomacy.json"));
        using var fixture = GameData.Read<JsonDocument>("res://tests/fixtures/leader-feedback.json");
        using var digest = IncrementalHash.CreateHash(HashAlgorithmName.SHA256);
        byte[] ds = new byte[0x50000];
        void Put(int at, int value) => BinaryPrimitives.WriteInt32LittleEndian(ds.AsSpan(at), value);
        int events = 0, notices = 0;
        foreach (byte player in new byte[] { 0, 3, 6 })
        foreach (byte hp in new byte[] { 0, 1, 127, 128, 255 })
        foreach (int timer in new[] { -1, 1 })
        foreach (byte block in new byte[] { 0, 1 })
        foreach (int cell in new[] { 0, 7, 8, 63 })
        for (int layout = 0; layout < 4; layout++)
        {
            ds[0x1972] = player;
            Put(0x1974, 0x40000);
            Put(0x40004, cell*32+31);
            Put(0x40008, cell*32);
            ds[0x40019] = hp;
            Put(0x1cad, timer);
            ds[0x19ea] = block;
            ds[0x1ec6] = 0;
            ds[0x1ccb+22*player] = player;
            Put(0x18de, 64);
            Put(0x18e2, 32);
            ds.AsSpan(0x1906,16).Clear();
            ds.AsSpan(0x33c,784).Fill(0xa5);
            var state = new DiplomacyState(7) { Time = block == 0 ? 100u : 0xffffff00u };
            if (layout == 1)
            {
                state.Queue[player,0].Type = 14;
                state.Queue[player,0].Other = player;
            }
            if (layout >= 2)
                for (int s = 0; s < 5+layout; s++) state.Queue[player,s].Type = 6;
            for (int step = 0; step < 2; step++)
            {
                OriginalMissionRules.CheckLeader(ds, rules, state, 0x12345678);
                digest.AppendData(ds, 0x1974, 4);
                digest.AppendData(ds, 0x1cad, 4);
                digest.AppendData(ds, 0x1ec6, 1);
                digest.AppendData(ds, 0x1ccb+22*player, 1);
                digest.AppendData(ds, 0x1906, 16);
                digest.AppendData(ds, 0x33c, 784);
                for (int slot = 0; slot < 8; slot++)
                {
                    var message = state.Queue[player,slot];
                    digest.AppendData(message.Encode());
                    if (step == 0 && message.Time != 0) notices++;
                }
                events++;
            }
        }
        Check(events == fixture.RootElement.GetProperty("events").GetInt32() &&
            notices == fixture.RootElement.GetProperty("notices").GetInt32() &&
            Convert.ToHexStringLower(digest.GetHashAndReset()) == fixture.RootElement.GetProperty("sha256").GetString(),
            "Leader loss with camera and queue");
    }
}
