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

    /// <summary>FS:129 = A444 from the script of an idle factory (ARMY__02.WRK F02, docs/object-scripts.md): the script reaches it with EAX = 0Ch (the sound) and BX = 11Fh (the masks); A444 (Skirmish.ObjectVoice)
    /// lets a building whose health +19 is not below 3/4 of DAT[45] (signed) speak when the low byte of the key has no bit of BL and the random byte none of BH -- about once in 64 updates.</summary>
    private void BuildingVoiceChecks()
    {
        var rules = GameData.Read<SkirmishRules>("res://data/skirmish.json");
        using var battle = new Skirmish(GameData.Read<MapData>("res://assets/imported/map.json"), GameData.Read<ScenarioData>("res://assets/imported/scenario.json"),
            GameData.Read<TemplatesData>("res://assets/imported/templates.json"), rules);
        BuildTestFactory(battle);
        var factory = battle.Actors.First(a => Skirmish.IsFactory(a) && a.Team == 0);
        for (int t = 0; t < (int)(300 * 18.2) && factory.ConstructionRemaining > 0; t++) battle.Advance(1 / 18.2);
        int calls = Skirmish.ServiceCalls.GetValueOrDefault(0x129), asked = 0;
        for (int t = 0; t < (int)(300 * 18.2) && asked == 0; t++) { battle.VoiceAsked.Clear(); battle.Advance(1 / 18.2); if (battle.Actors.Any(a => a.Structure && battle.VoiceAsked.Contains(a.Id))) asked++; }
        Check(Skirmish.ServiceCalls.GetValueOrDefault(0x129) > calls && asked > 0, $"The scripts of the idle factories and stables (the AI's: +14 = 60h) reach FS:129 = A444 for their building ({Skirmish.ServiceCalls.GetValueOrDefault(0x129) - calls} calls, {asked} for a building)");
        var at = new Vector2(BinaryPrimitives.ReadUInt32LittleEndian(factory.Record.AsSpan(4)), BinaryPrimitives.ReadUInt32LittleEndian(factory.Record.AsSpan(8)));
        int heard = 0, tries = 0;
        for (; tries < 2000 && heard == 0; tries++)
        {
            battle.Sounds.Clear(); battle.Advance(1 / 18.2); battle.Sounds.Clear();
            battle.ObjectVoice(factory, 0x0c, 0x11f);
            heard = battle.Sounds.Count(s => s.Bank == "ARMY__02.FX" && s.Position == at);
        }
        byte health = factory.Record[0x19]; factory.Record[0x19] = (byte)(factory.Parameters[0x45] - (factory.Parameters[0x45] >> 2) - 1);
        int wounded = 0; for (int t = 0; t < 400; t++) { battle.Sounds.Clear(); battle.Advance(1 / 18.2); battle.Sounds.Clear(); battle.ObjectVoice(factory, 0x0c, 0x11f); wounded += battle.Sounds.Count(s => s.Bank == "ARMY__02.FX" && s.Position == at); }
        factory.Record[0x19] = health;
        Check(heard > 0 && wounded == 0, $"A444 with the factory's masks: a whole factory speaks (after {tries} updates), one below 3/4 of DAT[45] does not ({wounded})");
    }

    /// <summary>FS:51 = AFDB in the castle script: the AI's build command 58h (22F82) is taken by the castle's idle handler (C8C9 → the state 3), and the state 3 builds the template +22 on the site +29/+2B.</summary>
    private void CastleBuildChecks()
    {
        var rules = GameData.Read<SkirmishRules>("res://data/skirmish.json");
        using var battle = new Skirmish(GameData.Read<MapData>("res://assets/imported/map.json"), GameData.Read<ScenarioData>("res://assets/imported/scenario.json"),
            GameData.Read<TemplatesData>("res://assets/imported/templates.json"), rules);
        int calls = Skirmish.ServiceCalls.GetValueOrDefault(0x51), built = 0, states3 = 0, t = 0;
        for (; t < (int)(600 * 18.2) && built == 0; t++)
        {
            int before = Skirmish.ServiceCalls.GetValueOrDefault(0x51), structures = battle.Actors.Count(a => a.Alive && a.Structure && a.Team != 0);
            states3 += battle.Actors.Count(a => a.Alive && a.Team != 0 && a.Source.TemplateName == "Замок" && (a.Record[0x14] & 7) == 3);
            battle.Advance(1 / 18.2);
            if (Skirmish.ServiceCalls.GetValueOrDefault(0x51) > before && battle.Actors.Count(a => a.Alive && a.Structure && a.Team != 0 && a.ConstructionRemaining > 0) > 0
                && battle.Actors.Count(a => a.Alive && a.Structure && a.Team != 0) > structures) built++;
        }
        Check(built > 0 && states3 > 0 && Skirmish.ServiceCalls.GetValueOrDefault(0x51) > calls,
            $"The AI castle builds through its script: 58h → the state 3 → FS:51 = AFDB lays a new building ({Skirmish.ServiceCalls.GetValueOrDefault(0x51) - calls} calls, {states3} updates in the state 3, built after {t / 18.2:0} s)");
    }

    /// <summary>FS:51 = AFDB in the factory script (ARMY__02 k 16): the command 58h of 22F82 on an idle AI factory leads to the state 3, whose FS:51 lays the fence +22 = 5 of its table on the site +29/+2B.</summary>
    private void FactoryBuildChecks()
    {
        var rules = GameData.Read<SkirmishRules>("res://data/skirmish.json");
        using var battle = new Skirmish(GameData.Read<MapData>("res://assets/imported/map.json"), GameData.Read<ScenarioData>("res://assets/imported/scenario.json"),
            GameData.Read<TemplatesData>("res://assets/imported/templates.json"), rules);
        SkirmishActor? factory = null;
        for (int t = 0; t < (int)(900 * 18.2) && factory == null; t++)
        {
            battle.Advance(1 / 18.2);
            factory = battle.Actors.FirstOrDefault(a => a.Alive && a.Source.TemplateName == "Завод" && battle.AiScriptBuilder(a) && (a.Record[0x14] & 0xc7) == 0);
        }
        Check(factory != null, "An AI factory led by its script stands idle on map 1");
        if (factory == null) return;
        int calls = Skirmish.ServiceCalls.GetValueOrDefault(0x51), fences = 0, tried = 0;
        var at = factory.Cell;
        for (int dy = -8; dy <= 8 && fences == 0; dy += 4)
            for (int dx = -8; dx <= 8 && fences == 0; dx += 4)
            {
                if (dx == 0 && dy == 0 || (factory.Record[0x14] & 0xc7) != 0) continue;
                tried++;
                int before = battle.Actors.Count(a => a.Alive && a.Team == factory.Team && a.Source.TemplateName == "Забор");
                var r = factory.Record; r[0x22] = 5; r[0x14] = (byte)((r[0x14] & 7) | 0x58);
                ushort x = (ushort)((at.X + dx) * 32), y = (ushort)((at.Y + dy) * 32);
                BinaryPrimitives.WriteUInt16LittleEndian(r.AsSpan(0x29), x); BinaryPrimitives.WriteUInt16LittleEndian(r.AsSpan(0x2d), x);
                BinaryPrimitives.WriteUInt16LittleEndian(r.AsSpan(0x2b), y); BinaryPrimitives.WriteUInt16LittleEndian(r.AsSpan(0x2f), y);
                for (int t = 0; t < 4; t++) battle.Advance(1 / 18.2);
                fences += battle.Actors.Count(a => a.Alive && a.Team == factory.Team && a.Source.TemplateName == "Забор") - before;
            }
        Check(fences > 0 && Skirmish.ServiceCalls.GetValueOrDefault(0x51) > calls && (factory.Record[0x14] & 7) != 3,
            $"The AI factory builds through its script: 58h → the state 3 → FS:51 = AFDB lays the fence of its table ({fences} fences, {Skirmish.ServiceCalls.GetValueOrDefault(0x51) - calls} calls, {tried} sites)");
    }

    /// <summary>FS:51 = AFDB of the player's castle (19.12): the original's AFDB builds for any owner. The player builds through the build menu, so the castle never gets 58h in a game; set by hand,
    /// the command leads the castle (ARMY__02 k 9) through its idle handler and C8C9 to the state 3, whose FS:51 lays the barracks +22 = 3 of its table on the site +29/+2B.</summary>
    private void PlayerCastleBuildChecks()
    {
        var rules = GameData.Read<SkirmishRules>("res://data/skirmish.json");
        using var battle = new Skirmish(GameData.Read<MapData>("res://assets/imported/map.json"), GameData.Read<ScenarioData>("res://assets/imported/scenario.json"),
            GameData.Read<TemplatesData>("res://assets/imported/templates.json"), rules);
        var castle = battle.PlayerCastle;
        battle.GrantPeople(40);   // the barracks costs people (DAT[88]); the start has none free
        for (int t = 0; t < 40 && (castle.Record[0x14] & 0xc7) != 0; t++) battle.Advance(1 / 18.2);
        int calls = Skirmish.ServiceCalls.GetValueOrDefault(0x51), built = 0, tried = 0;
        var at = castle.Cell;
        for (int dy = -12; dy <= 12 && built == 0; dy += 4)
            for (int dx = -12; dx <= 12 && built == 0; dx += 4)
            {
                if (Math.Max(Math.Abs(dx), Math.Abs(dy)) < 6 || (castle.Record[0x14] & 0xc7) != 0) continue;
                tried++;
                int before = battle.Actors.Count(a => a.Alive && a.Team == 0 && a.Source.TemplateName == "Казарма");
                var r = castle.Record; r[0x22] = 3; r[0x14] = (byte)((r[0x14] & 7) | 0x58);
                ushort x = (ushort)((at.X + dx) * 32), y = (ushort)((at.Y + dy) * 32);
                BinaryPrimitives.WriteUInt16LittleEndian(r.AsSpan(0x29), x); BinaryPrimitives.WriteUInt16LittleEndian(r.AsSpan(0x2d), x);
                BinaryPrimitives.WriteUInt16LittleEndian(r.AsSpan(0x2b), y); BinaryPrimitives.WriteUInt16LittleEndian(r.AsSpan(0x2f), y);
                for (int t = 0; t < 4; t++) battle.Advance(1 / 18.2);
                built += battle.Actors.Count(a => a.Alive && a.Team == 0 && a.Source.TemplateName == "Казарма") - before;
            }
        Check(built > 0 && Skirmish.ServiceCalls.GetValueOrDefault(0x51) > calls,
            $"The player's castle builds through its script too: 58h → the state 3 → FS:51 = AFDB lays the barracks of its table ({built} built, {Skirmish.ServiceCalls.GetValueOrDefault(0x51) - calls} calls, {tried} sites)");
    }
}
