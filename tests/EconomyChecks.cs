using System.Buffers.Binary;
using Godot;
using Northwind;

public partial class TestRunner
{
    private static Vector2I EconomyTree(Skirmish battle, SkirmishActor worker, Func<Vector2I, bool>? free = null)
    {
        var trees = new List<Vector2I>();
        for (int y = 0; y < battle.Map.Height; y++) for (int x = 0; x < battle.Map.Width; x++)
        {
            var cell = new Vector2I(x, y);
            if (battle.Harvestable(cell) && ((Vector2)(cell * 32)).DistanceTo(battle.PlayerCastle.Position) < 500) trees.Add(cell);
        }
        var map = GameData.Read<MapData>("res://assets/imported/map.json");
        var properties = Convert.FromHexString(map.SegmentPropertiesHex);
        var constants = GameData.Read<OriginalTerrainData>("res://data/original_terrain.json");
        trees.RemoveAll(tree => {
            var cells = (uint[])battle.Map.Cells.Clone();
            return new OriginalTerrainCatalog(properties, constants).ClearTimber(cells, (byte)map.Width, (byte)map.Height, tree.X, tree.Y) == 0 ||
                OriginalForestryRules.IsTimber(OriginalForestryRules.Property(properties, cells[tree.Y * map.Width + tree.X]));
        });
        // Keep the forestry scenario anchored to the original army, independent of the new production exit.
        foreach (var tree in trees.Where(c => free?.Invoke(c) != false).OrderBy(c => ((Vector2)c).DistanceSquaredTo(battle.Hero.Cell)))
        foreach (var d in new[] { Vector2I.Up, Vector2I.Down, Vector2I.Left, Vector2I.Right })
        {
            var cell = tree + d;
            if (battle.CanStand(worker, cell) && battle.Move([worker.Id], cell) == 1 && worker.Goal == cell) return tree;
        }
        throw new InvalidOperationException("No reachable forest near the source castle");
    }
    private static Vector2I EconomyMillCell(Skirmish battle, Vector2I tree, SkirmishActor? worker = null, Func<Vector2I, bool>? explored = null)
    {
        var cells = new List<Vector2I>();
        for (int y = -12; y <= 12; y++) for (int x = -12; x <= 12; x++) cells.Add(battle.PlayerCastle.Cell + new Vector2I(x, y));
        var p = battle.MillTemplate.Construction;
        return cells.OrderBy(c => ((Vector2)c).DistanceSquaredTo(tree)).First(c =>
            !new Rect2I(c - new Vector2I(p.FootprintWidth / 2, p.FootprintHeight / 2), new(p.FootprintWidth, p.FootprintHeight)).HasPoint(tree) &&
            battle.ProbeMill(c).Status == ConstructionPlacementStatus.Clear && explored?.Invoke(c) != false &&
            (worker == null || (battle.MillEntry(c).Valid && battle.CanStand(worker, new((int)(battle.MillEntry(c).X >> 5), (int)(battle.MillEntry(c).Y >> 5))))));
    }
    private async Task EconomyChecks()
    {
        OriginalLumbermillChecks(); OriginalForestryMapChecks();
        using (var battle = CreateFundedSkirmish())
        {
            uint initial = battle.Wood;
            var worker = Recruit(battle, true) ?? throw new InvalidOperationException("Could not hire initial worker");
            Check(worker.Worker && !worker.Structure && worker.Record.Length == 54 && battle.Wood == initial - Skirmish.Price(battle.WorkerTemplate).Second,
                "Castle hires a mobile 54-byte worker and debits the native DAT price");
            var tree = EconomyTree(battle, worker);
            Check(battle.GatherTimber([battle.Hero.Id], tree) == 0 && battle.GatherTimber([worker.Id], tree) == 1,
                "Only workers accept a timber order");
            for (int i = 0; i < 2700 && worker.Record[0x2d] != 0x30; i++) battle.Advance(1.0 / battle.Rules.TicksPerSecond);
            Check(worker.Record[0x2d] == 0x30 && worker.Record[0x2f] == worker.Parameters[0x75] && (worker.Record[0x34] & 31) == 19,
                "Swing request retains the work gate until the animation impact");
            battle.Advance(1.0 / battle.Rules.TicksPerSecond);
            ushort swingFrame = (ushort)(worker.Template.InitialFrame + 8 * worker.Parameters[0x4a] + (worker.Record[0x25] & 7) * worker.Parameters[0x4b]);
            Check(worker.Record[0x2d] == 0x33 && worker.Frame == swingFrame && worker.Record[0x24] == 0,
                "Requested swing enters its original direction-specific frame block");
            battle.Paused = true; var frozenStrike = worker.Record.ToArray(); battle.Advance(10);
            Check(worker.Record.SequenceEqual(frozenStrike), "Pause freezes the entire strike record"); battle.Paused = false;
            for (int i = 0; i < 5; i++) battle.Advance(1.0 / battle.Rules.TicksPerSecond);
            Check(worker.Frame == swingFrame + 5 && worker.Record[0x2f] == worker.Parameters[0x75] && battle.Effects.Count + battle.Sparks.Count == 0,
                "Pre-impact frames retain the work gate and emit no chopping effect");
            battle.Advance(1.0 / battle.Rules.TicksPerSecond);
            Check(worker.Frame == swingFrame + 6 && worker.Record[0x2f] == 0 && battle.Effects.Count + battle.Sparks.Count == 1 && worker.Record[0x31] == 0,
                "Native impact frame resets the gate and emits one effect before cargo is granted");
            for (int i = 0; i < 900 && worker.Record[0x31] != 3; i++) battle.Advance(.1);
            Check(worker.Record[0x31] == 3 && worker.Source.TemplateIndex == 11 && worker.Record[0x0f] == 0x13 && worker.Record[0x20] == 255 && battle.Harvestable(tree) && worker.Record[0x34] == 0x20 && worker.Record[0x16] is 5 or 7,   // 91AB: +2 of experience by chance every 256 updates
                "Worker uses native work counters, retains the grove after one load and switches to loaded template");
            uint before = battle.Wood; battle.Advance(5);
            Check(battle.Wood == before && worker.Record[0x31] == 3 && battle.ProducedWood == 0,
                "Chopping and waiting without a sawmill do not credit the stock");
            battle.Stop([worker.Id]);
            Check((worker.Record[0x14] & 0x78) == 0x40 && worker.Record[0x31] == 3 && battle.GatherTimber([worker.Id], tree) == 0, "«Стоять» keeps the load; a carrier has no button «Рубить лес» (its slot 3 is empty)");
            var cell = EconomyMillCell(battle, tree);
            var mill = battle.BuildMill(cell) ?? throw new InvalidOperationException("Could not build sawmill");
            Check(mill.ConstructionRemaining > 0 && battle.Wood == before - Skirmish.Price(battle.MillTemplate).Second &&
                battle.ProbeMill(cell).Status == ConstructionPlacementStatus.Occupied,
                "Construction debits wood and immediately reserves the source footprint");
            Check(battle.ConstructionScriptKind(mill) == 11, $"The sawmill (ARMY__02.WRK 354 = k 11, a 25h-byte record) is built by its WRK script: k = {battle.ConstructionScriptKind(mill)}");
            var entry = battle.MillEntry(cell);
            var entryCell = new Vector2I((int)(entry.X >> 5), (int)(entry.Y >> 5)); var heroHome = battle.Hero.Cell;
            Check(battle.Move([battle.Hero.Id], entryCell) == 1 && battle.Hero.Goal == entryCell, "A friendly unit can block the receiver entrance");
            for (int i = 0; i < 2400 && (battle.Hero.Cell != entryCell || battle.Hero.Stepping); i++)
            {
                // the idle loaded worker wanders by the random streams and may stand in the entry: this check is about the hero, so the worker is put aside
                if (worker.Cell == entryCell && !worker.Stepping) Teleport(battle, worker, (uint)((entryCell.X + 1) * 32 + 16), (uint)((entryCell.Y - 1) * 32 + 16));
                battle.Advance(1.0 / battle.Rules.TicksPerSecond);
            }
            Check(battle.Hero.Cell == entryCell && !battle.Hero.Stepping, $"Entrance blocker reaches its cell before delivery begins (worker {worker.Cell} hero {battle.Hero.Cell} stepping {battle.Hero.Stepping} goal {battle.Hero.Goal} route {battle.Hero.Route.Count} to {entryCell} from {heroHome})");
            Check(battle.CarryLoad([worker.Id]) && (worker.Record[0x14] & 0x78) == 0x60, "«Отнести бревно» (61C7, the slot 4 of the carrier) sends the loaded worker to a sawmill");
            for (int i = 0; i < 1200 && battle.Hero.Cell == entryCell; i++) battle.Advance(1.0 / battle.Rules.TicksPerSecond);
            Check(battle.Hero.Cell != entryCell && worker.Record[0x31] == 3 && battle.ProducedWood == 0,
                "The sawmill script sends away an object standing at its entrance that carries nothing (+17 |= 20h, 8B37), the cargo is kept");
            battle.Paused = true; var frozenRetry = worker.Record.ToArray(); battle.Advance(10);
            Check(worker.Record.SequenceEqual(frozenRetry), "Pause freezes the native approach record"); battle.Paused = false;
            Check(battle.Move([battle.Hero.Id], heroHome) == 1, "The blocker can release the receiver entrance");
            Check(mill.Position.X % 32 == 0 && mill.Position.Y % 32 == 0 && entry.Valid && entry.X == (uint)mill.Position.X - 80 && entry.Y == (uint)mill.Position.Y + 16,
                "Even-sized sawmill uses the source anchor and the narrow worker's DAT entrance");
            before = battle.Wood;
            Check(battle.BuildMill(cell) == null && battle.BuildMill(new(-1, -1)) == null && battle.Wood == before,
                "Occupied and outside placements do not spend tutorial resources");
            battle.Paused = true; double remaining = mill.ConstructionRemaining; battle.Advance(10);
            Check(mill.ConstructionRemaining == remaining && Recruit(battle, true) == null && battle.BuildMill(cell) == null && battle.GatherTimber([worker.Id], tree) == 0,
                "Pause freezes construction and all economy orders");
            battle.Paused = false;
            for (int i = 0; i < 3600 && worker.Record[0x30] != 0xf3; i++) battle.Advance(1.0 / battle.Rules.TicksPerSecond);
            Check(worker.Record[0x30] == 0xf3 && worker.Position == new Vector2(entry.X, entry.Y) &&
                (worker.Record[0x17] & 64) != 0 && (mill.Record[0x17] & 64) != 0 && mill.Record[0x24] == 0,
                "Worker reaches the exact entrance and requests the native two-object handoff");
            uint handoffStock = battle.Wood; battle.Paused = true; var waiting = worker.Record.ToArray(); var waitingMill = mill.Record.ToArray(); battle.Advance(10);
            Check(worker.Record.SequenceEqual(waiting) && mill.Record.SequenceEqual(waitingMill), "Pause freezes a pending two-object handoff");
            battle.Paused = false; battle.Advance(1.0 / battle.Rules.TicksPerSecond);
            Check(worker.Record[0x31] == 0 && worker.Source.TemplateIndex == 10 && worker.Record[0x0f] == 0x3f && worker.Record[0x14] == 3 && worker.Record[0x15] == 0 &&
                mill.Record[0x24] == 1 && battle.Wood == handoffStock,
                $"Receiver acknowledges on its update; WRK return restores empty-worker fields before stock processing, and the same 8227 takes the request 58h of 9B2 ({worker.Record[0x14]:X}/{worker.Record[0x15]:X})");
            Check(Skirmish.TreeOf(worker) == tree && battle.HasTimberOrder(worker), "After the delivery 9B2 sends the worker back to the tree of his order (58h, +32/+33)");
            for (int i = 0; i < 3600 && battle.ProducedWood < 30; i++) battle.Advance(.1);
            Check(battle.ProducedWood == 30 && battle.Wood == initial - Skirmish.Price(battle.WorkerTemplate).Second - Skirmish.Price(battle.MillTemplate).Second + 30 &&
                worker.Record[0x31] == 0 && mill.Record[0x24] == 0 && battle.Harvestable(tree),
                $"Three loads travel through the native handoff and processing queue exactly once: wood={battle.Wood}, produced={battle.ProducedWood}, cargo={worker.Record[0x31]}, job={worker.JobText}, worker={worker.Position}, mill={mill.Position}");
            Check(mill.ConstructionRemaining == 0 && mill.Record[0x19] == mill.Template.InitialCondition && mill.Record[0x14] == 0 && mill.Record[0x0f] == 0x20,
                "Native C80D condition increments and completed-action transition finish the building");
            for (int i = 0; i < 3600 && battle.ProducedWood < 70; i++) battle.Advance(.1);
            Check(battle.ProducedWood == 70 && battle.TerrainRevision > 0 && battle.ClearedGroves.Contains(tree) && !battle.Harvestable(tree),
                $"Seventh load applies native terrain blending: produced={battle.ProducedWood}, job={worker.JobText}");
            for (int i = 0; i < 180 && (!battle.HasTimberOrder(worker) || Skirmish.TreeOf(worker) == tree); i++) battle.Advance(1.0 / battle.Rules.TicksPerSecond);
            Check(battle.HasTimberOrder(worker) && Skirmish.TreeOf(worker) is var next && next != tree && battle.Harvestable(next), $"Worker automatically finds another grove after source terrain replacement: tree={Skirmish.TreeOf(worker)}, job={worker.JobText}");
            for (int i = 0; i < 2700 && (worker.Record[0x2d] & 15) != 3; i++) battle.Advance(1.0 / battle.Rules.TicksPerSecond);
            Check((worker.Record[0x2d] & 15) == 3, "Automatic next-grove task starts another native swing");
            battle.Stop([worker.Id]); before = battle.Wood; battle.Advance(5);
            Check(!OriginalWorkerAnimation.Pending(worker.Record) && !battle.HasTimberOrder(worker) && worker.Record[0x31] == 0,
                "Stop lets the current swing finish, then stays idle without granting cargo");
            Check(battle.Wood == before && battle.ProducedWood == 70, "Stopping the worker prevents further loads");
            var second = EconomyMillCell(battle, tree, worker);
            var reserveMill = battle.BuildMill(second);
            Check(reserveMill != null && battle.Wood == before - Skirmish.Price(battle.MillTemplate).Second,
                "Delivered wood participates in a subsequent construction transaction");
            var nextTree = EconomyTree(battle, worker); battle.GatherTimber([worker.Id], nextTree);
            for (int i = 0; i < 1800 && worker.Record[0x31] != 3; i++) battle.Advance(.1);
            battle.Stop([worker.Id]); Check(worker.Record[0x31] == 3 && battle.CarryLoad([worker.Id]), "Another cargo starts a delivery to the original receiver");
            // 8659 chooses the receiver itself (the nearer of the two sawmills may replace the one of the order): the one it approaches is lost, the other must take the cargo.
            uint Receiver() => BinaryPrimitives.ReadUInt32LittleEndian(worker.Record.AsSpan(0x1c));
            for (int i = 0; i < 3600 && ((worker.Record[0x30] & 15) != 1 || (Receiver() != mill.Id && Receiver() != reserveMill!.Id)); i++) battle.Advance(1.0 / battle.Rules.TicksPerSecond);
            var lost = battle.Find(Receiver()); var surviving = lost == mill ? reserveMill! : mill;
            Check((worker.Record[0x30] & 15) == 1 && lost != null && (lost == mill || lost == reserveMill), "Target is lost during the native approach phase");
            if (lost == null) return;
            lost.Health = 0; lost.Record[0x19] = 0;
            battle.Occupancy.ReplaceMatchingFootprint(lost.Parameters[3], lost.Parameters[4], lost.Record[0x0d], (uint)lost.Position.X, (uint)lost.Position.Y, lost.Id, 0);
            for (int i = 0; i < 1200 && Receiver() != surviving.Id; i++) battle.Advance(1.0 / battle.Rules.TicksPerSecond);
            Check(Receiver() == surviving.Id && worker.Record[0x31] == 3 && battle.ProducedWood == 70,
                "Worker selects the surviving receiver while preserving the undelivered cargo");
            for (int i = 0; i < 3600 && battle.ProducedWood < 80; i++) battle.Advance(.1);
            Check(battle.ProducedWood == 80 && worker.Record[0x31] == 0 && worker.Source.TemplateIndex == 10, "Retargeted delivery completes once through the replacement sawmill");

        }
        GetTree().Root.Size = new Vector2I(1280, 800);
        var scene = GD.Load<PackedScene>("res://scenes/skirmish.tscn").Instantiate<SkirmishMain>(); AddChild(scene);
        for (int i = 0; i < 4; i++) await ToSignal(GetTree(), SceneTree.SignalName.ProcessFrame);
        var starterFarm = scene.Battle.BuildFarm(FarmSite(scene.Battle));
        Check(starterFarm != null, "Original zero-person start can build a farm without population cost");
        for (int i = 0; i < 4000 && scene.Battle.FreePeople < 3; i++) { scene.Battle.Hero.Health = 50; scene.Battle.Advance(1.0 / scene.Battle.Rules.TicksPerSecond); }   // the leader goes after the phantom from the jug and may burn in the wood it sets on fire (docs/turn-order.md)
        scene.SelectCastle(); uint previousRecruit = scene.Battle.LastRecruitId; scene.HireWorker();
        var hired = WaitForRecruit(scene.Battle, previousRecruit);
        scene.Selection.Clear(); scene.Selection.Add(hired.Id);
        Check(hired.Worker, "Castle UI hires and selects the new worker");
        bool Quiet(Vector2I c) => !scene.Battle.Actors.Any(a => a.Alive && a.Source.TemplateName == "Волк" && (a.Cell - c).LengthSquared() < 225);   // a wolf beside the grove bites the worker to death
        var forest = EconomyTree(scene.Battle, hired, c => Quiet(c) && scene.Pick((Vector2)(c * 32) + Vector2.One * 16) == null);   // a unit whose picture covers the click takes it, as in the game
        scene.IssueOrder((Vector2)(forest * 32) + Vector2.One * 16);
        Check(scene.Battle.HasTimberOrder(hired) && Skirmish.TreeOf(hired) == forest, "Context right-click on forest assigns the selected worker");
        scene.SelectCastle(); scene.BeginMillPlacement();
        Check(scene.PlacingMill, "Castle UI enters placement mode");
        var site = EconomyMillCell(scene.Battle, forest, explored: scene.Explored);   // AFA6: the click builds only where the player has been
        scene.Camera.Zoom = Vector2.One * 2; scene.FocusWorld((Vector2)(site * 32));
        for (int i = 0; i < 2; i++) await ToSignal(GetTree(), SceneTree.SignalName.ProcessFrame);
        var screen = scene.GetViewport().GetCanvasTransform() * ((Vector2)(site * 32) + Vector2.One * 16);
        if (DisplayServer.GetName() != "headless")
        {
            Input.WarpMouse(screen);
            for (int i = 0; i < 3; i++) await ToSignal(GetTree(), SceneTree.SignalName.ProcessFrame);
            await ToSignal(RenderingServer.Singleton, RenderingServer.SignalName.FramePostDraw);
            DirAccess.MakeDirRecursiveAbsolute(ProjectSettings.GlobalizePath("res://build"));
            GetViewport().GetTexture().GetImage().SavePng("res://build/delivery-entry.png");
        }
        // AD5F reads all three planes: a bird over the site refuses the building, as in the original. The scene runs by the clock, so wait until it has flown on.
        for (int i = 0; i < 600 && scene.Battle.ProbeMill(site).Status != ConstructionPlacementStatus.Clear; i++) await ToSignal(GetTree(), SceneTree.SignalName.ProcessFrame);
        Check(scene.Battle.ProbeMill(site).Status == ConstructionPlacementStatus.Clear, "The site is free for the click");
        Input.ParseInputEvent(new InputEventMouseButton { ButtonIndex = MouseButton.Left, Pressed = true, Position = screen });
        Input.ParseInputEvent(new InputEventMouseButton { ButtonIndex = MouseButton.Left, Pressed = false, Position = screen });
        await ToSignal(GetTree(), SceneTree.SignalName.ProcessFrame);
        Check(!scene.PlacingMill && scene.Battle.Actors.Any(a => a.Source.TemplateName == "Лесопилка"), "World placement click creates the sawmill");
        scene.TogglePause(); scene.Selection.Clear(); scene.Selection.Add(hired.Id);
        for (int i = 0; i < 3; i++) await ToSignal(GetTree(), SceneTree.SignalName.ProcessFrame);
        if (DisplayServer.GetName() != "headless")
        {
            await ToSignal(RenderingServer.Singleton, RenderingServer.SignalName.FramePostDraw);
            DirAccess.MakeDirRecursiveAbsolute(ProjectSettings.GlobalizePath("res://build"));
            GetViewport().GetTexture().GetImage().SavePng("res://build/economy.png");
        }
        scene.TogglePause();
        for (int i = 0; i < 3000 && ((hired.Record[0x2d] & 15) != 3 || hired.Record[0x24] != 5); i++) scene.Battle.Advance(1.0 / scene.Battle.Rules.TicksPerSecond);
        Check((hired.Record[0x2d] & 15) == 3 && hired.Record[0x24] == 5, "UI worker reaches a source chopping frame");
        scene.TogglePause(); scene.Camera.Position = hired.Position; scene._Process(0);
        for (int i = 0; i < 3; i++) await ToSignal(GetTree(), SceneTree.SignalName.ProcessFrame);
        if (DisplayServer.GetName() != "headless")
        {
            await ToSignal(RenderingServer.Singleton, RenderingServer.SignalName.FramePostDraw);
            GetViewport().GetTexture().GetImage().SavePng("res://build/worker-strike.png");
        }
        scene.TogglePause();
        for (int i = 0; i < 3600 && scene.Battle.ProducedWood < 70; i++) scene.Battle.Advance(.1);
        Check(scene.Battle.ProducedWood >= 70 && scene.Battle.TerrainRevision > 0, "UI-issued hiring, gathering and placement complete seven loads and change terrain");
        scene.TogglePause(); scene._Process(0);
        for (int i = 0; i < 3; i++) await ToSignal(GetTree(), SceneTree.SignalName.ProcessFrame);
        if (DisplayServer.GetName() != "headless")
        {
            await ToSignal(RenderingServer.Singleton, RenderingServer.SignalName.FramePostDraw);
            GetViewport().GetTexture().GetImage().SavePng("res://build/economy-delivery.png");
        }
        RemoveChild(scene); scene.Free();
    }
}
