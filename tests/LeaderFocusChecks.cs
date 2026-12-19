using System.Buffers.Binary;
using System.Security.Cryptography;
using System.Text.Json;
using Northwind;

public partial class TestRunner
{
    private void LeaderFocusChecks()
    {
        using var fixture = GameData.Read<JsonDocument>("res://tests/fixtures/leader-focus.json");
        using var digest = IncrementalHash.CreateHash(HashAlgorithmName.SHA256);
        var ds = new byte[0x41000];
        void Put(int at, int value) => BinaryPrimitives.WriteInt32LittleEndian(ds.AsSpan(at), value);
        Put(0x18de, 64);
        Put(0x18e2, 48);
        (int,int)[] pairs = [(0,0x40100), (0x40000,0x40000), (0x40000,0x40100)];
        (int,int)[] regions = [(0,2), (0x1969,4), (0x1906,16), (0x33b,786),
            (0x1c89,1), (0x1a1b,1), (0x1978,72), (0xdce,4)];
        int count = 0;
        foreach (int widget in new[] { 0, 0x28, 0x2a, 0x128 })
        foreach (int key in new[] { 0x39, 0x139 })
        foreach (var (leader, selected) in pairs)
        foreach (int x in new[] { 0, 223, 224, 351, 1824, 2047 })
        foreach (int y in new[] { 0, 223, 224, 415, 1312, 1535 })
        {
            Put(0, widget);
            Put(0x1c35, key);
            Put(0x1974, leader);
            Put(0x1969, selected);
            Put(0x40004, x);
            Put(0x40008, y);
            Put(0x1906, 3);
            Put(0x190a, 5);
            Put(0x190e, 96);
            Put(0x1912, 160);
            ds.AsSpan(0x33b,786).Fill(0xa5);
            ds[0x1c89] = 1;
            ds[0x1a1b] = 0;
            ds.AsSpan(0x1978,72).Fill(0xaa);
            Put(0xdce, 0x7f2);
            var sounds = new List<byte>();
            OriginalPointerCommands.FocusLeader(ds, () => Put(0xdce, 0x7f2+150), sounds.Add);
            foreach (var (at,size) in regions) digest.AppendData(ds, at, size);
            digest.AppendData(new byte[] { (byte)sounds.Count });
            digest.AppendData(sounds.ToArray());
            count++;
        }
        Check(count == fixture.RootElement.GetProperty("cases").GetInt32() &&
            Convert.ToHexStringLower(digest.GetHashAndReset()) == fixture.RootElement.GetProperty("sha256").GetString(),
            "Space focus, camera, panel and sound from 4965");
    }
}
