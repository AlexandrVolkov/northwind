using System.Buffers.Binary;
using System.Linq;
using System.Threading.Tasks;
using Godot;
using Northwind;

/// <summary>The forest in the original: +20 stays FFh there (A855); the drawing 1D4BD..1D4E8 leaves out an object on a tile of the class 1, and the search D895 takes a foreign one there only nearer than 30h (D9E8).</summary>
public partial class TestRunner
{
    private void ForestSightChecks()
    {
        // C06E on the colour FEh: from (63, 40, 0) to (63, 0, 40) in 39 steps and back, a step every second tick of the timer
        var fades = new OriginalPaletteFades(); Check(fades.Colour(0xfe) == null && fades.Colour(0xb0) == null, "Before the first pass the DAC keeps the colours of the file");
        using (var clock = GameData.Read<System.Text.Json.JsonDocument>("res://tests/fixtures/palette-clock.json"))
            Check(System.Convert.ToHexString(OriginalPaletteFades.Start) == clock.RootElement.GetProperty("tables").GetString()![2..62].ToUpperInvariant(), "The three records are those of the program (DS:52E..54B)");
        fades.Pass(1); Check(fades.Colour(0xfe) == null, "One tick of the timer is not enough"); fades.Pass(2); Check(fades.Colour(0xfe) == (63, 40, 0), $"C06E begins with the first colour ({fades.Colour(0xfe)})");
        for (int t = 3; t <= 80; t++) fades.Pass((byte)t); var far = fades.Colour(0xfe); for (int t = 81; t <= 158; t++) fades.Pass((byte)t); Check(far == (63, 1, 38) && fades.Colour(0xfe) == (63, 40, 0), $"After 39 steps the other end, after 78 the first one again ({far}, {fades.Colour(0xfe)})");
        var scenario = GameData.Read<ScenarioData>(MapAssets.Dir(1) + "/scenario.json"); using var battle = new Skirmish(GameData.Read<MapData>(MapAssets.Dir(1) + "/map.json"), scenario, GameData.Read<TemplatesData>("res://assets/imported/templates.json"), SkirmishMain.CampaignRules(scenario, 0));
        battle.AiEnabled = false; int player = battle.Rules.PlayerSlot;
        // a cell of the forest with four more to its west, so that the hidden one stands in the depth of it and not at the edge
        var (own, foe) = (battle.Actors.First(a => a.Record[3] == player && a.Alive && !a.Structure && !a.Hero && a.Parameters[0x72] > 0 && a.Parameters[0x71] > 0), battle.Actors.First(a => a.Record[3] == battle.Rules.EnemySlot && a.Alive && !a.Structure && a.Parameters[0x72] > 0 && a.Parameters[0x71] > 0));
        var free = Enumerable.Range(0, battle.Map.Width * battle.Map.Height).Select(i => new Vector2I(i % battle.Map.Width, i / battle.Map.Width)).ToList();
        bool Alone(Vector2I c) => battle.Actors.All(a => a == own || a == foe || !a.Alive || (a.Cell - c).LengthSquared() > 400); var spot = free.First(c => Alone(c) && battle.InForestCell(c) && battle.CanStand(foe, c) && Enumerable.Range(1, 3).All(d => battle.Inside(c + new Vector2I(d, 0)) && battle.InForestCell(c + new Vector2I(d, 0)) && battle.CanStand(own, c + new Vector2I(d, 0))));
        void Put(SkirmishActor a, Vector2I c) { Teleport(battle, a, (uint)c.X * 32 + 16, (uint)c.Y * 32 + 16); a.Goal = null; a.Route.Clear(); }
        uint Found() => OriginalTargetRules.FindEnemy(own.Id, own.Record, own.Parameters, false, battle.SearchWorldForTest(own.Record[3])).Target;
        battle.Diplomacy.Relations[player, foe.Record[3]] = 2; battle.Diplomacy.Relations[foe.Record[3], player] = 2; battle.Diplomacy.Hostile[player] |= 1u << foe.Record[3]; battle.Diplomacy.Hostile[foe.Record[3]] |= 1u << player;
        Put(foe, spot); Put(own, spot + new Vector2I(2, 0));
        for (int t = 0; t < 8; t++) battle.Advance(1 / 18.2);
        Check(battle.InForest(foe) && foe.VisibleTo == 0xff && own.VisibleTo == 0xff && foe.Record[0x20] == 0xff, $"A unit among the trees keeps +20 = FFh ({foe.Record[0x20]:X2}, {own.Record[0x20]:X2})");
        Put(foe, spot); Put(own, spot + new Vector2I(2, 0)); Check(Found() == 0, "D9E8: a foreign unit in the forest two cells away is no target, even for one who stands there too");
        Put(own, spot + new Vector2I(1, 0)); Check(Found() == foe.Id, "D9F2: one cell away (20h < 30h) it is");
        var open = free.First(c => Alone(c) && !battle.InForestCell(c) && battle.CanStand(foe, c) && Enumerable.Range(1, 2).All(d => battle.Inside(c + new Vector2I(d, 0)) && battle.CanStand(own, c + new Vector2I(d, 0))));
        Put(foe, open); Put(own, open + new Vector2I(2, 0)); Check(Found() == foe.Id, "On the open ground two cells away it is a target");
        Check(!battle.HiddenFrom(foe, player) && !battle.HiddenFrom(own, player), "1D4D4: on the open ground everybody is drawn");
        Put(foe, spot); Check(battle.HiddenFrom(foe, player) && battle.HiddenFrom(foe, foe.Record[3]), "1D4C9: on a tile of the class 1 nobody is, whoever looks");
        byte layer = foe.Record[0x0d]; foe.Record[0x0d] = (byte)((layer & ~3) | 2); Check(!battle.HiddenFrom(foe, player), "1D4C4: the air layer is drawn over the forest"); foe.Record[0x0d] = layer;
        Put(foe, open); foe.Record[0x20] = (byte)~(1 << player); Check(battle.HiddenFrom(foe, player) && !battle.HiddenFrom(foe, foe.Record[3]), "1D4CB: without the bit in +20 the player does not see it"); foe.Record[0x20] = 0xff;
    }

    /// <summary>FS:1BF (11D34) does not ask for the tile: the talking object of map 5, put among the trees, notices a unit in the forest two cells away.</summary>
    private void ForestTalkerChecks()
    {
        var scenario = GameData.Read<ScenarioData>(MapAssets.Dir(5) + "/scenario.json"); using var battle = new Skirmish(GameData.Read<MapData>(MapAssets.Dir(5) + "/map.json"), scenario, GameData.Read<TemplatesData>("res://assets/imported/templates.json"), SkirmishMain.CampaignRules(scenario, 0));
        battle.AiEnabled = false; var talker = battle.Rockfalls.Single(r => r[0x0e] == 34);
        var guests = battle.Actors.Where(a => a.Alive && !a.Structure && !a.Scenery && !Skirmish.IsBird(a) && a.Parameters[3] == 1 && (a.Record[0x0d] & 3) == 1).ToList();
        var (guest, spot) = Enumerable.Range(0, battle.Map.Width * battle.Map.Height).Select(i => new Vector2I(i % battle.Map.Width, i / battle.Map.Width)).Where(c => c.X > 4 && c.Y > 4 && battle.InForestCell(c) && battle.Actors.All(a => !a.Alive || (a.Cell - c).LengthSquared() > 64))
            .SelectMany(c => guests.Where(a => battle.CanStand(a, c)).Select(a => (a, c))).FirstOrDefault();
        Check(guest != null, $"A unit can stand alone among the trees of map 5 ({guests.Count})"); if (guest == null) return;
        BinaryPrimitives.WriteUInt32LittleEndian(talker.AsSpan(4), (uint)(spot.X - 2) * 32 + 16); BinaryPrimitives.WriteUInt32LittleEndian(talker.AsSpan(8), (uint)spot.Y * 32 + 16); talker[0x15] = 0;
        for (int t = 0; t < 140; t++) battle.Advance(1 / 18.2);
        Check(talker[0x15] == 0, "Nobody is near the talking object among the trees");
        bool spoke = false; for (int t = 0; t < 140 && !spoke; t++) { Teleport(battle, guest, (uint)spot.X * 32 + 16, (uint)spot.Y * 32 + 16); guest.Goal = null; guest.Route.Clear(); battle.Advance(1 / 18.2); spoke = talker[0x15] == 1; }
        Check(spoke && battle.InForest(guest), "11D34: a unit in the forest two cells away is noticed");
    }

    /// <summary>The marks 1DD88 of the player's units in the forest on the screen (a graphical run saves the picture).</summary>
    private async Task ForestSightScene()
    {
        var scene = GD.Load<PackedScene>("res://scenes/skirmish.tscn").Instantiate<SkirmishMain>(); AddChild(scene);
        for (int i = 0; i < 5; i++) await ToSignal(GetTree(), SceneTree.SignalName.ProcessFrame);
        var battle = scene.Battle; battle.AiEnabled = false; int player = battle.Rules.PlayerSlot; scene.ShowFog = false;
        var wood = Enumerable.Range(0, battle.Map.Width * battle.Map.Height).Select(i => new Vector2I(i % battle.Map.Width, i / battle.Map.Width)).ToList();
        var units = battle.Actors.Where(a => a.Record[3] == player && a.Alive && !a.Structure).Take(4).ToList(); var foe = battle.Actors.First(a => a.Record[3] == battle.Rules.EnemySlot && a.Alive && !a.Structure);
        var start = wood.First(c => c.X > 12 && c.Y > 12 && Enumerable.Range(0, 5).All(d => battle.InForestCell(c + new Vector2I(d, 0)) && battle.CanStand(foe, c + new Vector2I(d, 0))));
        for (int i = 0; i < units.Count; i++) { Teleport(battle, units[i], (uint)(start.X + i) * 32 + 16, (uint)start.Y * 32 + 16); units[i].Goal = null; units[i].Route.Clear(); }
        Teleport(battle, foe, (uint)(start.X + 4) * 32 + 16, (uint)start.Y * 32 + 16);
        units[1].Record[0x19] = (byte)(units[1].Parameters[0x45] / 2); units[2].Record[0x19] = (byte)(units[2].Parameters[0x45] / 4); scene.FocusForTest(units[1].Position + new Vector2(0, 90)); battle.Paused = true; scene.RunClock(1);
        for (int i = 0; i < 5; i++) await ToSignal(GetTree(), SceneTree.SignalName.ProcessFrame);
        Check(units.All(u => battle.HiddenFrom(u, player)) && battle.HiddenFrom(foe, player), "All five stand hidden in the forest"); Check(scene.Pick(foe.Position) == null, "6859: the pointer finds no foreign unit there");
        if (DisplayServer.GetName() != "headless")
        {
            await ToSignal(RenderingServer.Singleton, RenderingServer.SignalName.FramePostDraw); DirAccess.MakeDirRecursiveAbsolute(ProjectSettings.GlobalizePath("res://build"));
            GetViewport().GetTexture().GetImage().SavePng("res://build/forest-sight.png");
        }
        RemoveChild(scene); scene.QueueFree(); await ToSignal(GetTree(), SceneTree.SignalName.ProcessFrame);
    }
}
