using Godot;
using Northwind;

public partial class TestRunner
{
    /// <summary>The leader (ARMY__02.WRK 10F1) is led by his own table (state 3 empty) and, when he dies, his continuation 116E asks FS:1AF = 8A54: every item of the owner falls on his cell
    /// (12588) and [1CCB + 16h · owner] gets FFh.</summary>
    private void LeaderDeathChecks()
    {
        var rules = GameData.Read<SkirmishRules>("res://data/skirmish.json");
        using var battle = new Skirmish(GameData.Read<MapData>("res://assets/imported/map.json"), GameData.Read<ScenarioData>("res://assets/imported/scenario.json"),
            GameData.Read<TemplatesData>("res://assets/imported/templates.json"), rules);
        battle.Advance(1 / 18.2);
        var hero = battle.Hero;
        Check(hero.Alive && hero.Source.TemplateFile == "ARMY__02.DAT" && System.BitConverter.ToUInt32(hero.Parameters, 0x3b) == 0x10f1, $"The player's leader runs the script 10F1 ({hero.Source.TemplateFile}:{hero.Source.TemplateIndex})");
        var table = battle.BrainTable(hero);
        Check(table != null && table[3] == 0xffff0000 && table[2] == 0x839f, "The leader's table has no state 3 handler (1182: xor al, al), the state 2 is 839F");
        // FS:13E = 89F1 every 32 updates of +2E: +0F bit 20h when a slot +CD of the participant holds an item, bit 10h when the participant has no castle (1ECA0, F08h/508h) and can pay for an open one (22E46, BE2E).
        {
            System.Array.Clear(battle.Inventory);
            for (int t = 0; t < 40; t++) battle.Advance(1 / 18.2);
            byte plain = hero.Record[0x0f];
            battle.Inventory[0] = 6;
            for (int t = 0; t < 40; t++) battle.Advance(1 / 18.2);
            byte holding = hero.Record[0x0f];
            battle.Inventory[0] = 0;
            var kill = typeof(Skirmish).GetMethod("Kill", System.Reflection.BindingFlags.NonPublic | System.Reflection.BindingFlags.Instance)!;
            foreach (var castle in battle.Actors.Where(a => a.Team == 0 && a.Source.TemplateFile == "ARMY__02.DAT" && a.Source.TemplateIndex == Skirmish.LeaderBuildTemplate).ToList()) { castle.Record[0x19] = 0; kill.Invoke(battle, [castle]); }
            for (int t = 0; t < 40; t++) battle.Advance(1 / 18.2);
            byte homeless = hero.Record[0x0f];
            Check((plain & 0x30) == 0 && (holding & 0x30) == 0x20 && (homeless & 0x30) == 0x10,
                $"89F1 marks +0F: none {plain & 0x30:X}h, an item 20h = {holding & 0x30:X}h, no castle and the stores for one 10h = {homeless & 0x30:X}h");
        }
        // The state 4 = 1197: the order 60h with the place +32/+33 founds a castle (template 2) there through AFDB's WRK branch; +0F bit 10h is cleared and the action ends.
        {
            int castles = battle.Actors.Count(a => a.Team == 0 && a.Source.TemplateIndex == Skirmish.LeaderBuildTemplate && a.Source.TemplateFile == "ARMY__02.DAT");
            SkirmishActor? founded = null; Godot.Vector2I place = default; bool ordered = false;
            byte state = hero.Record[0x14];
            Check(!battle.OrderLeaderBuild(hero, new Godot.Vector2I(-1, -1)) && hero.Record[0x14] == state, "520B ignores the click on a place the preview refuses ([27F4] = 0)");
            // [27F4] is AF07's answer (AEA8), not the bare placement probe: a free place the player has not explored ([18DA] bit of the owner) is refused.
            {
                var free = new[] { new Godot.Vector2I(6, 0), new(-6, 0), new(0, 6), new(0, -6) }.Select(o => hero.Cell + o).FirstOrDefault(c => battle.ProbeLeaderBuild(hero, c).Status == ConstructionPlacementStatus.Clear, new(-1, -1));
                int at = free.Y * battle.Map.Width + free.X; byte fog = free.X >= 0 ? battle.FogMap[at] : (byte)0;
                if (free.X >= 0) battle.FogMap[at] |= (byte)(1 << hero.Record[3]);
                Check(free.X >= 0 && battle.ProbeLeaderBuild(hero, free).Status != ConstructionPlacementStatus.Clear && !battle.OrderLeaderBuild(hero, free) && hero.Record[0x14] == state,
                    $"AF07 refuses the leader's castle on an unexplored free place {free}");
                if (free.X >= 0) battle.FogMap[at] = fog;
            }
            foreach (var offset in new Godot.Vector2I[] { new(6, 0), new(-6, 0), new(0, 6), new(0, -6), new(6, 6), new(-6, -6), new(8, -4), new(-8, 4) })
            {
                place = hero.Cell + offset;
                hero.Record[0x0f] |= 0x10;
                if (!battle.OrderLeaderBuild(hero, place)) continue;   // 520B takes only a place the preview marks valid ([27F4])
                ordered = hero.Record[0x32] == place.X && hero.Record[0x33] == place.Y && (hero.Record[0x14] & 0xf8) == 0x60;
                for (int t = 0; t < 4 && founded == null; t++)
                {
                    battle.Advance(1 / 18.2);
                    founded = battle.Actors.Where(a => a.Team == 0 && a.Source.TemplateFile == "ARMY__02.DAT" && a.Source.TemplateIndex == Skirmish.LeaderBuildTemplate).Skip(castles).FirstOrDefault();   // the first new castle ends the tries
                }
                if (founded != null) break;
            }
            int after = battle.Actors.Count(a => a.Team == 0 && a.Source.TemplateIndex == Skirmish.LeaderBuildTemplate && a.Source.TemplateFile == "ARMY__02.DAT");
            Check(ordered && founded != null && founded.Cell == place && after == castles + 1 && (hero.Record[0x14] & 7) == 0 && (hero.Record[0x0f] & 0x10) == 0,
                $"520B's order (+32/+33, +14 = 60h) and the leader's state 4 (1197, AFDB with EDX = 6) found the castle on +32/+33 {place}: {founded?.Cell} ({castles} → {after}), the state {hero.Record[0x14] & 7}, +0F = {hero.Record[0x0f]:X}h");
        }
        System.Array.Clear(battle.Inventory); battle.Inventory[0] = 6; battle.Inventory[1] = 7;   // two items of a class ≠ 0 (the class-0 ones lie in no ground object)
        int before = battle.GroundItems.Count; var cell = hero.Cell;
        hero.Record[0x19] = 0;
        typeof(Skirmish).GetMethod("Kill", System.Reflection.BindingFlags.NonPublic | System.Reflection.BindingFlags.Instance)!.Invoke(battle, [hero]);   // the death by any damage ends in Kill
        var fallen = battle.GroundItems.Skip(before).ToList();
        Check(!hero.Alive && fallen.Count == 2 && fallen.All(i => i.Cell == cell) && battle.Inventory[0] == 0 && battle.Inventory[1] == 0,
            $"8A54 drops the owner's items on the leader's cell (12588): {fallen.Count} on {string.Join(",", fallen.Select(i => i.Cell))}, inventory {battle.Inventory[0]},{battle.Inventory[1]}");
        Check(battle.LostLeaderEntries.Contains((byte)rules.PlayerSlot), "8A54 erases the owner's leader entry [1CCB + 16h · owner]");
    }
}
