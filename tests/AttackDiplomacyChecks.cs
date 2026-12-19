using System.Buffers.Binary;
using System.Security.Cryptography;
using System.Text.Json;
using Northwind;

public partial class TestRunner
{
    private void AttackDiplomacyChecks()
    {
        ReplayAttackDiplomacy(false);
        ReplayAttackDiplomacy(true);
    }

    private void ReplayAttackDiplomacy(bool third)
    {
        int count = third ? 3 : 2;
        using var fixture = GameData.Read<JsonDocument>(third
            ? "res://tests/fixtures/attack-reactions.json" : "res://tests/fixtures/attack-diplomacy.json");
        var data = GameData.Read<OriginalDiplomacyData>("res://data/original_diplomacy.json");
        var rules = new OriginalDiplomacyRules(data,
            third ? fixture.RootElement.GetProperty("reaction_base").GetUInt32() : 0xddbu);
        using var digest = IncrementalHash.CreateHash(HashAlgorithmName.SHA256);
        byte[] ds = new byte[0x50000];
        void Put(int at, int value) => BinaryPrimitives.WriteInt32LittleEndian(ds.AsSpan(at), value);
        Put(0x6aa, 0x30000);
        Put(0x1969, 0x40000);
        ds[0x19c0] = 80;
        int events = 0, wars = 0, orders = 0;
        for (byte player = 0; player < 2; player++)
        foreach (bool dead in new[] { false, true })
        foreach (int reputation in third ? new[] { 9000 } : new[] { 0, 2499, 2500, 2501, 9000 })
        foreach (uint tick in third ? new uint[] { 17 } : new uint[] { 17, 0xffffff00 })
        for (int layout = 0; layout < (third ? 36 : 5); layout++)
        {
            byte other = (byte)(1-player);
            ds[0x1972] = player;
            ds[0x42003] = other;
            ds.AsSpan(0x40000, 64).Fill(0xfe);
            ds[2] = ds[13] = ds[18] = 2;
            ds[3] = 7;
            ds[4] = 9;
            Put(5, 0x42000);
            Put(14, 0);
            ds[0x19c2] = 0;
            var state = new DiplomacyState(count) { Time = tick };
            state.Dead[third ? 2 : other] = dead;
            state.Reputation[0] = state.Reputation[1] = reputation;
            if (third)
            {
                state.Reputation[2] = reputation;
                state.Relations[2, player] = (byte)(layout % 6);
                state.Relations[2, other] = (byte)(layout / 6);
            }
            else if (layout is 1 or 2)
                for (int slot = 0; slot < (layout == 1 ? 7 : 8); slot++)
                    state.Queue[player, slot].Type = 6;
            else if (layout is 3 or 4)
            {
                state.Queue[player, 0].Type = (byte)(layout == 3 ? 147 : 5);
                state.Queue[player, 0].Other = layout == 3 ? player : other;
            }
            for (int step = 0; step < 2; step++)
            {
                OriginalPointerCommands.AttackOrder(ds, rules, state, 0x12345678);
                digest.AppendData(ds, 2, 17);
                digest.AppendData(ds, 0x19c2, 1);
                digest.AppendData(ds, 0x40000, 64);
                for (int p = 0; p < count; p++)
                {
                    digest.AppendData(BitConverter.GetBytes(state.Hostile[p]));
                    byte[] relations = new byte[count];
                    for (int q = 0; q < count; q++) relations[q] = state.Relations[p,q];
                    digest.AppendData(relations);
                    digest.AppendData(ds, 0x9ae+245*p, 112);
                    digest.AppendData(BitConverter.GetBytes(state.Reputation[p]));
                }
                if (ds[0x40014] == 0x56) orders++;
                events++;
            }
            for (int p = 0; p < count; p++)
                for (int q = p+1; q < count; q++)
                    if (state.AtWar(p, q)) wars++;
        }
        Check(events == fixture.RootElement.GetProperty("events").GetInt32() &&
            orders == fixture.RootElement.GetProperty("orders").GetInt32() &&
            wars == fixture.RootElement.GetProperty("wars").GetInt32() &&
            Convert.ToHexStringLower(digest.GetHashAndReset()) == fixture.RootElement.GetProperty("sha256").GetString(),
            "Attack confirmation through EDD5 and F000");
    }
}
