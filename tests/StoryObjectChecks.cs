using System.Buffers.Binary;
using Godot;
using Northwind;
using System.Linq;

/// <summary>B07: the story objects of the campaign maps (scripts/SkirmishCaptives.cs): the shackled warrior of the map 2, the prison of the map 6, the disease of the map 4, the crystal ball of the map 5.</summary>
public partial class TestRunner
{
    private static Skirmish StoryBattle(int map, TemplatesData templates)
    {
        var rules = GameData.Read<SkirmishRules>("res://data/skirmish.json"); rules.Fauna = true; rules.Pits = true; rules.HordeSlot = 4; rules.RivalSlot = -1;
        return new Skirmish(GameData.Read<MapData>(MapAssets.Dir(map) + "/map.json"), GameData.Read<ScenarioData>(MapAssets.Dir(map) + "/scenario.json"), templates, rules);
    }
    private void StoryObjectChecks()
    {
        var templates = GameData.Read<TemplatesData>("res://assets/imported/templates.json");
        foreach (var (map, template, item, cell) in new[] { (2, 20, (byte)8, new Vector2I(95, 52)), (6, 21, (byte)0x14, new Vector2I(64, 29)) })
        {
            using var battle = StoryBattle(map, templates); double step = 1.0 / battle.Rules.TicksPerSecond;
            var captive = battle.Captives.Single();
            Check(captive.Source.TemplateIndex == template && captive.Cell == cell && captive.Record[3] == 6 && battle.Occupancy.Cells.Contains(captive.Id), $"B07 map {map}: the captive {captive.Source.TemplateName} stands at {captive.Cell}");
            for (int i = 0; i < 40; i++) battle.Advance(step);
            Check(battle.Captives.Count == 1 && captive.Record[0x19] == 0x14 && (template == 21 ? captive.Frame == 0x912 : captive.Frame is >= 0x907 and < 0x912), $"B07 map {map}: untouched, it stays (frame {captive.Frame:X}, health {captive.Record[0x19]})");
            Check(battle.Attackable(captive) && (battle.PlayerObjectClass(captive) & 3) == 2, $"B07 map {map}: it may be struck, after a war with its owner (class {battle.PlayerObjectClass(captive):X})");
            captive.Record[0x19] = 0; int wait = 0; while (battle.Captives.Count > 0 && wait < 20) { battle.Advance(step); wait++; }
            var warrior = battle.Actors.Where(Skirmish.IsBewitched).SingleOrDefault();
            Check(wait == 6 && warrior != null && warrior.Record[3] == 4 && warrior.Record[0x31] == item && warrior.Record[0x32] == 1 && warrior.Record[0x0d] == 1 && warrior.Cell == cell && !battle.Actors.Contains(captive) && !battle.Occupancy.Cells.Contains(captive.Id),
                $"B07 map {map}: broken, after six updates it frees the bewitched warrior of the participant 4 with the item {item:X} (after {wait}, {warrior?.Cell}, item {warrior?.Record[0x31]:X})");
            if (warrior == null) continue;
            // nobody owns the item: he is whole again in every update, and a blow that would kill him makes him anew
            warrior.Record[0x19] = 30; battle.Advance(step); Check((sbyte)warrior.Record[0x19] >= 100, $"B07 map {map}: his health is restored in every update ({(sbyte)warrior.Record[0x19]})");
            warrior.Record[0x19] = 0; for (int i = 0; i < 3; i++) battle.Advance(step);
            var second = battle.Actors.Where(a => Skirmish.IsBewitched(a) && a.Alive).ToList();
            Check(second.Count == 1 && second[0] != warrior && second[0].Record[0x31] == item && (second[0].Cell - warrior.Cell).Length() < 4 && warrior.Record[0x32] == 0, $"B07 map {map}: struck down, he stands up anew beside ({second.Count})");
            warrior = second.FirstOrDefault(); if (warrior == null) continue;
            // the item of a participant draws him: C439 over the objects of its owner
            battle.SettlementItems(3)[0] = item; bool hunts = false; for (int i = 0; i < 300 && !hunts; i++) { battle.Advance(step); hunts = battle.Find(BinaryPrimitives.ReadUInt32LittleEndian(warrior.Record.AsSpan(0x1c)))?.Record[3] == 3; }
            Check(hunts || !battle.Actors.Any(a => a.Alive && a.Record[3] == 3), $"B07 map {map}: he goes for the participant who owns the item (state {warrior.Record[0x14]:X2})");
            // his own participant owns it: he is mortal
            battle.SettlementItems(3)[0] = 0; battle.SettlementItems(4)[0] = item; for (int i = 0; i < 260; i++) battle.Advance(step);
            Check(warrior.Record[0x32] == 0 && warrior.Alive, $"B07 map {map}: with the item in the hands of his participant the spell is off (+32 = {warrior.Record[0x32]})");
            warrior.Record[0x19] = 0; for (int i = 0; i < 3; i++) battle.Advance(step);
            Check(!battle.Actors.Any(a => Skirmish.IsBewitched(a) && a.Alive), $"B07 map {map}: then he can be killed");
        }
        foreach (var (map, template, item, cell) in new[] { (4, 15, (byte)0x13, new Vector2I(125, 118)), (5, 28, (byte)0x10, new Vector2I(69, 88)) })
        {
            using var battle = StoryBattle(map, templates); double step = 1.0 / battle.Rules.TicksPerSecond;
            var lying = battle.GroundItems.Single(a => a.Source.TemplateIndex == template);
            for (int i = 0; i < 20; i++) battle.Advance(step);
            Check(lying.Cell == cell && lying.Record[0x31] == item && lying.Record[0x14] == 0 && Skirmish.IsVisitable(lying) && !battle.Attackable(lying) && battle.GroundItems.Contains(lying), $"B07 map {map}: {lying.Source.TemplateName} lies at {lying.Cell} with the item {lying.Record[0x31]:X}");
            Check(OriginalObjectScripts.TakeGroundItem(lying.Record) == item, "its visitor gets the item"); for (int i = 0; i < 20; i++) battle.Advance(step);
            Check(!battle.GroundItems.Contains(lying) && !battle.Occupancy.Cells.Contains(lying.Id), $"B07 map {map}: taken, it leaves the map");
        }
    }

    /// <summary>With a graphical renderer: build/shot-story-N.png of the story objects of the maps 2, 6, 4 and 5, the captives also with their bewitched warrior.</summary>
    private async System.Threading.Tasks.Task StoryShot()
    {
        DirAccess.MakeDirRecursiveAbsolute(ProjectSettings.GlobalizePath("res://build")); int previous = MapAssets.Current;
        foreach (int map in new[] { 2, 6, 4, 5 })
        {
            MapAssets.Current = map; var scene = GD.Load<PackedScene>("res://scenes/skirmish.tscn").Instantiate<SkirmishMain>(); scene.ProcessMode = ProcessModeEnum.Disabled; AddChild(scene);
            await ToSignal(GetTree(), SceneTree.SignalName.ProcessFrame); GetTree().Root.Size = new Vector2I(1280, 720);
            var b = scene.Battle; b.FrameBudgetMs = 0; var shown = b.Captives.FirstOrDefault() ?? b.GroundItems.First(a => a.Source.TemplateIndex is 15 or 28);
            for (int stage = 0; stage < (b.Captives.Count > 0 ? 2 : 1); stage++)
            {
                if (stage == 1) { b.Advance(1.0 / b.Rules.TicksPerSecond); shown.Record[0x19] = 0;   // FEC: the first step of the prison writes its health
                    for (int i = 0; i < 12; i++) b.Advance(1.0 / b.Rules.TicksPerSecond); }
                Array.Fill(b.FogMap, (byte)0); b.Paused = true; scene.ProcessMode = ProcessModeEnum.Inherit; scene.FocusWorld(shown.Position - new Vector2(0, 120));   // below the word of the pause
                for (int i = 0; i < 4; i++) await ToSignal(GetTree(), SceneTree.SignalName.ProcessFrame);
                await ToSignal(RenderingServer.Singleton, RenderingServer.SignalName.FramePostDraw);
                GetViewport().GetTexture().GetImage().SavePng($"res://build/shot-story-{map}-{stage}.png"); b.Paused = false; scene.ProcessMode = ProcessModeEnum.Disabled;
            }
            scene.QueueFree(); await ToSignal(GetTree(), SceneTree.SignalName.ProcessFrame);
        }
        MapAssets.Current = previous; GetTree().Quit();
    }
}
