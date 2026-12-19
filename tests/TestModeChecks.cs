using Godot;
using System.Linq;
using System.Threading.Tasks;
using Northwind;

public partial class TestRunner
{
    /// <summary>The test mode of the campaign (docs/test-mode.md, asked for by the user): the stores and the people stay full, the leader heals, the autosave is made, the leader is brought to
    /// another map with F2's travel, and the saves of both maps load (the arrival is repeated, the map of the save is put back).</summary>
    private async Task TestModeSceneChecks()
    {
        int slot = GameSession.Slot; GameSession.Slot = 7;
        foreach (var kind in new[] { "game", "auto", "campaign" }) if (System.IO.File.Exists(SkirmishMain.SlotFile(kind))) System.IO.File.Delete(SkirmishMain.SlotFile(kind));
        GameSession.TestMode = true; GameSession.NewGame = true; GameSession.StartMap = 1; MapAssets.Current = 1;
        var scene = GD.Load<PackedScene>("res://scenes/skirmish.tscn").Instantiate<SkirmishMain>(); AddChild(scene);
        for (int i = 0; i < 3; i++) await ToSignal(GetTree(), SceneTree.SignalName.ProcessFrame);
        var battle = scene.Battle;
        Check(battle.Rules.TestMode && System.IO.File.Exists(SkirmishMain.AutoSavePath), "A new test game has the test rules and an autosave at its start");
        battle.Advance(1 / 18.2);
        Check(battle.Metal == Skirmish.TestStores && battle.Wood == Skirmish.TestStores && battle.Gold == Skirmish.TestStores && battle.FreePeople >= Skirmish.TestPeople,
            $"The test mode keeps the stores and the people full ({battle.Metal}, {battle.Wood}, {battle.Gold}, {battle.FreePeople})");
        var hero = battle.Hero; hero.Record[0x19] = 1; battle.Advance(1 / 18.2);
        Check(hero.Alive && hero.Record[0x19] >= hero.Template.InitialCondition, $"The leader of the test mode gets his condition back ({hero.Record[0x19]})");
        for (int i = 0; i < 60; i++) battle.Advance(1 / 18.2);
        scene.SaveGame(); var map1 = (battle.Elapsed, battle.Hero.Position);
        Check(scene.TravelTo(2) && MapAssets.Current == 2 && scene.Battle.HasPlayer && scene.Battle.Hero.Alive && scene.Battle.ArrivalFile != null,
            $"The test mode brings the leader to the map 2 (map {MapAssets.Current}, leader {scene.Battle.Hero.Alive})");
        for (int i = 0; i < 40; i++) scene.Battle.Advance(1 / 18.2);
        scene.AutoSave(); var map2 = (scene.Battle.Elapsed, scene.Battle.Hero.Position, scene.Battle.Actors.Count);
        for (int i = 0; i < 40; i++) scene.Battle.Advance(1 / 18.2);
        bool loaded2 = scene.LoadGame(SkirmishMain.AutoSavePath);
        Check(loaded2 && MapAssets.Current == 2 && (scene.Battle.Elapsed, scene.Battle.Hero.Position, scene.Battle.Actors.Count) == map2 && scene.Battle.Rules.TestMode,
            $"The autosave of the map 2 loads with the arrived leader ({scene.Battle.Elapsed}/{map2.Elapsed}, {scene.Battle.Hero.Position}/{map2.Position}, {scene.Battle.Actors.Count}/{map2.Item3})");
        bool loaded1 = scene.LoadGame(SkirmishMain.SavePath);
        Check(loaded1 && MapAssets.Current == 1 && (scene.Battle.Elapsed, scene.Battle.Hero.Position) == map1, $"The save of the map 1 loads from the map 2 ({MapAssets.Current}, {scene.Battle.Elapsed}/{map1.Elapsed})");
        Check(OriginalMenus.SlotSave(7) != null && OriginalMenus.TestMaps.SequenceEqual([1, 2, 3, 4, 5, 6, 7, 8, 9, 10]), $"The chest finds the save of the slot; the test maps are those of the grid ({string.Join(' ', OriginalMenus.TestMaps)})");
        var reached = new System.Collections.Generic.List<int>();
        foreach (int m in OriginalMenus.TestMaps.Where(m => m > 2)) { scene.LoadGame(SkirmishMain.SavePath); if (scene.TravelTo(m) && MapAssets.Current == m && scene.Battle.Hero.Alive) reached.Add(m); }
        Check(reached.SequenceEqual([3, 4, 5, 6, 7, 8, 9, 10]), $"The test travel brings the leader to every map of the grid ({string.Join(' ', reached)})");
        RemoveChild(scene); scene.QueueFree();
        foreach (var kind in new[] { "game", "auto", "campaign" }) if (System.IO.File.Exists(SkirmishMain.SlotFile(kind))) System.IO.File.Delete(SkirmishMain.SlotFile(kind));
        GameSession.TestMode = false; GameSession.NewGame = false; GameSession.Slot = slot; MapAssets.Current = 1;
    }
}
