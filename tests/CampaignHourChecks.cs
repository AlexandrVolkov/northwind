using System.Text.Json;

public partial class TestRunner
{
    private void CampaignHourChecks()
    {
        int previous = Northwind.MapAssets.Current;
        try
        {
            string file = System.Environment.GetEnvironmentVariable("HOUR_FILE") ?? "tests/fixtures/campaign-hour.json";
            using var fixture = JsonDocument.Parse(System.IO.File.ReadAllBytes(file));
            var root = fixture.RootElement;
            Check(root.GetProperty("sound").GetBoolean() && root.GetProperty("digest_every").GetInt32() == 60,
                "C147 requires sound and 60-update digests");
            var rows = root.GetProperty("rows");
            Check(rows.GetArrayLength() > 0, "C147 empty fixture");
            foreach (var row in rows.EnumerateArray())
            {
                int n = row.GetProperty("updates").GetInt32(), map = row.GetProperty("map").GetInt32();
                Check(n is > 0 and <= 65000 && row.GetProperty("owner").GetInt32() == (map switch
                    { 1 => 0, 7 => 1, 9 => 2, _ => throw new InvalidDataException() }), "C147 start");
                Check(row.GetProperty("rng").GetString()!.Length == 6 * n &&
                    row.GetProperty("digests").GetArrayLength() == (n + 59) / 60 &&
                    row.GetProperty("stores").GetArrayLength() == (n + 59) / 60, "C147 incomplete reference");
                var (random, records) = PlayerMap(row, n, 60, sound: true);
                Godot.GD.Print($"C147 map={map} updates={n} rng={random} records={records}");
                Check(random == n && records == n, $"C147 map={map} first RNG difference={(random == n ? 0 : random + 1)}, first failed record check={(records == n ? 0 : Math.Min(records + 60, n))}");
            }
        }
        finally { Northwind.MapAssets.Current = previous; }
    }
}
