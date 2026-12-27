using System;
using System.Linq;
using Godot;
using Northwind;
using Northwind.Remake;

/// <summary>The second list of the comforts of the remake (docs/remake.md, «Удобства 38–70»): who works by himself, what is told before it is too late, whom one button chooses.</summary>
public partial class TestRunner
{
    private async System.Threading.Tasks.Task RemakeComfortChecks()
    {
        bool drawn = DisplayServer.GetName() != "headless";
        async System.Threading.Tasks.Task Frames(int n) { for (int i = 0; i < n; i++) await ToSignal(GetTree(), SceneTree.SignalName.ProcessFrame); }
        bool kept = RemakeSettings.Keep; RemakeSettings.Keep = false; await Frames(2); var director = RemakeDirector.Install(GetTree()); var game = GD.Load<PackedScene>("res://scenes/skirmish.tscn").Instantiate<SkirmishMain>(); AddChild(game);
        await Frames(3); var overlay = game.GetChildren().OfType<RemakeOverlay>().Single(); game.SetProcess(false); overlay.SetProcess(false);
        Skirmish b = null!;
        async System.Threading.Tasks.Task Fresh() { game.Restart(); b = game.Battle; b.FrameBudgetMs = 0; b.SearchTimeLimitMs = 0; b.Rules.TestMode = false; b.SetResources(new(9000, 9000, 9000, 60)); overlay._Process(.01); await Frames(1); foreach (var beast in b.Actors.Where(a => a is { Team: not 0, Structure: false } && (a.Cell - b.PlayerCastle.Cell).Length() < 40)) beast.Health = 0; }
        void Run(double seconds, Func<bool>? done = null) { for (int k = 0; k < seconds * b.Rules.TicksPerSecond && done?.Invoke() != true; k++) { b.Advance(1.001 / b.Rules.TicksPerSecond); overlay._Process(.055); } }
        async System.Threading.Tasks.Task Shot(string name) { if (!drawn) return; overlay._Process(0); await RemakeShot(name); }
        try
        {
            await WorkChecks(); await SquadChecks(); await UnrestChecks();
        }
        finally { foreach (var (id, _, usual) in RemakeSettings.Helps) RemakeSettings.Turn(id, usual); RemakeSettings.Keep = kept; game.QueueFree(); director.QueueFree(); await Frames(2); }

        // 38, 39: the workers and the mine.
        async System.Threading.Tasks.Task WorkChecks()
        {
            await Fresh(); var home = b.PlayerCastle.Cell; SkirmishActor? Build(Func<Vector2I, ConstructionPlacement> probe, Func<Vector2I, SkirmishActor?> build, Func<Vector2I, int>? worth = null) => (from y in Enumerable.Range(-20, 41) from x in Enumerable.Range(-20, 41) let c = home + new Vector2I(x, y) where probe(c).Status == ConstructionPlacementStatus.Clear orderby -(worth?.Invoke(c) ?? 0), (c - home).LengthSquared() select c).Select(build).FirstOrDefault(m => m != null);
            var mine = Build(c => b.ProbeMine(c), c => b.BuildMine(c), c => b.MineDepositAt(c).Count > 0 ? 1 : 0)!; Run(240, () => mine.ConstructionRemaining <= 0); Check(mine.ConstructionRemaining <= 0 && Foreman.Stock(mine) > 0, $"The mine stands ({Foreman.Stock(mine)})");
            var men = Enumerable.Range(0, 3).Select(k => b.SpawnForTest(10, home + new Vector2I(3 + k, 6), 0)).ToArray(); Run(6); Check(men.All(Foreman.Idle), "New workers wait"); b.Stop([men[2].Id]);
            Run(12); Check(men.Take(2).All(a => !Foreman.Idle(a)) && Foreman.Hands(b, mine) == 2, $"After ten seconds they serve the mine ({string.Join(", ", men.Select(a => a.JobText))}, {Foreman.Hands(b, mine)})"); Check(Foreman.Idle(men[2]), "Who was told to stand stands");
            game.SelectOne(mine.Id); await Shot("remake-mine"); RemakeSettings.Turn("work", false); var fourth = b.SpawnForTest(10, home + new Vector2I(2, 7), 0); Run(20); Check(Foreman.Idle(fourth), "Switched off, nobody is sent"); RemakeSettings.Turn("work", true);
            int told = overlay.Journal.Entries.Count(e => e.Text.StartsWith("Руда кончается")); BitConverter.TryWriteBytes(mine.Record.AsSpan(0x24), 1050u); Run(120, () => Foreman.Stock(mine) <= 1000); Run(1); Check(overlay.Journal.Entries.Count(e => e.Text.StartsWith("Руда кончается")) == told + 1, "The end of the ore is told ahead");
            // The mine is gone: the forest, once there is a sawmill.
            var mill = Build(c => b.ProbeMill(c), c => b.BuildMill(c))!; Run(240, () => mill.ConstructionRemaining <= 0); BitConverter.TryWriteBytes(mine.Record.AsSpan(0x24), 0u); Run(60, () => men[0].LastJob is { Kind: WorkerJobKind.Timber }); Check(men[0].LastJob is { Kind: WorkerJobKind.Timber }, $"Without ore he goes to the forest ({men[0].JobText}, {men[0].LastJob})");
        }
        // 44, 45: the wounded and the experienced.
        async System.Threading.Tasks.Task SquadChecks()
        {
            await Fresh(); var home = b.PlayerCastle.Cell; var men = Enumerable.Range(0, 8).Select(k => b.SpawnForTest(k % 2, home + new Vector2I(4 + k % 4, 10 + k / 4), 0)).ToArray(); foreach (var (a, k) in men.Select((a, k) => (a, k))) { a.Record[0x16] = (byte)(k * 16); if (k is 1 or 5) a.Health = 3; }
            var all = men.Select(a => a.Id).ToList(); var card = overlay.Panel.Commands; ControlGroups.SelectUnits(game, all); Check(card.Card().Select(c => c.Cell).Distinct().Count() == card.Card().Count, "Every order has a cell of its own"); await Shot("remake-squad");
            Check(card.PressKey("E", false) && game.Selection.SetEquals(men.Where((_, k) => k >= 2).Select(a => a.Id)), $"E chooses the experienced ({game.Selection.Count})"); ControlGroups.SelectUnits(game, all); Check(card.PressKey("W", false) && game.Selection.SetEquals([men[1].Id, men[5].Id]), "W chooses the wounded");
            ControlGroups.SelectUnits(game, all); Check(card.PressKey("R", false) && men.Count(a => a.Goal != null) == 2, $"R sends the wounded alone ({men.Count(a => a.Goal != null)})"); Run(25); Check(new[] { men[1], men[5] }.All(a => a.Alive && (a.Cell - home).Length() < 7), $"They come to the castle ({men[1].Cell}, {men[5].Cell}, {home})");
            foreach (var a in men) a.Health = a.MaxHealth; Check(card.Card().Single(c => c.Act == UnitAct.Heal) is { Enabled: false }, "Without wounded the button rests");
        }
        // 41: the discontent.
        async System.Threading.Tasks.Task UnrestChecks()
        {
            await Fresh(); Run(1); Check(overlay.Panel.Unrest() == null, $"All is well at first ({overlay.Panel.Unrest()})"); b.SetPlayerDiscontentForTest(6000); Run(1); var shown = overlay.Panel.Unrest();
            Check(shown is { Bad: true } && shown.Value.Title.Contains("60 %") && overlay.Journal.Entries.Any(e => e.Text == "Люди недовольны"), $"The badge tells of it ({shown})"); overlay.Panel.Pointer = overlay.Panel.UnrestRect.GetCenter(); await Shot("remake-unrest"); overlay.Panel.Pointer = null;
            for (int k = 0; k < 30; k++) b.SpawnForTest(0, b.PlayerCastle.Cell + new Vector2I(-10 + k % 10, 9 + k / 10), 0); b.SetPlayerDiscontentForTest(0); b.SetResources(b.Resources with { Third = 0 }); Run(16); Check(overlay.Panel.Unrest() is { Bad: true } poor && poor.Title.StartsWith("Не хватает на жалованье"), $"The wages are counted ahead ({overlay.Panel.Unrest()}, {b.NextTax})");
        }
    }
}
