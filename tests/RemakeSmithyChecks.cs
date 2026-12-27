using Godot;
using Northwind;
using Northwind.Remake;

public partial class TestRunner
{
    /// <summary>The smithy of the remake (docs/remake.md): the building, the queue, what every upgrade does, the save, the way to another map, the AI and the panel.</summary>
    private async System.Threading.Tasks.Task RemakeSmithyChecks()
    {
        bool drawn = DisplayServer.GetName() != "headless"; if (drawn) RenderingServer.RenderLoopEnabled = false;
        async System.Threading.Tasks.Task Frames(int n) { for (int i = 0; i < n; i++) await ToSignal(GetTree(), SceneTree.SignalName.ProcessFrame); }
        await Frames(2); var director = RemakeDirector.Install(GetTree()); var game = GD.Load<PackedScene>("res://scenes/skirmish.tscn").Instantiate<SkirmishMain>(); AddChild(game);
        await Frames(3); var overlay = game.GetChildren().OfType<RemakeOverlay>().Single(); game.SetProcess(false);
        void Run(Skirmish w, double seconds) { for (int k = 0; k < seconds * 18.2; k++) w.Advance(1 / w.Rules.TicksPerSecond); }
        Skirmish Fresh(bool on = true, int level = 0)
        {
            SkirmishMain.ExtraRules = x => { RemakeDirector.Rules(x); x.Smithy = on; x.PlayerStartBoost = 20; x.Fauna = false; x.AiLevel = level; }; game.Restart(); var w = game.Battle; w.GrantPeople(60); byte p = (byte)w.Rules.PlayerSlot, e = (byte)w.Rules.EnemySlot;
            w.Diplomacy.Hostile[p] |= 1u << e; w.Diplomacy.Hostile[e] |= 1u << p; w.Diplomacy.Relations[p, e] = w.Diplomacy.Relations[e, p] = 1; return w;
        }
        Vector2I Field(Skirmish w, int wide = 16, int high = 9)
        {
            var home = w.PlayerCastle.Cell;
            for (int r = 6; r < 70; r++) for (int y = -r; y <= r; y++) for (int x = -r; x <= r; x++)
            {
                if (Math.Max(Math.Abs(x), Math.Abs(y)) != r) continue; var c = home + new Vector2I(x, y);
                if (Enumerable.Range(-1, wide).All(k => Enumerable.Range(-high / 2, high).All(v => w.CanStand(w.Hero, c + new Vector2I(k, v)) && !w.InForestCell(c + new Vector2I(k, v))))) return c;
            }
            throw new InvalidOperationException("no field");
        }
        var b = Fresh(); int me = b.Rules.PlayerSlot, he = b.Rules.EnemySlot;
        Vector2I Site(int index) { for (int r = 4; r < 24; r++) for (int y = -r; y <= r; y++) for (int x = -r; x <= r; x++) { var c = b.PlayerCastle.Cell + new Vector2I(x, y); if (b.ProbeIndex(index, c).Status == ConstructionPlacementStatus.Clear) return c; } throw new InvalidOperationException("no site"); }
        void Finish(SkirmishActor a) { for (int k = 0; k < 600 && a.ConstructionRemaining > 0; k++) Run(b, 1); Run(b, 1); }

        // The building.
        foreach (var a in b.Actors.Where(a => a.Team == 0 && a.Index02 == 3)) a.Health = 0;
        Run(b, 1); game.SelectOne(b.PlayerCastle.Id); Check(!b.KnowsSmithy(me) && b.BuildSmithy(Site(12)) == null, "No smithy without a barracks");
        var button = overlay.Panel.Commands.Card().Find(c => c.Smithy); Check(button is { Enabled: false }, "The castle shows it, dark");
        var barracks = b.BuildBarracks(Site(3))!; Finish(barracks); Check(b.KnowsSmithy(me), "The barracks opens it");
        button = overlay.Panel.Commands.Card().Find(c => c.Smithy)!; Check(button.Enabled && overlay.Panel.Commands.Card().Select(c => c.Cell).Distinct().Count() == overlay.Panel.Commands.Card().Count, "The button is alive and alone in its cell");
        overlay.Panel.Commands.Press(button); Check(game.PlacingSmithy && game.PlacingTemplate?.TemplateIndex == 12, "It begins the placing");
        var site = Site(12); var tree = b.TreeOf(me).ToArray(); var purse = b.Resources; var smithy = b.BuildSmithy(site)!; game.EndPlacingForTest();
        Check(purse.First - b.Resources.First == 60 && purse.Second - b.Resources.Second == 100 && purse.Third - b.Resources.Third == 200 && purse.Fourth - b.Resources.Fourth == 3, "Its price");
        Check(tree.AsSpan().SequenceEqual(b.TreeOf(me)), "It opens nothing in the tree of the laboratory"); Check(!b.Forge(smithy, UpgradeKind.FootAttack), "Nothing is forged before it stands");
        Finish(smithy); Check(Skirmish.IsSmithy(smithy) && !Skirmish.IsPlayerLab(smithy) && smithy.Title == "Кузница", "It stands, and it is no laboratory");
        Run(b, 60); Check(smithy.Record[0x15] == 0, "It researches nothing");

        // The queue.
        purse = b.Resources; Check(b.Forge(smithy, UpgradeKind.FootAttack) && !b.Forge(smithy, UpgradeKind.FootAttack) && b.Forge(smithy, UpgradeKind.ArchersArmour), "Two kinds, each once");
        Check(purse.First - b.Resources.First == 120 && purse.Second - b.Resources.Second == 80 && purse.Third - b.Resources.Third == 300, $"Both are paid at once ({purse.First - b.Resources.First}, {purse.Second - b.Resources.Second}, {purse.Third - b.Resources.Third})");
        var before = b.Resources; Check(b.CancelForge(smithy, 1) && b.Resources.First - before.First == 40 && b.Resources.Second - before.Second == 80 && b.Resources.Third - before.Third == 150 && !b.CancelForge(smithy, 1), "The whole price comes back");
        Run(b, 30); Check(b.UpgradeLevel(me, UpgradeKind.FootAttack) == 0 && b.ForgeWork(smithy).Done is > 25 and < 35, $"Half of the work after half a minute ({b.ForgeWork(smithy).Done:0.0})");
        var data = SkirmishSave.Capture(b, "smithy"); var again = SkirmishMain.RestoreSkirmish(data); Check(again.Find(smithy.Id) is { Smithy: true } same && again.ForgeWork(same).Queue is [UpgradeKind.FootAttack], "The save repeats it"); again.Dispose();
        Run(b, 32); Check(b.UpgradeLevel(me, UpgradeKind.FootAttack) == 1 && b.ForgeWork(smithy).Queue.Length == 0, "The first level is ready after a minute");
        b.SetUpgradeForTest(me, UpgradeKind.ArchersReach, 1); var bow = b.SpawnForTest(1, Field(b), 0); Run(b, 1); Check(bow.Parameters[0x72] == 8, "The archers reach further");
        var image = SkirmishSave.Capture(b, "", image: true); again = SkirmishMain.RestoreSkirmish(image); Check(again.UpgradeLevel(me, UpgradeKind.FootAttack) == 1 && again.Find(bow.Id)!.Parameters[0x72] == 8, "The image of the world keeps the levels"); Run(again, 5); again.Dispose();
        Check(b.Forge(smithy, UpgradeKind.FootAttack) && b.HandOver(smithy, (byte)he) && b.ForgeWork(smithy).Queue.Length == 0 && b.HandOver(smithy, (byte)me), "Who takes the smithy does not get the work");

        // The panel: the pages, the hint, the queue with its cross, the levels of a unit.
        game.SelectOne(smithy.Id); var page = overlay.Panel.Commands.Card(); Check(page.Count(c => c.Upgrade != null) == 10 && page.TrueForAll(c => c.Slot is not { Mode: 9 }) && page.Select(c => c.Cell).Distinct().Count() == page.Count, "Ten upgrades on the first page, no way into the laboratory");
        b.SetUpgradeForTest(me, UpgradeKind.ArchersAttack, 2); b.SetUpgradeForTest(me, UpgradeKind.FootArmour, 1); b.SetUpgradeForTest(me, UpgradeKind.Walls, 3); await RemakeShot("remake-smithy-idle");
        Check(overlay.Panel.Commands.PressKey("W", false) && overlay.Panel.Commands.PressKey("A", false) && !overlay.Panel.Commands.PressKey("T", false) && b.ForgeWork(smithy).Queue is [UpgradeKind.FootAttack, UpgradeKind.ArchersArmour], "The keys put two into the queue, the finished one is dark"); Run(b, 20);
        overlay.Panel.Commands.PressKey("G", false); overlay.Panel.Pointer = overlay.Panel.CellRect(0).GetCenter(); game.FocusWorld(smithy.Position); game.QueueRedraw(); await RemakeShot("remake-smithy-work"); overlay.Panel.Press(overlay.Panel.QueueRect(1).GetCenter(), MouseButton.Left); Check(b.ForgeWork(smithy).Queue is [UpgradeKind.FootAttack, UpgradeKind.Training], "A click takes one out");
        Check(overlay.Panel.Commands.PressKey("Z", false) && overlay.Panel.Commands.Card().Count(c => c.Upgrade != null) == 4, "The special ones on the second page"); overlay.Panel.Pointer = overlay.Panel.CellRect(1).GetCenter(); await RemakeShot("remake-smithy-special"); overlay.Panel.Commands.PressKey("Z", false); overlay.Panel.Pointer = null;
        game.SelectOne(bow.Id); await RemakeShot("remake-smithy-archer"); game.SelectOne(b.PlayerCastle.Id); overlay.Panel.Pointer = overlay.Panel.CellRect(button.Cell).GetCenter(); await RemakeShot("remake-smithy-castle"); overlay.Panel.Pointer = null;

        // The levels go with the leader.
        b.SetUpgradeForTest(me, UpgradeKind.Walls, 0); var state = b.SmithyState(); b = Fresh(); b.SetUpgradeForTest(me, UpgradeKind.Walls, 2); b.TakeSmithyState(state);
        Check(b.UpgradeLevel(me, UpgradeKind.FootAttack) == 1 && b.UpgradeLevel(me, UpgradeKind.Walls) == 2 && b.UpgradeLevel(he, UpgradeKind.FootAttack) == 0 && b.Journal.Any(e => e.Op == "Smithy"), "They come along and take nothing away");

        // The blows: 12 against 12, several fights; the left side has the levels.
        (int Mine, int Theirs) Fight(int unit, Action<Skirmish> arm)
        {
            int mine = 0, theirs = 0;
            for (byte seed = 0; seed < 6; seed++)
            {
                b = Fresh(); arm(b); var at = Field(b); b.SeedForTest((byte)(seed * 41), seed);
                var ours = Enumerable.Range(0, 12).Select(k => b.SpawnForTest(unit, at + new Vector2I(4 + k / 6, k % 6 - 3), 0)).ToArray(); var foes = Enumerable.Range(0, 12).Select(k => b.SpawnForTest(unit, at + new Vector2I(8 + k / 6, k % 6 - 3), 1)).ToArray();
                for (int t = 0; t < 45; t++)
                {   // who has nobody to fight goes to the next one
                    foreach (var (side, other) in new[] { (ours, foes), (foes, ours) }) foreach (var a in side) if (a.Alive && a.Target == 0 && other.Where(o => o.Alive).OrderBy(o => o.Position.DistanceSquaredTo(a.Position)).ThenBy(o => o.Id).FirstOrDefault() is { } next) a.Target = next.Id;
                    Run(b, 1);
                } mine += ours.Count(a => a.Alive); theirs += foes.Count(a => a.Alive);
            }
            return (mine, theirs);
        }
        var even = Fight(0, _ => { }); var sharp = Fight(0, w => w.SetUpgradeForTest(me, UpgradeKind.FootAttack, 3)); var mail = Fight(0, w => w.SetUpgradeForTest(me, UpgradeKind.FootArmour, 3));
        var both = Fight(0, w => { w.SetUpgradeForTest(me, UpgradeKind.FootAttack, 3); w.SetUpgradeForTest(he, UpgradeKind.FootArmour, 3); }); var bows = Fight(1, _ => { }); var hot = Fight(1, w => w.SetUpgradeForTest(me, UpgradeKind.ArchersAttack, 3)); var wrong = Fight(0, w => w.SetUpgradeForTest(me, UpgradeKind.ArchersAttack, 3));
        GD.Print($"Left of 72: foot even {even}, attack 3 {sharp}, armour 3 {mail}, attack 3 against armour 3 {both}; archers even {bows}, attack 3 {hot}");
        Check(sharp.Mine - sharp.Theirs > even.Mine - even.Theirs + 12 && mail.Mine - mail.Theirs > even.Mine - even.Theirs + 12 && hot.Mine - hot.Theirs > bows.Mine - bows.Theirs + 8, "The levels win fights"); Check(Math.Abs(both.Mine - both.Theirs - even.Mine + even.Theirs) <= 16 && wrong == even, "Equal levels and those of other troops change nothing");

        // The special ones.
        int Way(int level) { b = Fresh(); b.SetUpgradeForTest(me, UpgradeKind.HorseSpeed, level); var at = Field(b); var rider = b.SpawnForTest(21, at, 0); b.Move([rider.Id], at + new Vector2I(13, 0)); Run(b, 3); return (int)rider.Position.X - at.X * 32; }
        int slow = Way(0), fast = Way(1); Check(fast > slow * 1.12, $"The horses run faster ({slow}, {fast})");
        int Wall(int level, int aim)
        {
            int lost = 0; for (byte seed = 0; seed < 4; seed++)
            {
                b = Fresh(); b.SetUpgradeForTest(me, UpgradeKind.SiegeAim, aim); var at = Field(b, 18); var house = b.SpawnForTest(13, at + new Vector2I(8, 0), 1); house.TowerKind = TowerKind.Scout; Run(b, 1); b.SetUpgradeForTest(house.Record[3], UpgradeKind.Walls, level); b.SeedForTest((byte)(seed * 40), seed);
                var guns = Enumerable.Range(0, 5).Select(k => b.SpawnForTest(16, at + new Vector2I(1, k - 2), 0)).ToArray(); b.Attack(guns.Select(g => g.Id), house.Id); int full = house.Health; Run(b, 18); lost += full - Math.Max(0, house.Health);
            }
            return lost;
        }
        int bare = Wall(0, 0), thick = Wall(3, 0), aimed = Wall(0, 1); GD.Print($"Five catapults in 18 s, four times: {bare}, against walls 3 {thick}, with the aim {aimed}"); Check(thick < bare * .8 && aimed > bare * 1.1, "The walls stand longer, the aim hits more");
        b = Fresh(); b.SetUpgradeForTest(me, UpgradeKind.FootBandage, 1); var hurt = b.SpawnForTest(0, Field(b), 0); hurt.Health = 3; Run(b, 12); Check(hurt.Health is >= 5 and <= 8, $"The wounds close ({hurt.Health})");
        b.SetUpgradeForTest(me, UpgradeKind.Training, 1); barracks = b.BuildBarracks(Site(3))!; Finish(barracks); b.QueueBarracksMilitia(barracks); for (int k = 0; k < 60 && b.Actors.All(a => a.Id != b.LastRecruitId); k++) Run(b, 1); Check(b.Find(b.LastRecruitId)?.Record[0x16] >= Skirmish.TrainedExperience, "The recruit knows something");

        // The AI.
        b = Fresh(level: 9); Run(b, 1); Check(b.UpgradeLevel(he, UpgradeKind.SiegeArmour) == 2 && b.UpgradeLevel(me, UpgradeKind.SiegeArmour) == 0, "The settlements of the late maps are armed");
        b = Fresh(level: 1); Run(b, 1); Check(b.UpgradeLevel(he, UpgradeKind.FootAttack) == 0, "Those of the first are not");
        b = Fresh(false); Check(b.BuildSmithy(Site(12)) == null && b.UpgradeLevel(me, UpgradeKind.FootAttack) == 0, "Without the rule there is no smithy");
        // To the next map and back: what is learned there comes home.
        b = Fresh(); b.SetUpgradeForTest(me, UpgradeKind.FootAttack, 2); int start = MapAssets.Current; Check(game.TravelTo(2) && game.Battle != b && game.Battle.UpgradeLevel(game.Battle.Rules.PlayerSlot, UpgradeKind.FootAttack) == 2, "The levels go to the next map");
        game.Battle.SetUpgradeForTest(game.Battle.Rules.PlayerSlot, UpgradeKind.Walls, 1); Check(game.TravelTo(start) && game.Battle.UpgradeLevel(me, UpgradeKind.Walls) == 1 && game.Battle.UpgradeLevel(me, UpgradeKind.FootAttack) == 2, "and come back with more"); MapAssets.Current = start;
        director.QueueFree(); game.QueueFree(); await Frames(1); if (drawn) RenderingServer.RenderLoopEnabled = true;
    }
}
