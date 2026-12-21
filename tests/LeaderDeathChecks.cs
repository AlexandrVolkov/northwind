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
