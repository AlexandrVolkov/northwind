using Northwind;
using System.Security.Cryptography;
using System.Text.Json;

public partial class TestRunner
{
    private void DemoRecordingChecks()
    {
        using var fixture = GameData.Read<JsonDocument>("res://tests/fixtures/demo-recording.json");
        var root = fixture.RootElement;
        string Digest(byte[] bytes) => Convert.ToHexStringLower(SHA256.HashData(bytes));
        byte[] timer = new byte[256];
        for (int i = 0; i < timer.Length; i++)
            timer[i] = (byte)(OriginalDemoRecorder.Ready((byte)(254+i), 254) ? 1 : 0);
        Check(Digest(timer) == root.GetProperty("timer").GetString(), "11506 byte timer wraps at 256");

        using var stream = new MemoryStream();
        var writer = new OriginalDemoRecorder(stream);
        for (int i = 0; i < 513; i++) writer.Tick(1, 10, 20);
        for (int i = 0; i < 3; i++)
        {
            writer.Tick(1, 11, 20);
            writer.Tick(1, 11, 21);
            writer.Tick(2, 11, 21);
        }
        Check(Digest(stream.ToArray()) == root.GetProperty("synthetic").GetString(),
            "11658 repeated samples and independent X, Y, button changes");

        string? path = Environment.GetEnvironmentVariable("NORTHWIND_DEMO");
        if (string.IsNullOrEmpty(path)) return;
        byte[] raw = File.ReadAllBytes(path);
        Check(Digest(raw) == root.GetProperty("demo_sha256").GetString(), "DEMO1.DEM input");
        stream.SetLength(0);
        writer = new OriginalDemoRecorder(stream);
        var reader = new OriginalDemoPlayback(raw);
        int ticks = root.GetProperty("ticks").GetInt32();
        for (int i = 0; i < ticks; i++)
        {
            reader.Tick(0);
            writer.Tick(reader.Buttons, reader.X, reader.Y);
        }
        Check(stream.ToArray().AsSpan().SequenceEqual(raw), "DEMO1.DEM byte-for-byte round trip");
    }
}
