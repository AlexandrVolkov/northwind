using System.Security.Cryptography;
using System.Text.Json;
using Northwind;

public partial class TestRunner
{
    private void OriginalScreenPlayersChecks()
    {
        using var fixture = GameData.Read<JsonDocument>("res://tests/fixtures/screen-players.json");
        using var episode = GameData.Read<JsonDocument>("res://assets/imported/campaign/game_epi.json");
        var epi = Convert.FromHexString(episode.RootElement.GetProperty("raw_hex").GetString()!);
        byte[] m = new byte[65536];
        var calls = new List<byte>();
        var screen = new OriginalScreenPlayers(m, (service, value) =>
        {
            calls.AddRange(BitConverter.GetBytes(service));
            calls.AddRange(BitConverter.GetBytes(value));
        });
        int index = 0;
        foreach (var c in fixture.RootElement.GetProperty("cases").EnumerateArray())
        {
            Array.Clear(m);
            calls.Clear();
            int slot = c[4].GetInt32();
            foreach (var patch in c[7].EnumerateArray())
                Convert.FromHexString(patch[1].GetString()!).CopyTo(m, patch[0].GetInt32());
            Array.Fill(m, (byte)255, slot + 34, 176);
            Array.Fill(m, (byte)255, 0x5008, 176);
            Array.Fill(m, (byte)255, 0xb527, 60);
            for (int j = 0; j < 3; j++)
            {
                Array.Copy(epi, 6 + 22*j, m, 0x5008 + 22*j, 20);
                if (j != c[5].GetInt32()) Array.Copy(epi, 6 + 22*j, m, slot + 34 + 22*j, 20);
            }
            if (m[0xb50e] < 3) Convert.FromHexString(c[6].GetString()!).CopyTo(m, 0xb527 + m[0xb50e] * 20);
            screen.Handle(c[0].GetUInt32(), 0x4000, c[1].GetByte(), c[2].GetInt32(), c[3].GetInt32());
            using var hash = IncrementalHash.CreateHash(HashAlgorithmName.SHA256);
            hash.AppendData(m);
            hash.AppendData(calls.ToArray());
            Check(Convert.ToHexStringLower(hash.GetHashAndReset()) == c[8].GetString(),
                $"Screen {c[0].GetUInt32():X} memory and calls match x86 at case {index++}");
        }
    }
}
