using Godot;
using Northwind;
using Northwind.Remake;

public partial class TestRunner
{
    /// <summary>The towers of the remake (docs/remake.md): the machines and the scout, their price and work, what they hit, the forest, the save.</summary>
    private async System.Threading.Tasks.Task RemakeTowerChecks()
    {
        bool drawn = DisplayServer.GetName() != "headless"; if (drawn) RenderingServer.RenderLoopEnabled = false;
        async System.Threading.Tasks.Task Frames(int n) { for (int i = 0; i < n; i++) await ToSignal(GetTree(), SceneTree.SignalName.ProcessFrame); }
        await Frames(2); var director = RemakeDirector.Install(GetTree()); var game = GD.Load<PackedScene>("res://scenes/skirmish.tscn").Instantiate<SkirmishMain>(); AddChild(game);
        await Frames(3); var overlay = game.GetChildren().OfType<RemakeOverlay>().Single(); game.SetProcess(false);
        void Run(Skirmish w, double seconds) { for (int k = 0; k < seconds * 18.2; k++) w.Advance(1 / w.Rules.TicksPerSecond); }
        Skirmish Fresh(bool on = true)
        {
            SkirmishMain.ExtraRules = x => { RemakeDirector.Rules(x); x.TowerKinds = on; x.PlayerStartBoost = 20; x.Fauna = false; }; game.Restart(); var w = game.Battle; w.GrantPeople(60); byte p = (byte)w.Rules.PlayerSlot, e = (byte)w.Rules.EnemySlot;
            w.Diplomacy.Hostile[p] |= 1u << e; w.Diplomacy.Hostile[e] |= 1u << p; w.Diplomacy.Relations[p, e] = w.Diplomacy.Relations[e, p] = 1; return w;
        }
        // A bare field for the tower with the lane to its right.
        Vector2I Field(Skirmish w)
        {
            var home = w.PlayerCastle.Cell;
            for (int r = 6; r < 60; r++) for (int y = -r; y <= r; y++) for (int x = -r; x <= r; x++)
            {
                if (Math.Max(Math.Abs(x), Math.Abs(y)) != r) continue; var c = home + new Vector2I(x, y);
                if (Enumerable.Range(-2, 13).All(k => Enumerable.Range(-3, 7).All(v => w.CanStand(w.Hero, c + new Vector2I(k, v)) && !w.InForestCell(c + new Vector2I(k, v))))) return c;
            }
            throw new InvalidOperationException("no field");
        }
        var b = Fresh(false); var tower = b.SpawnForTest(13, Field(b), 0); Run(b, 1);
        game.SelectOne(tower.Id); Check(!b.RebuildTower(tower, TowerKind.Scout) && overlay.Panel.Commands.Card().All(c => c.Tower == TowerKind.Plain), "Without the rule a tower stays a tower");

        var found = new Dictionary<TowerKind, (int Kills, int Damage)>();
        foreach (var kind in new[] { TowerKind.Plain, TowerKind.Catapult, TowerKind.Ballista })
        {
            int kills = 0, wall = 0; double time = 0;
            for (byte seed = 0; seed < 4; seed++)
            {
                b = Fresh(); tower = b.SpawnForTest(13, Field(b), 0); tower.TowerKind = kind; Run(b, 6); b.SeedForTest((byte)(seed * 40), seed);
                var men = Enumerable.Range(0, 12).Select(k => b.SpawnForTest(k % 2 == 0 ? 0 : 18, tower.Cell + new Vector2I(9 + k / 6, k % 6 - 3), 1)).ToArray();   // militia and knights by halves
                double start = b.Elapsed; b.Attack(men.Select(a => a.Id), tower.Id); foreach (var a in men) a.Target = tower.Id;
                Run(b, 45); kills += men.Count(a => !a.Alive); time += b.Elapsed - start;
                b = Fresh(); tower = b.SpawnForTest(13, Field(b), 0); tower.TowerKind = kind; Run(b, 6); var house = b.SpawnForTest(3, tower.Cell + new Vector2I(7, 0), 1); int full = house.Health, before = full; for (int k = 0; k < 1092; k++) { b.Advance(1 / b.Rules.TicksPerSecond); wall += Math.Max(0, before - house.Health); before = house.Health; }
            }
            found[kind] = (kills, wall); GD.Print($"{kind}: {kills} of 48 men in 45 s, {wall / 4} of a barracks in 60 s");
        }
        Check(found[TowerKind.Plain].Damage == 0 && found[TowerKind.Catapult].Damage > 0 && found[TowerKind.Ballista].Damage > 0, "The machines break buildings, the arrows do not");
        Check(found[TowerKind.Catapult].Kills > 0 && found[TowerKind.Ballista].Kills > 0, "The machines kill men");

        // The order: the card, the price, the work, no arrows meanwhile; the journal and the image of the world keep it.
        b = Fresh(); var at = Vector2I.Zero;
        for (int r = 4; r < 20 && at == Vector2I.Zero; r++) for (int y = -r; y <= r; y++) for (int x = -r; x <= r; x++) { var c = b.PlayerCastle.Cell + new Vector2I(x, y); if (at == Vector2I.Zero && b.ProbeIndex(13, c).Status == ConstructionPlacementStatus.Clear) at = c; }
        tower = b.BuildIndex(13, at)!; game.SelectOne(tower.Id); Check(overlay.Panel.Commands.Card().All(c => c.Tower == TowerKind.Plain), "A tower under construction gets no machine");
        for (int k = 0; k < 400 && tower.ConstructionRemaining > 0; k++) Run(b, 1); Run(b, 1); var card = overlay.Panel.Commands.Card();
        Check(card.Count(c => c.Tower != TowerKind.Plain) >= 1 && card.Select(c => c.Cell).Distinct().Count() == card.Count, $"The finished tower offers {string.Join(", ", card.Where(c => c.Tower != TowerKind.Plain).Select(c => c.Label))}");
        overlay.Panel.Pointer = overlay.Panel.CellRect(2).GetCenter(); game.FocusWorld(tower.Position); await RemakeShot("remake-tower-card"); overlay.Panel.Pointer = null;
        long gold = b.Gold; overlay.Panel.Commands.PressKey("E", false); Check(tower.TowerNext == TowerKind.Scout && b.Gold == gold - 30, $"E puts a scout on it for 30 gold ({gold} -> {b.Gold})");
        Check(!b.RebuildTower(tower, TowerKind.Catapult), "One work at a time"); Run(b, 5); Check(tower.TowerKind == TowerKind.Plain && tower.TowerWork > 0, "The work takes time"); Run(b, 6); Check(tower.TowerKind == TowerKind.Scout, "The scout is up");
        var data = SkirmishSave.Capture(b, "towers"); var again = SkirmishMain.RestoreSkirmish(data); var same = again.Find(tower.Id);
        Check(b.Journal.Any(e => e.Op == "TowerKind") && same is { TowerKind: TowerKind.Scout } && again.Gold == b.Gold, $"The save keeps the scout ({same?.TowerKind}, {again.Gold}, {b.Gold})"); again.Dispose();

        // The forest: the plain tower does not see the man in it, with a scout near by it does; so does the player.
        b = Fresh(); var wood = Vector2I.Zero; var place = Vector2I.Zero; var home = b.PlayerCastle.Cell;
        foreach (var c in from y in Enumerable.Range(4, b.Map.Height - 8) from x in Enumerable.Range(4, b.Map.Width - 8) let c = new Vector2I(x, y) where b.InForestCell(c) orderby (c - home).LengthSquared() select c)
        {
            foreach (var d in new[] { Vector2I.Right, Vector2I.Left, Vector2I.Up, Vector2I.Down })
                if (Enumerable.Range(-1, 3).All(u => Enumerable.Range(-1, 3).All(v => b.CanStand(b.Hero, c + d * 3 + new Vector2I(u, v)) && b.CanStand(b.Hero, c + d * 9 + new Vector2I(u, v))))) { wood = c; place = d; break; }
            if (wood != Vector2I.Zero) break;
        }
        Check(wood != Vector2I.Zero, "There is a wood with a field beside it");
        tower = b.SpawnForTest(13, wood + place * 3, 0); var foe = b.SpawnForTest(18, wood, 1); var plain = b.SearchWorldForTest((byte)b.Rules.PlayerSlot);
        uint Seen() => OriginalTargetRules.FindEnemy(tower.Id, tower.Record, tower.Parameters, true, plain).Target;
        Check(b.HiddenFrom(foe, b.Rules.PlayerSlot) && Seen() != foe.Id, "The wood hides the man"); var scout = b.SpawnForTest(13, wood + place * 9, 0); Check(Seen() != foe.Id, "A plain tower more changes nothing");
        scout.TowerKind = TowerKind.Scout; Check(!b.HiddenFrom(foe, b.Rules.PlayerSlot) && Seen() == foe.Id, $"The scout shows him to the other tower and to the player (hidden {b.HiddenFrom(foe, b.Rules.PlayerSlot)}, target {b.Find(Seen())?.Source.TemplateName} at {b.Find(Seen())?.Cell}, man {foe.Id} at {foe.Cell})"); Check(b.HiddenFrom(b.SpawnForTest(18, wood, 0), b.Rules.EnemySlot), "but not to the enemy");
        int whole = foe.Health; for (int k = 0; k < 20 && foe.Alive && foe.Health == whole; k++) { Teleport(b, foe, (uint)(wood.X * 32 + 16), (uint)(wood.Y * 32 + 16)); Run(b, 1); } Check(foe.Health < whole, "and the tower hits him"); scout.Health = 0; Run(b, 1); Check(!b.Scouted(wood, b.Rules.PlayerSlot), "A fallen scout tower sees nothing");

        // The pictures of all four side by side.
        b = Fresh(); var row = Field(b); for (int k = 0; k < 4; k++) { var t = b.SpawnForTest(13, row + new Vector2I(k * 3, 0), 0); t.TowerKind = (TowerKind)k; t.TowerFacing = 2; }
        Run(b, 8); foreach (var t in b.Actors.Where(a => a.Index02 == 13)) BitConverter.TryWriteBytes(t.Record.AsSpan(1), (ushort)1616); game.FocusWorld(new Vector2(row.X + 5, row.Y) * 32); await RemakeShot("remake-towers");
        director.QueueFree(); game.QueueFree(); await Frames(1); if (drawn) RenderingServer.RenderLoopEnabled = true;
    }
}
