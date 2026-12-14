using System.Buffers.Binary;
using Godot;
using Northwind;

public partial class TestRunner
{
    /// <summary>C56 (docs/object-scripts.md): the castle's script ARMY__02.WRK FE with the bit 80h in +14 calls FS:19F = B319, which hands every object of the owner's chain lying more than
    /// 25 cells away (a farm: DAT[40] &amp; 8, DAT[4E] ≠ FFh, +19 above DAT[46]) over to the last participant [6C6] − 1 by D1BA; a near farm stays.</summary>
    private void DistantHandOverChecks()
    {
        var rules = GameData.Read<SkirmishRules>("res://data/skirmish.json");
        using var battle = new Skirmish(GameData.Read<MapData>("res://assets/imported/map.json"), GameData.Read<ScenarioData>("res://assets/imported/scenario.json"),
            GameData.Read<TemplatesData>("res://assets/imported/templates.json"), rules);
        battle.GrantPeople(30);
        var castle = battle.PlayerCastle; SkirmishActor? near = null, far = null;
        // a farm cannot be placed that far from the castle, so two farms are built near it and the record of the second one is moved 30 cells away (B319 reads only +4/+8)
        for (int r = 4; r < 14 && far == null; r++) foreach (var o in new Vector2I[] { new(r, r), new(-r, r), new(r, -r), new(-r, -r) })
            if (far == null && battle.BuildIndex(9, castle.Cell + o) is { } farm) { if (near == null) near = farm; else far = farm; }
        Check(near != null && far != null, $"Two farms are placed near the castle ({near?.Cell}, {far?.Cell}, castle {castle.Cell})");
        if (near == null || far == null) return;
        for (int t = 0; t < (int)(600 * 18.2) && (near.ConstructionRemaining > 0 || far.ConstructionRemaining > 0); t++) battle.Advance(1 / 18.2);
        byte owner = castle.Record[3], last = (byte)(battle.ParticipantCount - 1);
        // A758 takes the size of a template from DAT[0] (A78C), so after the allocations of the farms the steps +10h of every chain still end exactly at its end (with a larger size the first-fit slack underflowed)
        var farmRow = battle.ObjectPool.TemplateRow(near.Record[0], near.Record[0xe]);
        bool tiled = true;
        for (int o = 0; o < SkirmishObjectPool.Owners; o++)
        {
            long at = o * SkirmishObjectPool.Span + 1;
            foreach (var r in battle.ObjectPool.Chain(o)) at = r + BinaryPrimitives.ReadUInt32LittleEndian(battle.ObjectPool.Record(r, 0x14).Slice(0x10));
            tiled &= at == o * SkirmishObjectPool.Span + battle.ObjectPool.Length(o);
        }
        Check(farmRow.Size == near.Parameters[0] && tiled, $"The pool sizes a template by DAT[0] ({farmRow.Size:X} = {near.Parameters[0]:X}h) and every chain ends at its end after the allocations");
        Check(near.Record[3] == owner && far.Record[3] == owner && near.ConstructionRemaining <= 0 && far.ConstructionRemaining <= 0, "Both farms are finished and still the player's");
        uint cx = BinaryPrimitives.ReadUInt32LittleEndian(castle.Record.AsSpan(4));
        BinaryPrimitives.WriteUInt32LittleEndian(far.Record.AsSpan(4), cx + 26 * 32);   // max(|dx|, |dy|) >> 5 = 26 > 25
        BinaryPrimitives.WriteUInt32LittleEndian(near.Record.AsSpan(4), cx + 25 * 32 + 31);   // >> 5 = 25: stays
        BinaryPrimitives.WriteUInt32LittleEndian(near.Record.AsSpan(8), BinaryPrimitives.ReadUInt32LittleEndian(castle.Record.AsSpan(8)));
        BinaryPrimitives.WriteUInt32LittleEndian(far.Record.AsSpan(8), BinaryPrimitives.ReadUInt32LittleEndian(castle.Record.AsSpan(8)));
        castle.Record[0x14] |= 0x80;
        battle.Advance(1 / 18.2);
        Check((castle.Record[0x14] & 0x80) == 0, "The castle's script clears the bit 80h of +14");
        Check(far.Record[3] == last && near.Record[3] == owner && battle.DistantHandedOver == 1 && battle.DistantWithoutActor == 0,
            $"FS:19F hands the distant farm over to the last participant {last} and keeps the one 25 cells away (owners {far.Record[3]}, {near.Record[3]}; handed {battle.DistantHandedOver})");
    }

    /// <summary>FS:1D = 81D9 from a building's script (docs/object-scripts.md): with the bit 80h of +14 the castle's script ARMY__02.WRK FE clears the bit and calls FS:1D, which writes the castle into its
    /// footprint of the occupancy plane +0D &amp; 3 and opens the fog round it for its owner (OriginalBuildingServices.Register).</summary>
    private void BuildingRegisterChecks()
    {
        var rules = GameData.Read<SkirmishRules>("res://data/skirmish.json");
        using var battle = new Skirmish(GameData.Read<MapData>("res://assets/imported/map.json"), GameData.Read<ScenarioData>("res://assets/imported/scenario.json"),
            GameData.Read<TemplatesData>("res://assets/imported/templates.json"), rules);
        var castle = battle.PlayerCastle; var r = castle.Record; var dat = castle.Parameters; var grid = battle.Occupancy;
        uint x = BinaryPrimitives.ReadUInt32LittleEndian(r.AsSpan(4)), y = BinaryPrimitives.ReadUInt32LittleEndian(r.AsSpan(8));
        int plane = grid.Width * grid.Height, layer = r[0x0d] & 3, center = (int)((y >> 5) * (uint)grid.Width + (x >> 5));
        battle.Advance(1 / 18.2);
        Check(grid.Cells[layer * plane + center] == castle.Id, $"The castle stands in its plane {layer} ({grid.Cells[layer * plane + center]:X} = {castle.Id:X})");
        grid.WriteFootprint(dat[3], dat[4], r[0x0d], x, y, 0);
        System.Array.Fill(battle.FogMap, (byte)0xff);
        int calls = Skirmish.ServiceCalls.GetValueOrDefault(0x1d);
        r[0x14] |= 0x80;
        battle.Advance(1 / 18.2);
        int cleared = 0; for (int dy = -1; dy <= 1; dy++) for (int dx = -1; dx <= 1; dx++) cleared += (battle.FogMap[center + dy * grid.Width + dx] >> r[3] & 1) == 0 ? 1 : 0;
        Check((r[0x14] & 0x80) == 0 && Skirmish.ServiceCalls.GetValueOrDefault(0x1d) > calls && grid.Cells[layer * plane + center] == castle.Id && cleared == 9,
            $"FS:1D (81D9) writes the castle back into its footprint and opens the fog round it for its owner ({grid.Cells[layer * plane + center]:X}, {cleared} of 9 cells seen)");
    }
}
