using Godot;
using Northwind;
public partial class TestRunner
{
    private async System.Threading.Tasks.Task Shots()
    {
        var scene = GD.Load<PackedScene>("res://scenes/skirmish.tscn").Instantiate<SkirmishMain>(); AddChild(scene);
        for (int i = 0; i < 5; i++) await ToSignal(GetTree(), SceneTree.SignalName.ProcessFrame);
        GetTree().Root.Size = new Vector2I(1280, 720);
        for (int t = 0; t < (int)(240 * 18.2); t++) scene.Battle.Advance(1 / 18.2);
        DirAccess.MakeDirRecursiveAbsolute(ProjectSettings.GlobalizePath("res://build"));
        foreach (var g in scene.Battle.Actors.Where(x => x.Alive && x.Team == 2 && !x.Structure).GroupBy(x => x.Source.TemplateName + "/" + x.Source.TemplateIndex)) GD.Print("RIVAL " + g.Key + " ×" + g.Count() + " frames " + string.Join(",", g.Take(3).Select(x => x.Frame)));
        var chopper = scene.Battle.Actors.FirstOrDefault(x => x.Alive && x.Worker && x.JobText == "Рубит дерево");
        for (int t = 0; t < (int)(120 * 18.2) && chopper == null; t++) { scene.Battle.Advance(1 / 18.2); chopper = scene.Battle.Actors.FirstOrDefault(x => x.Alive && x.Worker && x.JobText == "Рубит дерево"); }
        if (chopper != null) { var seq = new List<int>(); for (int t = 0; t < 60; t++) { scene.Battle.Advance(1 / 18.2); seq.Add(chopper.Frame); } GD.Print("CHOP " + chopper.Source.TemplateIndex + " frames " + string.Join(",", seq)); }
        { var victim = scene.Battle.Actors.First(x => x.Alive && !x.Structure && !x.Worker && x.Team == 1);
          typeof(Skirmish).GetMethod("Bury", System.Reflection.BindingFlags.NonPublic | System.Reflection.BindingFlags.Instance | System.Reflection.BindingFlags.Public)!.Invoke(scene.Battle, [victim]);
          var seq = new List<string>(); for (int t = 0; t < 120; t++) { scene.Battle.Advance(1 / 18.2); seq.Add(victim.Frame + (victim.Dying ? "d" : "") + (victim.Alive ? "a" : "")); }
          scene.FocusWorld(victim.Position); for (int i = 0; i < 3; i++) await ToSignal(GetTree(), SceneTree.SignalName.ProcessFrame); await ToSignal(RenderingServer.Singleton, RenderingServer.SignalName.FramePostDraw); GetViewport().GetTexture().GetImage().SavePng("res://build/shot-death.png"); GD.Print("CORPSES " + scene.Battle.Corpses.Count);
          GD.Print("DEATH " + victim.Source.TemplateName + " " + string.Join(",", seq.Distinct())); }
        { var site = scene.Battle.Actors.FirstOrDefault(x => x.Structure && x.Alive && x.ConstructionRemaining > 0);
          for (int t = 0; t < (int)(300 * 18.2) && site == null; t++) { scene.Battle.Advance(1 / 18.2); site = scene.Battle.Actors.FirstOrDefault(x => x.Structure && x.Alive && x.ConstructionRemaining > 0); }
          if (site != null) { var seq = new List<string>(); for (int t = 0; t < (int)(200 * 18.2) && site.ConstructionRemaining > 0; t++) { scene.Battle.Advance(1 / 18.2); var f = site.Frame - BitConverter.ToUInt16(site.Parameters, 0x48); if (seq.Count == 0 || seq[^1] != f + "/" + site.Record[0x19]) seq.Add(f + "/" + site.Record[0x19]); } GD.Print("BUILD " + site.Source.TemplateName + " frame/cond " + string.Join(" ", seq.Take(40))); } }
        { var seq = new List<string>(); for (int t = 0; t < 2800; t++) { scene.Battle.Advance(1 / 18.2); var c = scene.Battle.Corpses.FirstOrDefault(x => x[1] == 2); string f = c == null ? "-" : BitConverter.ToUInt16(c, 3).ToString(); if (seq.Count == 0 || seq[^1] != f) seq.Add(f); } GD.Print("DECAY " + string.Join(" ", seq)); }
        { var b = scene.Battle.Actors.First(x => x.Alive && x.Structure && x.Source.TemplateName == "Ферма");
          b.Record[0x19] = 3; typeof(Skirmish).GetMethod("Bury", System.Reflection.BindingFlags.NonPublic | System.Reflection.BindingFlags.Instance)!.Invoke(scene.Battle, [b]);
          scene.FocusWorld(b.Position); for (int i = 0; i < 3; i++) await ToSignal(GetTree(), SceneTree.SignalName.ProcessFrame); await ToSignal(RenderingServer.Singleton, RenderingServer.SignalName.FramePostDraw);
          GetViewport().GetTexture().GetImage().SavePng("res://build/shot-ruin.png"); GD.Print("RUINS " + scene.Battle.Ruins.Count); }
        { var e = new byte[0x22]; var hero = scene.Battle.Hero.Position; System.Buffers.Binary.BinaryPrimitives.WriteUInt32LittleEndian(e.AsSpan(7), (uint)hero.X + 64); System.Buffers.Binary.BinaryPrimitives.WriteUInt32LittleEndian(e.AsSpan(0xc), (uint)hero.Y);
          OriginalCatapultRules.CreateBigExplosion(e); e[0x17] = 12; System.Buffers.Binary.BinaryPrimitives.WriteUInt16LittleEndian(e.AsSpan(3), 0x8d); scene.Battle.Stones.Add(e); scene.Battle.Paused = true;
          scene.FocusWorld(hero); for (int i = 0; i < 2; i++) await ToSignal(GetTree(), SceneTree.SignalName.ProcessFrame); await ToSignal(RenderingServer.Singleton, RenderingServer.SignalName.FramePostDraw);
          GetViewport().GetTexture().GetImage().SavePng("res://build/shot-explosion.png"); }
        { var b = scene.Battle; var hero = b.Hero; int n = 0, ok = 0; Godot.Vector2I? any = null;
          for (int y = 0; y < b.Map.Height; y++) for (int x = 0; x < b.Map.Width; x++) { var c = new Godot.Vector2I(x, y); if (!b.Harvestable(c)) continue; n++; if (b.CanStand(hero, c)) { ok++; any ??= c; } }
          GD.Print($"TIMBER cells {n} standable by hero {ok} first {any}"); }
        var names = new[] { "Лесопилка", "Шахта", "Рабочий" };
        int k = 0;
        foreach (var name in names)
        {
            var a = scene.Battle.Actors.FirstOrDefault(x => x.Alive && x.Source.TemplateName == name && (name != "Рабочий" || x.Record[0x31] != 0)) ?? scene.Battle.Actors.First(x => x.Alive && x.Source.TemplateName == name);
            scene.FocusWorld(a.Position);
            for (int i = 0; i < 3; i++) await ToSignal(GetTree(), SceneTree.SignalName.ProcessFrame);
            await ToSignal(RenderingServer.Singleton, RenderingServer.SignalName.FramePostDraw);
            GetViewport().GetTexture().GetImage().SavePng($"res://build/shot-{k++}.png");
            GD.Print($"SHOT {name} cell {a.Cell} frame {a.Frame} tpl {a.Source.TemplateIndex} cargo {(a.Record.Length > 0x31 ? a.Record[0x31] : 0)}");
        }
        GetTree().Quit();
    }
}
public partial class TestRunner
{
    private async System.Threading.Tasks.Task HordeShot()
    {
        var scene = GD.Load<PackedScene>("res://scenes/skirmish.tscn").Instantiate<SkirmishMain>(); AddChild(scene);
        for (int i = 0; i < 5; i++) await ToSignal(GetTree(), SceneTree.SignalName.ProcessFrame);
        GetTree().Root.Size = new Vector2I(1280, 720);
        foreach (var c in scene.Battle.Camps) System.Buffers.Binary.BinaryPrimitives.WriteUInt32LittleEndian(c.AsSpan(0x23), 3);
        for (int t = 0; t < (int)(150 * 18.2); t++) scene.Battle.Advance(1 / 18.2);
        DirAccess.MakeDirRecursiveAbsolute(ProjectSettings.GlobalizePath("res://build"));
        var tent = scene.Battle.Actors.First(a => a.Team == 3 && a.Source.TemplateName == "Шатер");
        Array.Fill(scene.Battle.FogMap, (byte)0);
        scene.FocusWorld(tent.Position);
        for (int i = 0; i < 3; i++) await ToSignal(GetTree(), SceneTree.SignalName.ProcessFrame);
        await ToSignal(RenderingServer.Singleton, RenderingServer.SignalName.FramePostDraw);
        GetViewport().GetTexture().GetImage().SavePng("res://build/shot-horde.png");
        GD.Print($"HORDE tent {tent.Cell} units {scene.Battle.Actors.Count(a => a.Team == 3 && !a.Structure)}");
        GetTree().Quit();
    }
}
public partial class TestRunner
{
    private async System.Threading.Tasks.Task BridgeShot()
    {
        var scene = GD.Load<PackedScene>("res://scenes/skirmish.tscn").Instantiate<SkirmishMain>(); AddChild(scene);
        for (int i = 0; i < 5; i++) await ToSignal(GetTree(), SceneTree.SignalName.ProcessFrame);
        GetTree().Root.Size = new Vector2I(1280, 720);
        DirAccess.MakeDirRecursiveAbsolute(ProjectSettings.GlobalizePath("res://build"));
        var b = scene.Battle; var hero = b.Hero;
        Vector2I? h0 = null, h1 = null, v0 = null, v1 = null;
        for (int y = 2; y < b.Map.Height - 8 && (h0 == null || v0 == null); y++)
            for (int x = 2; x < b.Map.Width - 8; x++)
            {
                int run = 0; while (x + run < b.Map.Width && b.BridgeCellFree(new(x + run, y)) && !b.CanStand(hero, new(x + run, y))) run++;
                if (h0 == null && run >= 4 && run <= 7) { h0 = new(x, y); h1 = new(x + run - 1, y); }
                int vr = 0; while (y + vr < b.Map.Height && b.BridgeCellFree(new(x, y + vr)) && !b.CanStand(hero, new(x, y + vr))) vr++;
                if (v0 == null && vr >= 4 && vr <= 7) { v0 = new(x, y); v1 = new(x, y + vr - 1); }
            }
        BuildTestFactory(b);
        int ha = b.BuildBridge(h0!.Value, h1!.Value), va = b.BuildBridge(v0!.Value, v1!.Value);
        for (int t = 0; t < (int)(120 * 18.2); t++) b.Advance(1 / 18.2);
        GD.Print($"BRIDGE h {h0}-{h1} {ha} v {v0}-{v1} {va}");
        { var seg = b.Actors.First(x => x.Index02 == 7 && x.Cell.Y == h0!.Value.Y + 1 || x.Index02 == 7);
          System.Buffers.Binary.BinaryPrimitives.WriteUInt32LittleEndian(hero.Record.AsSpan(4), (uint)(seg.Position.X)); System.Buffers.Binary.BinaryPrimitives.WriteUInt32LittleEndian(hero.Record.AsSpan(8), (uint)(seg.Position.Y)); }
        Array.Fill(b.FogMap, (byte)0);
        foreach (var (name, at) in new[] { ("h", h0.Value), ("v", v0.Value) })
        {
            scene.FocusWorld(new Vector2(at.X * 32 + 100, at.Y * 32 + 100));
            for (int i = 0; i < 3; i++) await ToSignal(GetTree(), SceneTree.SignalName.ProcessFrame);
            await ToSignal(RenderingServer.Singleton, RenderingServer.SignalName.FramePostDraw);
            GetViewport().GetTexture().GetImage().SavePng($"res://build/shot-bridge-{name}.png");
        }
        { var f = b.Actors.First(Skirmish.IsFactory); scene.Selection.Clear(); scene.Selection.Add(f.Id); scene.FocusWorld(f.Position);
          for (int i = 0; i < 3; i++) await ToSignal(GetTree(), SceneTree.SignalName.ProcessFrame);
          await ToSignal(RenderingServer.Singleton, RenderingServer.SignalName.FramePostDraw);
          GetViewport().GetTexture().GetImage().SavePng("res://build/shot-factory.png"); }
        GD.Print("SHAPES " + string.Join(",", b.Actors.Where(a => a.Index02 == 7).Select(a => a.Record[0x22])));
        GetTree().Quit();
    }
}
public partial class TestRunner
{
    private async System.Threading.Tasks.Task CastleShot()
    {
        var scene = GD.Load<PackedScene>("res://scenes/skirmish.tscn").Instantiate<SkirmishMain>(); AddChild(scene);
        for (int i = 0; i < 5; i++) await ToSignal(GetTree(), SceneTree.SignalName.ProcessFrame);
        GetTree().Root.Size = new Vector2I(1280, 720);
        DirAccess.MakeDirRecursiveAbsolute(ProjectSettings.GlobalizePath("res://build"));
        scene.FocusWorld(scene.Battle.PlayerCastle.Position);
        for (int i = 0; i < 3; i++) await ToSignal(GetTree(), SceneTree.SignalName.ProcessFrame);
        await ToSignal(RenderingServer.Singleton, RenderingServer.SignalName.FramePostDraw);
        GetViewport().GetTexture().GetImage().SavePng("res://build/shot-castle.png");
        GetTree().Quit();
    }
}
public partial class TestRunner
{
    private async System.Threading.Tasks.Task DrawPerf()
    {
        var scene = GD.Load<PackedScene>("res://scenes/skirmish.tscn").Instantiate<SkirmishMain>(); AddChild(scene);
        for (int i = 0; i < 5; i++) await ToSignal(GetTree(), SceneTree.SignalName.ProcessFrame);
        GetTree().Root.Size = new Vector2I(1280, 720);
        scene.Battle.FrameBudgetMs = 0;
        for (int t = 0; t < (int)(1080 * 18.2); t++) scene.Battle.Advance(1 / 18.2);
        scene.Battle.FrameBudgetMs = 14;
        var b = scene.Battle;
        GD.Print($"DRAWPERF units {b.Actors.Count(a => a.Alive && !a.Structure)} actors {b.Actors.Count}");
        scene.FocusWorld(b.Hero.Position); Array.Fill(b.FogMap, (byte)0);
        scene.ProcessMs = scene.DrawMs = 0; scene.ProfiledFrames = 0;
        for (int i = 0; i < 400; i++) await ToSignal(GetTree(), SceneTree.SignalName.ProcessFrame);
        GD.Print($"DRAWPERF max {scene.ProcessMaxMs:0.0} ms, game seconds advanced {scene.Battle.Elapsed:0}");
        GD.Print($"DRAWPERF frames {scene.ProfiledFrames}: process {scene.ProcessMs / scene.ProfiledFrames:0.00} ms, draw {scene.DrawMs / scene.ProfiledFrames:0.00} ms");
        GetTree().Quit();
    }
}
public partial class TestRunner
{
    private async System.Threading.Tasks.Task TowerShot()
    {
        var scene = GD.Load<PackedScene>("res://scenes/skirmish.tscn").Instantiate<SkirmishMain>(); AddChild(scene);
        for (int i = 0; i < 5; i++) await ToSignal(GetTree(), SceneTree.SignalName.ProcessFrame);
        GetTree().Root.Size = new Vector2I(1280, 720);
        DirAccess.MakeDirRecursiveAbsolute(ProjectSettings.GlobalizePath("res://build"));
        var b = scene.Battle; b.GrantPeople(10); SkirmishActor? tower = null;
        for (int r = 4; r < 12 && tower == null; r++) for (int dy = -r; dy <= r && tower == null; dy++) for (int dx = -r; dx <= r && tower == null; dx++)
        { var cell = b.PlayerCastle.Cell + new Vector2I(dx, dy); if (Math.Max(Math.Abs(dx), Math.Abs(dy)) == r && b.ProbeIndex(13, cell).Status == ConstructionPlacementStatus.Clear) tower = b.BuildIndex(13, cell); }
        for (int t = 0; t < (int)(300 * 18.2) && tower!.ConstructionRemaining > 0; t++) b.Advance(1 / 18.2);
        Array.Fill(b.FogMap, (byte)0);
        scene.FocusWorld(tower!.Position);
        for (int i = 0; i < 3; i++) await ToSignal(GetTree(), SceneTree.SignalName.ProcessFrame);
        await ToSignal(RenderingServer.Singleton, RenderingServer.SignalName.FramePostDraw);
        GetViewport().GetTexture().GetImage().SavePng("res://build/shot-tower.png");
        GetTree().Quit();
    }
}
public partial class TestRunner
{
    private async System.Threading.Tasks.Task FenceShot()
    {
        var scene = GD.Load<PackedScene>("res://scenes/skirmish.tscn").Instantiate<SkirmishMain>(); AddChild(scene);
        for (int i = 0; i < 5; i++) await ToSignal(GetTree(), SceneTree.SignalName.ProcessFrame);
        GetTree().Root.Size = new Vector2I(1280, 720);
        DirAccess.MakeDirRecursiveAbsolute(ProjectSettings.GlobalizePath("res://build"));
        var b = scene.Battle; BuildTestFactory(b); b.LineIndex = 5; var hero = b.Hero; Vector2I? start = null;
        for (int r = 6; r < 16 && start == null; r++) for (int dx = -r; dx <= r && start == null; dx++)
        { var c = b.PlayerCastle.Cell + new Vector2I(dx, r); if (Enumerable.Range(0, 6).All(k => b.BridgeCellFree(c + new Vector2I(k, 0)) && b.CanStand(hero, c + new Vector2I(k, 0)))) start = c; }
        b.BuildBridge(start!.Value, start.Value + new Vector2I(5, 0)); b.BuildBridge(start.Value + new Vector2I(2, 1), start.Value + new Vector2I(2, 3)); b.BuildBridge(start.Value + new Vector2I(5, 1), start.Value + new Vector2I(5, 2));
        for (int t = 0; t < (int)(200 * 18.2); t++) b.Advance(1 / 18.2);
        Array.Fill(b.FogMap, (byte)0); scene.FocusWorld(new Vector2(start.Value.X * 32 + 96, start.Value.Y * 32 + 64));
        for (int i = 0; i < 3; i++) await ToSignal(GetTree(), SceneTree.SignalName.ProcessFrame);
        await ToSignal(RenderingServer.Singleton, RenderingServer.SignalName.FramePostDraw);
        GetViewport().GetTexture().GetImage().SavePng("res://build/shot-fence.png");
        GetTree().Quit();
    }
}
public partial class TestRunner
{
    private async System.Threading.Tasks.Task EffectsShot()
    {
        var scene = GD.Load<PackedScene>("res://scenes/skirmish.tscn").Instantiate<SkirmishMain>(); AddChild(scene);
        for (int i = 0; i < 5; i++) await ToSignal(GetTree(), SceneTree.SignalName.ProcessFrame);
        GetTree().Root.Size = new Vector2I(1280, 720);
        DirAccess.MakeDirRecursiveAbsolute(ProjectSettings.GlobalizePath("res://build"));
        var b = scene.Battle; var hero = b.Hero.Position;
        void Add(byte type, ushort frame, float dx)
        {
            var e = new byte[0x22]; e[0] = type; System.Buffers.Binary.BinaryPrimitives.WriteUInt16LittleEndian(e.AsSpan(3), frame); e[0x17] = 5; e[0x16] = 3;
            System.Buffers.Binary.BinaryPrimitives.WriteUInt32LittleEndian(e.AsSpan(7), (uint)(hero.X + dx)); System.Buffers.Binary.BinaryPrimitives.WriteUInt32LittleEndian(e.AsSpan(0xc), (uint)(hero.Y + 40));
            b.Stones.Add(e);
        }
        Add(0x13, 0xce, 60); Add(0x14, 0x104, 140); Add(0x15, 0x13a, 240); Add(0x1d, 0x226, 340); Add(0x11, 0x19, 420); Add(0x12, 0x49, 480);
        b.Paused = true; Array.Fill(b.FogMap, (byte)0); scene.FocusWorld(hero + new Vector2(200, 0));
        for (int i = 0; i < 3; i++) await ToSignal(GetTree(), SceneTree.SignalName.ProcessFrame);
        await ToSignal(RenderingServer.Singleton, RenderingServer.SignalName.FramePostDraw);
        GetViewport().GetTexture().GetImage().SavePng("res://build/shot-effects.png");
        GetTree().Quit();
    }
}
public partial class TestRunner
{
    private async System.Threading.Tasks.Task CollapseShot()
    {
        var scene = GD.Load<PackedScene>("res://scenes/skirmish.tscn").Instantiate<SkirmishMain>(); AddChild(scene);
        for (int i = 0; i < 5; i++) await ToSignal(GetTree(), SceneTree.SignalName.ProcessFrame);
        GetTree().Root.Size = new Vector2I(1280, 720);
        DirAccess.MakeDirRecursiveAbsolute(ProjectSettings.GlobalizePath("res://build"));
        var b = scene.Battle; BuildTestFactory(b); var f = b.Actors.First(Skirmish.IsFactory);
        Array.Fill(b.FogMap, (byte)0); scene.FocusWorld(f.Position);
        int full = f.Template.InitialCondition;
        // The staged destruction by condition (frames after the animation block), then the fall at death, then the ruin.
        foreach (var (name, share) in new[] { ("100", 1.0), ("70", .7), ("40", .4), ("15", .15) })
        {
            f.Record[0x19] = (byte)(full * share); for (int t = 0; t < 8; t++) b.Advance(1 / 18.2);
            b.Paused = true; for (int i = 0; i < 3; i++) await ToSignal(GetTree(), SceneTree.SignalName.ProcessFrame);
            await ToSignal(RenderingServer.Singleton, RenderingServer.SignalName.FramePostDraw);
            GetViewport().GetTexture().GetImage().SavePng($"res://build/shot-damage-{name}.png"); b.Paused = false;
            GD.Print($"DAMAGE {name}: cond {f.Record[0x19]} prev {f.Record[0x1a]} frame {f.Frame - f.Template.InitialFrame} dat45 {f.Parameters[0x45]} 46 {f.Parameters[0x46]} 4a {f.Parameters[0x4a]} 4b {f.Parameters[0x4b]} init {f.Template.InitialCondition} base {f.Template.InitialFrame}");
        }
        b.Demolish(f);
        for (int t = 0; t < 400; t++) b.Advance(1 / 18.2);
        b.Paused = true; for (int i = 0; i < 3; i++) await ToSignal(GetTree(), SceneTree.SignalName.ProcessFrame);
        await ToSignal(RenderingServer.Singleton, RenderingServer.SignalName.FramePostDraw);
        GetViewport().GetTexture().GetImage().SavePng("res://build/shot-ruin2.png");
        GD.Print("RUIN2 ruins " + b.Ruins.Count + " " + string.Join(";", b.Ruins.Select(r => r.Template + "/" + r.Frame + "/" + r.Left)) + " alive " + f.Alive);
        GetTree().Quit();
    }
}
public partial class TestRunner
{
    private async System.Threading.Tasks.Task ListShot()
    {
        var scene = GD.Load<PackedScene>("res://scenes/skirmish.tscn").Instantiate<SkirmishMain>(); AddChild(scene);
        for (int i = 0; i < 5; i++) await ToSignal(GetTree(), SceneTree.SignalName.ProcessFrame);
        GetTree().Root.Size = new Vector2I(1280, 720);
        DirAccess.MakeDirRecursiveAbsolute(ProjectSettings.GlobalizePath("res://build"));
        scene.SelectCastle(); scene.BuildMenuOpen = true;
        async System.Threading.Tasks.Task Shot(string name)
        {
            for (int i = 0; i < 60; i++) await ToSignal(GetTree(), SceneTree.SignalName.ProcessFrame);
            await ToSignal(RenderingServer.Singleton, RenderingServer.SignalName.FramePostDraw);
            GetViewport().GetTexture().GetImage().SavePng($"res://build/{name}.png");
        }
        await Shot("shot-list");
        for (int i = 0; i < 5; i++) scene.Battle.OrderUnit(scene.Battle.PlayerCastle, 10); await Shot("shot-queue");
        scene.OrderSlot(scene.Battle.PlayerCastle, scene.Hud.Commands()[4]); await Shot("shot-produce");   // the queue of the panel (64AD)
        scene.Battle.CancelRecruitment(); scene.BuildMenuOpen = true; scene.BeginBarracksPlacement(); await Shot("shot-placing");   // the list is away while the building is placed
        GetTree().Quit();
    }
}
public partial class TestRunner
{
    private async System.Threading.Tasks.Task MageShot()
    {
        var scene = GD.Load<PackedScene>("res://scenes/skirmish.tscn").Instantiate<SkirmishMain>(); AddChild(scene);
        for (int i = 0; i < 5; i++) await ToSignal(GetTree(), SceneTree.SignalName.ProcessFrame);
        GetTree().Root.Size = new Vector2I(1280, 720);
        DirAccess.MakeDirRecursiveAbsolute(ProjectSettings.GlobalizePath("res://build"));
        var b = scene.Battle; var rufin = b.SceneryObjects.First(Skirmish.IsMage);
        b.Attack([b.Hero.Id], rufin.Id); b.Attack([b.Hero.Id], rufin.Id);
        var near = rufin.Cell + new Vector2I(2, 0);
        System.Buffers.Binary.BinaryPrimitives.WriteUInt32LittleEndian(b.Hero.Record.AsSpan(4), (uint)(near.X * 32 + 16)); System.Buffers.Binary.BinaryPrimitives.WriteUInt32LittleEndian(b.Hero.Record.AsSpan(8), (uint)(near.Y * 32 + 16));
        for (int t = 0; t < 40; t++) { b.Advance(1 / 18.2); if (b.MageFlashes.FirstOrDefault() is { } flash && flash[0x17] <= 2) break; }
        scene.FocusWorld(rufin.Position);
        for (int i = 0; i < 3; i++) await ToSignal(GetTree(), SceneTree.SignalName.ProcessFrame);
        await ToSignal(RenderingServer.Singleton, RenderingServer.SignalName.FramePostDraw);
        GetViewport().GetTexture().GetImage().SavePng("res://build/shot-mage.png");
        GetTree().Quit();
    }
    private async System.Threading.Tasks.Task DialogShot()
    {
        var scene = GD.Load<PackedScene>("res://scenes/skirmish.tscn").Instantiate<SkirmishMain>(); AddChild(scene);
        for (int i = 0; i < 5; i++) await ToSignal(GetTree(), SceneTree.SignalName.ProcessFrame);
        GetTree().Root.Size = new Vector2I(1280, 720);
        DirAccess.MakeDirRecursiveAbsolute(ProjectSettings.GlobalizePath("res://build"));
        var b = scene.Battle; var rufin = b.SceneryObjects.First(Skirmish.IsMage);
        b.Diplomacy.Relations[6, 0] = 1; b.Diplomacy.Relations[0, 6] = 1; b.PickUp(b.Hero, 6);
        for (int t = 0; t < 120 && b.CurrentDialog() is not { Type: 34 }; t++) b.Advance(1 / 18.2);
        scene.FocusWorld(rufin.Position);
        async System.Threading.Tasks.Task Shot(string name, int frames)
        {
            for (int i = 0; i < frames; i++) await ToSignal(GetTree(), SceneTree.SignalName.ProcessFrame);
            await ToSignal(RenderingServer.Singleton, RenderingServer.SignalName.FramePostDraw); GetViewport().GetTexture().GetImage().SavePng($"res://build/shot-dialog{name}.png");
        }
        async System.Threading.Tasks.Task ClickAt(int x, int y)
        {
            foreach (uint buttons in new uint[] { 0, 1, 0 }) { scene.MessageMouse = (buttons, x, y); for (int i = 0; i < 12; i++) await ToSignal(GetTree(), SceneTree.SignalName.ProcessFrame); }
        }
        await Shot("", 90);
        await ClickAt(500, 455); await Shot("-peoples", 30);
        var first = scene.Messages!.Widgets().First(w => (w[0] & 0x3f) == 5 && w[1] == 1);
        await ClickAt(first[4] + 256 * first[5] + 30, first[8] + 30); await Shot("-messages", 30);
        first = scene.Messages!.Widgets().First(w => (w[0] & 0x3f) == 5 && w[1] == 2);
        await ClickAt(first[4] + 256 * first[5] + 30, first[8] + 30); await Shot("-ours", 30);
        GetTree().Quit();
    }
    private async System.Threading.Tasks.Task InventoryShot()
    {
        var scene = GD.Load<PackedScene>("res://scenes/skirmish.tscn").Instantiate<SkirmishMain>(); AddChild(scene);
        for (int i = 0; i < 5; i++) await ToSignal(GetTree(), SceneTree.SignalName.ProcessFrame);
        GetTree().Root.Size = new Vector2I(1280, 720);
        DirAccess.MakeDirRecursiveAbsolute(ProjectSettings.GlobalizePath("res://build"));
        var b = scene.Battle; foreach (byte item in new byte[] { 6, 12, 14, 7, 10, 20, 19, 31, 35, 4 }) b.PickUp(b.Hero, item);
        // the pickup opened the window (12491 -> 5593); the rows slide in by the speed +1B on the passes of the timer
        Check(scene.InventoryWindow is { State: 0xb }, "A pickup by the player opens the inventory window (5593)");
        for (int i = 0; i < 40; i++) await ToSignal(GetTree(), SceneTree.SignalName.ProcessFrame);
        await ToSignal(RenderingServer.Singleton, RenderingServer.SignalName.FramePostDraw);
        GetViewport().GetTexture().GetImage().SavePng("res://build/shot-inventory.png");
        GetTree().Quit();
    }
    private async System.Threading.Tasks.Task LabShot()
    {
        var scene = GD.Load<PackedScene>("res://scenes/skirmish.tscn").Instantiate<SkirmishMain>(); AddChild(scene);
        for (int i = 0; i < 5; i++) await ToSignal(GetTree(), SceneTree.SignalName.ProcessFrame);
        GetTree().Root.Size = new Vector2I(1280, 720);
        DirAccess.MakeDirRecursiveAbsolute(ProjectSettings.GlobalizePath("res://build"));
        var b = scene.Battle; b.GrantPeople(30);
        SkirmishActor? Build(int index, params Vector2I[] offsets)
        {
            foreach (var o in offsets) if (b.BuildIndex(index, b.PlayerCastle.Cell + o) is { } x) { for (int t = 0; t < (int)(300 * 18.2) && x.ConstructionRemaining > 0; t++) b.Advance(1 / 18.2); return x; }
            return null;
        }
        Build(3, new(8, 8), new(-8, 8)); Build(4, new(-8, -8), new(0, -9)); Build(15, new(0, 10), new(10, 0), new(-10, 0));
        var lab = Build(12, new(12, 12), new(-12, 12), new(12, -12), new(-12, -12), new(0, 13));
        Array.Fill(b.FogMap, (byte)0); scene.Selection.Clear(); scene.Selection.Add(lab!.Id); scene.FocusWorld(lab.Position);
        b.StartResearch(lab, b.ResearchRows()[0]);
        for (int i = 0; i < 3; i++) await ToSignal(GetTree(), SceneTree.SignalName.ProcessFrame);
        await ToSignal(RenderingServer.Singleton, RenderingServer.SignalName.FramePostDraw);
        GetViewport().GetTexture().GetImage().SavePng("res://build/shot-lab.png");
        scene.OpenLabDialog(lab);   // «Вход»: the screen of the block 0B59 over the map window (its +22/+23 from the init of the script k 29)
        for (int i = 0; i < 6; i++) await ToSignal(GetTree(), SceneTree.SignalName.ProcessFrame);
        await ToSignal(RenderingServer.Singleton, RenderingServer.SignalName.FramePostDraw);
        GetViewport().GetTexture().GetImage().SavePng("res://build/shot-lab-screen.png");
        GetTree().Quit();
    }
    /// <summary>The group panel (59DE / 608E): every unit of the player selected, the rows slid in at the right edge of the map window.</summary>
    private async System.Threading.Tasks.Task GroupShot()
    {
        var scene = GD.Load<PackedScene>("res://scenes/skirmish.tscn").Instantiate<SkirmishMain>(); AddChild(scene);
        for (int i = 0; i < 5; i++) await ToSignal(GetTree(), SceneTree.SignalName.ProcessFrame);
        GetTree().Root.Size = new Vector2I(1280, 720);
        DirAccess.MakeDirRecursiveAbsolute(ProjectSettings.GlobalizePath("res://build"));
        scene.Selection.Clear();
        foreach (var a in scene.Battle.Actors.Where(a => a.Team == 0 && a.Alive && !a.Structure)) scene.Selection.Add(a.Id);
        scene.RunClock(1.5);
        if (scene.GroupPanel is { } panel && OriginalGroupPanel.Visible(panel.Rows[0]) is { } row)
        {   // the pointer over the first row (no mouse in a headless shot): 608E marks the record 2A0, 5CD9 shows the name under the map
            scene.SetProcess(false); scene.SetPhysicsProcess(false);   // the live clock would poll the real pointer again
            var group = scene.Battle.Actors.Where(a => scene.Selection.Contains(a.Id)).Select(a => new OriginalGroupPanel.Member(a.Id, a.Record)).ToList();
            for (int i = 0; i < 3; i++) panel.Pass(group, 1, 0, (ushort)(row.X + 10), (ushort)(row.Y + 10));
            scene.Hud.QueueRedraw();
        }
        for (int i = 0; i < 4; i++) await ToSignal(GetTree(), SceneTree.SignalName.ProcessFrame);
        await ToSignal(RenderingServer.Singleton, RenderingServer.SignalName.FramePostDraw);
        GetViewport().GetTexture().GetImage().SavePng("res://build/shot-group.png");
        GD.Print($"Group shot: shown {scene.GroupPanel?.Shown}, {scene.Selection.Count} selected, {scene.GroupPanel?.Rows.Count ?? 0} rows, x {string.Join(",", scene.GroupPanel?.Rows.Select(r => BitConverter.ToInt32(r, 4)) ?? [])} shift {scene.Hud.Shift} width {scene.Hud.Width}");
        GetTree().Quit();
    }
}
public partial class TestRunner
{
    private async System.Threading.Tasks.Task BirdShot()
    {
        var scene = GD.Load<PackedScene>("res://scenes/skirmish.tscn").Instantiate<SkirmishMain>(); AddChild(scene);
        for (int i = 0; i < 5; i++) await ToSignal(GetTree(), SceneTree.SignalName.ProcessFrame);
        GetTree().Root.Size = new Vector2I(1280, 720);
        DirAccess.MakeDirRecursiveAbsolute(ProjectSettings.GlobalizePath("res://build"));
        var b = scene.Battle; b.FrameBudgetMs = 0;
        for (int t = 0; t < (int)(500 * 18.2); t++) b.Advance(1 / 18.2);
        var pos = b.Birds.First(x => x.Alive).Position;
        Array.Fill(b.FogMap, (byte)0); scene.FocusWorld(pos + new Vector2(0, 120)); b.Paused = true;
        for (int i = 0; i < 3; i++) await ToSignal(GetTree(), SceneTree.SignalName.ProcessFrame);
        await ToSignal(RenderingServer.Singleton, RenderingServer.SignalName.FramePostDraw);
        GetViewport().GetTexture().GetImage().SavePng("res://build/shot-birds.png");
        GD.Print("BIRDS " + b.Birds.Count(x => x.Alive));
        GetTree().Quit();
    }
}
public partial class TestRunner
{
    private async System.Threading.Tasks.Task SceneryShot()
    {
        var scene = GD.Load<PackedScene>("res://scenes/skirmish.tscn").Instantiate<SkirmishMain>(); AddChild(scene);
        for (int i = 0; i < 5; i++) await ToSignal(GetTree(), SceneTree.SignalName.ProcessFrame);
        GetTree().Root.Size = new Vector2I(1280, 720);
        DirAccess.MakeDirRecursiveAbsolute(ProjectSettings.GlobalizePath("res://build"));
        var b = scene.Battle; var rufin = b.SceneryObjects.First(a => a.Source.TemplateName == "Руфин");
        Array.Fill(b.FogMap, (byte)0); scene.FocusWorld(rufin.Position + new Vector2(0, 100)); b.Paused = true;
        for (int i = 0; i < 3; i++) await ToSignal(GetTree(), SceneTree.SignalName.ProcessFrame);
        await ToSignal(RenderingServer.Singleton, RenderingServer.SignalName.FramePostDraw);
        GetViewport().GetTexture().GetImage().SavePng("res://build/shot-scenery.png");
        GetTree().Quit();
    }
}
public partial class TestRunner
{
    private async System.Threading.Tasks.Task RockShot()
    {
        var scene = GD.Load<PackedScene>("res://scenes/skirmish.tscn").Instantiate<SkirmishMain>(); AddChild(scene);
        for (int i = 0; i < 5; i++) await ToSignal(GetTree(), SceneTree.SignalName.ProcessFrame);
        GetTree().Root.Size = new Vector2I(1280, 720);
        DirAccess.MakeDirRecursiveAbsolute(ProjectSettings.GlobalizePath("res://build"));
        var b = scene.Battle; b.FrameBudgetMs = 0; var fall = b.Rockfalls[0]; var hero = b.Hero;
        var at = new Vector2I((int)(BitConverter.ToUInt32(fall, 4) >> 5), (int)(BitConverter.ToUInt32(fall, 8) >> 5) + 2);
        System.Buffers.Binary.BinaryPrimitives.WriteUInt32LittleEndian(hero.Record.AsSpan(4), (uint)(at.X * 32 + 16)); System.Buffers.Binary.BinaryPrimitives.WriteUInt32LittleEndian(hero.Record.AsSpan(8), (uint)(at.Y * 32 + 16));
        Array.Fill(b.FogMap, (byte)0);
        for (int t = 0; t < 400 && !(b.Rocks.Count > 1); t++) b.Advance(1 / 18.2);
        b.Paused = true; scene.FocusWorld(hero.Position + new Vector2(0, 40));
        for (int i = 0; i < 3; i++) await ToSignal(GetTree(), SceneTree.SignalName.ProcessFrame);
        await ToSignal(RenderingServer.Singleton, RenderingServer.SignalName.FramePostDraw);
        GetViewport().GetTexture().GetImage().SavePng("res://build/shot-rockfall.png");
        GetTree().Quit();
    }
}
public partial class TestRunner
{
    /// <summary>The flag of a finished barracks (C55, ARMY__02 type 1Ch drawn by SkirmishMain.DrawFlag): build/shot-flag.png.</summary>
    private async System.Threading.Tasks.Task FlagShot()
    {
        var scene = GD.Load<PackedScene>("res://scenes/skirmish.tscn").Instantiate<SkirmishMain>(); AddChild(scene);
        for (int i = 0; i < 5; i++) await ToSignal(GetTree(), SceneTree.SignalName.ProcessFrame);
        GetTree().Root.Size = new Vector2I(1280, 720);
        DirAccess.MakeDirRecursiveAbsolute(ProjectSettings.GlobalizePath("res://build"));
        var b = scene.Battle; b.GrantPeople(30); SkirmishActor? barracks = null;
        foreach (var o in new Vector2I[] { new(8, 8), new(-8, 8), new(8, -8) })
            if (b.BuildIndex(3, b.PlayerCastle.Cell + o) is { } built) { barracks = built; break; }
        for (int t = 0; t < (int)(300 * 18.2) && barracks!.ConstructionRemaining > 0; t++) b.Advance(1 / 18.2);
        for (int t = 0; t < 10; t++) b.Advance(1 / 18.2);
        Array.Fill(b.FogMap, (byte)0);
        GD.Print($"FLAGS {b.PoolEffects(2, 0x1c)?.Count ?? 0} + {b.PoolEffects(1, 0x1d)?.Count ?? 0}");
        scene.FocusWorld(barracks!.Position);
        for (int i = 0; i < 3; i++) await ToSignal(GetTree(), SceneTree.SignalName.ProcessFrame);
        await ToSignal(RenderingServer.Singleton, RenderingServer.SignalName.FramePostDraw);
        GetViewport().GetTexture().GetImage().SavePng("res://build/shot-flag.png");
        GetTree().Quit();
    }
}
