using System.Buffers.Binary;
using Godot;
using Northwind;

public partial class TestRunner
{
    /// <summary>The flag of a finished building (docs/object-scripts.md «C55»): the barracks' script (ARMY__02.WRK 263) asks FS:19 for the effect 1Ch (18FC) at (x − 12, y − 13) when its construction ends; the flag
    /// waves with the wind (81Ah + 5 · (wind + 8 &amp; 0Eh) + phase) while the building stands; a beaten building (frame beyond DAT[48] + DAT[4A] + DAT[4B] + 1) turns the same record into the spark 1Dh (1989), which
    /// flies off (FS:AD), lands (FS:A5) and strikes (FS:A9).</summary>
    private void BuildingFlagChecks()
    {
        var rules = GameData.Read<SkirmishRules>("res://data/skirmish.json");
        using var battle = new Skirmish(GameData.Read<MapData>("res://assets/imported/map.json"), GameData.Read<ScenarioData>("res://assets/imported/scenario.json"),
            GameData.Read<TemplatesData>("res://assets/imported/templates.json"), rules);
        battle.GrantPeople(30);
        SkirmishActor? barracks = null;
        foreach (var o in new Vector2I[] { new(8, 8), new(-8, 8), new(8, -8) })
            if (battle.BuildIndex(3, battle.PlayerCastle.Cell + o) is { } b) { barracks = b; break; }
        Check(barracks != null, "The barracks is placed");
        for (int t = 0; t < (int)(300 * 18.2) && barracks!.ConstructionRemaining > 0; t++) battle.Advance(1 / 18.2);
        for (int t = 0; t < 4; t++) battle.Advance(1 / 18.2);
        uint parent = Skirmish.EffectParent(barracks!), x = BinaryPrimitives.ReadUInt32LittleEndian(barracks!.Record.AsSpan(4)), y = BinaryPrimitives.ReadUInt32LittleEndian(barracks.Record.AsSpan(8));
        var flags = battle.PoolEffects(2, 0x1c).Where(r => BinaryPrimitives.ReadUInt32LittleEndian(r.AsSpan(0x12)) == parent).ToArray();
        Check(flags.Length == 1 && BinaryPrimitives.ReadUInt32LittleEndian(flags[0].AsSpan(7)) == x - 12 && BinaryPrimitives.ReadUInt32LittleEndian(flags[0].AsSpan(0xc)) == y - 13 && flags[0][2] == barracks.Record[3],
            $"The finished barracks raises one flag (ARMY__02 1Ch) at its point − (12, 13) ({flags.Length} flags)");
        if (flags.Length != 1) return;
        var flag = flags[0];
        ushort frame = BinaryPrimitives.ReadUInt16LittleEndian(flag.AsSpan(3)); int wind = (byte)(battle.Wind.Direction + 8) & 0xe;
        Check(frame == 0x81a + wind * 5 + flag[0x16] && flag[0x16] < 10, $"The flag shows the frame of the wind {battle.Wind.Direction} (81Ah + 5 · {wind} + phase {flag[0x16]} = {frame:X})");
        Check((BinaryPrimitives.ReadUInt16LittleEndian(barracks.Record.AsSpan(0x17)) & 0x100) != 0, "The building keeps the bit 100h while its flag flies");
        // beat the barracks down: its frame passes the threshold of the flag
        var t3 = barracks.Parameters; ushort limit = (ushort)((byte)(t3[0x4a] + t3[0x4b] + 1) + BinaryPrimitives.ReadUInt16LittleEndian(t3.AsSpan(0x48)));
        BinaryPrimitives.WriteUInt16LittleEndian(barracks.Record.AsSpan(1), (ushort)(limit + 1));
        battle.Advance(1 / 18.2);
        var spark = battle.PoolEffects(2, 0x1d).FirstOrDefault(r => BinaryPrimitives.ReadUInt32LittleEndian(r.AsSpan(7)) != 0);
        Check(spark != null && battle.PoolEffects(2, 0x1c).All(r => BinaryPrimitives.ReadUInt32LittleEndian(r.AsSpan(0x12)) != parent) && (BinaryPrimitives.ReadUInt16LittleEndian(barracks.Record.AsSpan(0x17)) & 0x100) == 0,
            "A beaten building turns its flag into the spark 1Dh and loses the bit 100h");
        int landed = 0;
        for (int t = 0; t < 200 && landed == 0; t++)
        {
            battle.Advance(1 / 18.2);
            if (!battle.PoolEffects(2, 0x1d).Any(r => r[0x16] == 0)) landed = t + 1;   // a landed spark counts its life in +12 (+16 = FFh) or is gone
        }
        Check(landed > 0, $"The spark flies off (FS:AD), lands (FS:A5) and strikes (FS:A9) ({landed} updates)");
    }
}
