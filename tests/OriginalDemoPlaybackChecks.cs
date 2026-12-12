using System.Security.Cryptography;
using System.Text.Json;
using Northwind;

public partial class TestRunner
{
    private static void ReplayDemo(BinaryWriter writer, byte[] input, int ticks, ushort key)
    {
        var demo = new OriginalDemoPlayback(input);
        for (int tick = 0; tick < ticks; tick++)
        {
            demo.Tick(key);
            writer.Write(demo.Position);
            writer.Write(demo.Remaining);
            writer.Write(demo.Record);
            writer.Write((uint)demo.X);
            writer.Write((uint)demo.Y);
            writer.Write(demo.ButtonWordPair);
            writer.Write(demo.PreviousOnChange);
            writer.Write((uint)demo.X);
            writer.Write((uint)demo.Y);
            var p = demo.Project(0, 0, 4096, 4096, 0, 0);
            writer.Write(p.WorldX);
            writer.Write(p.WorldY);
            writer.Write(p.CursorX);
            writer.Write(p.CursorY);
            writer.Write(demo.CampaignState);
        }
    }

    private void OriginalDemoPlaybackChecks()
    {
        using var fixture = GameData.Read<JsonDocument>("res://tests/fixtures/demo-playback.json");
        var root = fixture.RootElement;
        using var trace = new MemoryStream();
        using var writer = new BinaryWriter(trace);
        for (int i = 0; i < 300; i++)
        {
            byte[] input = [(byte)i, (byte)(i%4), 0, (byte)(i*3), (byte)(i*3>>8),
                (byte)(i*5), (byte)(i*5>>8), (byte)(i%5), 3, 0, 255, 255, 16, 0, 2];
            ReplayDemo(writer, input[..(8+i%8)], i%5 == 0 ? 260 : 9, (ushort)(i%2));
        }
        Check(Convert.ToHexStringLower(SHA256.HashData(trace.ToArray())) == root.GetProperty("synthetic").GetString(),
            "115F4 playback matches 300 streams including zero delays and partial records");
        string? path = Environment.GetEnvironmentVariable("NORTHWIND_DEMO");
        if (string.IsNullOrEmpty(path)) return;
        byte[] file = File.ReadAllBytes(path);
        Check(Convert.ToHexStringLower(SHA256.HashData(file)) == root.GetProperty("demo_sha256").GetString(),
            "DEMO1.DEM matches the original recording");
        trace.SetLength(0);
        ReplayDemo(writer, file, root.GetProperty("ticks").GetInt32(), 0);
        Check(Convert.ToHexStringLower(SHA256.HashData(trace.ToArray())) == root.GetProperty("demo").GetString(),
            "DEMO1.DEM matches the original through the last short read and EOF");
    }
}
