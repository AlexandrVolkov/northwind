using System.Text.Json;
using Northwind;

public partial class TestRunner
{
    private void OriginalLabScreenChecks()
    {
        using var fixture = GameData.Read<JsonDocument>("res://tests/fixtures/lab-screen.json");
        int passed = 0, total = 0, moved = 0; string first = "";
        foreach (var c in fixture.RootElement.GetProperty("cases").EnumerateArray())
        {
            total++;
            var lab = Convert.FromHexString(c.GetProperty("lab").GetString()!); var widget = Convert.FromHexString(c.GetProperty("widget").GetString()!); var part = Convert.FromHexString(c.GetProperty("part").GetString()!);
            var ds = new byte[0x2000]; BitConverter.GetBytes(c.GetProperty("ds1951").GetUInt32()).CopyTo(ds, 0x1951);
            var g = new ActionRegs { Esi = 0x400900 }; var kind = c.GetProperty("kind").GetString();
            var before = (byte[])widget.Clone();
            if (kind == "rate") OriginalLabScreen.RateSlider(ds, g, lab, widget);
            else if (kind == "staff") OriginalLabScreen.StaffSlider(ds, g, lab, widget, part);
            else OriginalLabScreen.Animation(c.GetProperty("fs13d").GetByte(), widget);
            if ((widget[0] & 0x80) != 0 && (before[0] & 0x80) == 0) moved++;
            var outHex = Convert.ToHexStringLower([.. lab, .. widget, .. part, .. ds.AsSpan(0x1946, 4).ToArray(), .. ds.AsSpan(0x1965, 4).ToArray(), .. BitConverter.GetBytes(kind == "animation" ? 0u : g.Eax)]);
            if (outHex == c.GetProperty("out").GetString()) passed++; else if (first == "") first = $"{total - 1} {kind}";
        }
        Check(total == 600 && passed == total && moved > 20, $"The laboratory screen widgets BBD/BE5/C2E answer as ARMY__02.WRK with BF55 on every x86 case ({passed}/{total}, sliders moved {moved}; first difference {first})");
    }
}
