using Godot;
using Northwind;
using System.Security.Cryptography;
using System.Text.Json;

public partial class TestRunner
{
    // C167 first slice: actual map cells against the existing x86-backed admission kernel.
    // This does not enable or spawn legends, nor certify future occupancy or AI routes.
    private void RemakeLegendSiteChecks()
    {
        using var config = JsonDocument.Parse(Godot.FileAccess.GetFileAsBytes("res://data/remake_legends.json"));
        using var fixture = JsonDocument.Parse(Godot.FileAccess.GetFileAsBytes("res://tests/fixtures/legend-sites-admission.json"));
        var map = GameData.Read<MapData>("res://assets/imported/map.json");
        var templates = GameData.Read<TemplatesData>("res://assets/imported/templates.json");
        var properties = Convert.FromHexString(map.SegmentPropertiesHex);
        var empty = new uint[map.Width * map.Height * 3];
        var baseline = config.RootElement.GetProperty("baseline");
        var knight = templates.Armies[baseline.GetProperty("file").GetString()!].Templates[baseline.GetProperty("template").GetInt32()];
        Check(knight.InitialCondition * baseline.GetProperty("health_multiplier").GetInt32() == 300
            && OriginalCombatRules.StrikeAttack((byte)baseline.GetProperty("experience").GetInt32())
                * baseline.GetProperty("attack_multiplier").GetInt32() == 210 && knight.Name == "Предводитель" && baseline.GetProperty("experience").GetInt32() == Skirmish.LegendExperience,
            "The legends derive 300 health and 210 attack from the actual leader at experience 127 (31.12)");
        foreach (var spec in config.RootElement.GetProperty("legends").EnumerateArray())
        {
            string id = spec.GetProperty("id").GetString()!;
            var raw = Convert.FromHexString(templates.Armies[spec.GetProperty("file").GetString()!]
                .Templates[spec.GetProperty("template").GetInt32()].RawRecordHex);
            var square = spec.GetProperty("square"); int x = square[0].GetInt32(), y = square[1].GetInt32(), size = square[2].GetInt32();
            Check(raw[3] == 1 && raw[4] == 1, $"{id}: the native fixture uses this actual 1x1 footprint");
            var rows = new List<object>();
            for (int cy = y; cy < y + size; cy++) for (int cx = x; cx < x + size; cx++) for (int direction = 0; direction < 8; direction++)
            {
                var answer = OriginalMovementAdmission.ProbeArea((byte)map.Width, (byte)map.Height, map.Cells, properties,
                    empty, raw, (byte)(raw[0x77] & 3), (byte)cx, (byte)cy, (byte)direction, 0,
                    _ => throw new InvalidOperationException("An empty oracle fixture cannot resolve an occupant"));
                rows.Add(new { cell = new[] { cx, cy }, code = answer.Code, direction, hard_object = answer.HardObject });
                Check(answer.Clear && !answer.HardObject, $"{id}: native admitted cell {cx},{cy}, direction {direction}");
            }
            var expected = fixture.RootElement.GetProperty("legends").EnumerateArray().Single(row => row.GetProperty("id").GetString() == id);
            string digest = Convert.ToHexStringLower(SHA256.HashData(JsonSerializer.SerializeToUtf8Bytes(rows)));
            Check(rows.Count == expected.GetProperty("case_count").GetInt32() && digest == expected.GetProperty("answers_sha256").GetString(),
                $"{id}: C# agrees with every executed x86 admission answer");
            var broken = raw.ToArray(); Array.Clear(broken, 0x58, 16);
            var blocked = OriginalMovementAdmission.ProbeArea((byte)map.Width, (byte)map.Height, map.Cells, properties,
                empty, broken, (byte)(raw[0x77] & 3), (byte)x, (byte)y, 2, 0,
                _ => throw new InvalidOperationException("No support object in the sabotage fixture"));
            Check(blocked.Code == 255, $"{id}: a sabotaged movement table is rejected");
        }
    }
}
