using System.Security.Cryptography;
using System.Text.Json;
using Northwind;

public partial class TestRunner
{
    private void PlayerGroupOracleChecks()
    {
        using var fixture = GameData.Read<JsonDocument>("res://tests/fixtures/player-group-oracle.json");
        var armies = GameData.Read<TemplatesData>("res://assets/imported/templates.json").Armies;
        byte[] Dat(byte[] r) => Convert.FromHexString(armies[$"ARMY__0{r[0]}.DAT"].Templates[r[14]].RawRecordHex);
        foreach (var item in fixture.RootElement.GetProperty("templates_sha256").EnumerateObject())
            Check(Convert.ToHexStringLower(SHA256.HashData(Dat(new byte[] { 2, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, byte.Parse(item.Name) }))) == item.Value.GetString(),
                $"C112 reference template {item.Name}");
        int frames = 0, firstMismatch = -1, sequence = 0;
        string? trace = Environment.GetEnvironmentVariable("NORTHWIND_GROUP_TRACE");
        if (trace != null) System.IO.Directory.CreateDirectory(trace);
        foreach (var row in fixture.RootElement.GetProperty("cases").EnumerateArray())
        {
            var c = row.GetProperty("case");
            byte[] ai = new byte[0x1a35];
            var units = new List<byte[]>();
            var grid = new uint[3, 32, 32];
            foreach (var u in c.GetProperty("units").EnumerateArray())
            {
                int x = u.GetProperty("cx").GetInt32(), y = u.GetProperty("cy").GetInt32(), layer = u.GetProperty("layer").GetInt32();
                byte[] r = new byte[64]; r[0] = 2; r[13] = (byte)layer; r[14] = u.GetProperty("template").GetByte();
                r[15] = u.TryGetProperty("workflags", out var flags) ? flags.GetByte() : (byte)15;
                r[25] = 50; Put32(r, 4, (uint)x * 32); Put32(r, 8, (uint)y * 32); Put32(r, 16, 64);
                units.Add(r); grid[layer, x, y] = (uint)units.Count * 64;
            }
            uint individual = 0; byte group = 0, grouped = 0, widgetCount = 0; uint widgetMember = 0;
            int step = 0;
            foreach (var action in c.GetProperty("actions").EnumerateArray())
            {
                switch (action.GetProperty("kind").GetString())
                {
                    case "click":
                        var cursor = OriginalPointerCommands.Idle(new(0, 0, 0, individual),
                            (uint)(action.GetProperty("unit").GetInt32() + 1) * 64, 1, 8);
                        individual = cursor.Selected; grouped = 0; break;
                    case "box":
                        int[] rect = action.GetProperty("rect").EnumerateArray().Select(e => e.GetInt32() * 32).ToArray();
                        var pointer = new OriginalPointerCommands();
                        int? hits = null;
                        for (int j = 0; j < 3; j++)
                        {
                            int at = j == 0 ? 0 : 2;
                            hits = pointer.Drag(rect[at], rect[at + 1], (byte)(j == 2 ? 0 : 3), ai, units,
                                (layer, x, y) => grid[layer, x, y], offset => units[(int)offset / 64 - 1],
                                (army, index) => BitConverter.ToUInt32(Convert.FromHexString(armies[$"ARMY__0{army}.DAT"].Templates[index].RawRecordHex), 64));
                        }
                        if (hits == null) throw new InvalidOperationException("C112 box did not finish");
                        var selected = OriginalPointerCommands.Finish(hits.Value, pointer.PendingGroup, ai,
                            units.Select((r, i) => ((uint)(i + 1) * 64, r)), new(individual, group, widgetCount, widgetMember), Dat);
                        (individual, group, widgetCount, widgetMember) = (selected.Individual, selected.Group, selected.WidgetCount, selected.WidgetMember);
                        if (hits != 0) grouped = (byte)(hits >= 2 ? 1 : 0);
                        break;
                    case "move":
                        byte[] ds = new byte[0x80000];
                        const int aiAt = 0x72000, pool = 0x60000;
                        ai.CopyTo(ds, aiAt); for (int i = 0; i < units.Count; i++) units[i].CopyTo(ds, pool + (i + 1) * 64);
                        Put32(ds, 0xed20, aiAt); Put32(ds, 0x6aa, pool); Put32(ds, 0x1969, individual == 0 ? 0 : pool + individual);
                        ds[2] = 1; ds[4] = 9; ds[0x19c0] = 0x48; ds[0x1c87] = group; ds[0x1c89] = grouped;
                        ds[0x18de] = ds[0x18e2] = 32;
                        Put32(ds, 0x1955, action.GetProperty("cell")[0].GetUInt32() * 32); Put32(ds, 0x1959, action.GetProperty("cell")[1].GetUInt32() * 32);
                        OriginalPointerCommands.MovementOrder(ds);
                        ds.AsSpan(aiAt, ai.Length).CopyTo(ai);
                        for (int i = 0; i < units.Count; i++) ds.AsSpan(pool + (i + 1) * 64, 64).CopyTo(units[i]);
                        group = ds[0x1c87]; grouped = ds[0x1c89]; break;
                }
                byte[] output = [group, grouped, .. BitConverter.GetBytes(individual), .. ai.AsSpan(0x7b, 256).ToArray(),
                    .. ai.AsSpan(0x9df, 1 + 50 * 82).ToArray(), .. units.SelectMany(r => r)];
                if (trace != null) System.IO.File.WriteAllBytes(System.IO.Path.Combine(trace, $"{sequence}-{step}.bin"), output);
                if (Convert.ToHexStringLower(SHA256.HashData(output)) != row.GetProperty("frames")[step].GetString() && firstMismatch < 0) firstMismatch = frames;
                frames++; step++;
            }
            sequence++;
        }
        Check(sequence == 18 && frames == 144 && firstMismatch == -1,
            $"C112 player click, repeated boxes, squad bytes and movement match x86: {frames} snapshots; first mismatch {firstMismatch}");
    }
}
