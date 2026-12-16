using Northwind;
using System.Security.Cryptography;
using System.Text.Json;

public partial class TestRunner
{
    private void PaletteClockChecks()
    {
        using var doc = GameData.Read<JsonDocument>("res://tests/fixtures/palette-clock.json");
        using var seed = GameData.Read<JsonDocument>("res://tests/fixtures/unit-actions.json");
        var log = new List<byte>();
        var world = new UnitActionReplay(seed.RootElement.GetProperty("cases")[0], log);
        var regs = new ActionRegs();
        var tables = Convert.FromHexString(doc.RootElement.GetProperty("tables").GetString()!);
        tables.CopyTo(world.Ds, 0x52d);
        int tick = 0;
        foreach (var expected in doc.RootElement.GetProperty("frames").EnumerateArray())
        {
            log.Clear();
            world.Ds[0x19e4] = unchecked((byte)tick);
            OriginalUnitActions.FC06E(world, regs);
            foreach (uint table in new uint[] { 0x54c, 0x5b0, 0x745 })
            {
                regs.Esi = table;
                OriginalUnitActions.FC0A4(world, regs);
            }
            log.AddRange(world.Ds[0x52d..0x79a]);
            Check(Convert.ToHexStringLower(SHA256.HashData(log.ToArray())) == expected.GetString(),
                $"DAC writes and palette state at interrupt {tick}");
            tick++;
        }
        Check(tick == 513, "Palette trace covers two timer wraps");
    }
}
