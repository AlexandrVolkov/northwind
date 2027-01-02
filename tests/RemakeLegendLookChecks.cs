using System.Linq;
using Godot;
using Northwind;
using Northwind.Remake;

/// <summary>31.12 (<c>remake-legend-look</c>): the legends are drawn by their own models (remake/LegendModels.cs), every other unit by its own frames.
/// With a display it leaves build/legend-look-*.png: each legend beside a knight and a ballista.</summary>
public partial class TestRunner
{
    private async System.Threading.Tasks.Task RemakeLegendLookChecks()
    {
        async System.Threading.Tasks.Task Frames(int count = 2) { for (int n = 0; n < count; n++) await ToSignal(GetTree(), SceneTree.SignalName.ProcessFrame); }
        var before = (GameSession.Slot, GameSession.HeroName, GameSession.HeroRecord, GameSession.TestMode, GameSession.Survival, GameSession.NewGame, GameSession.StartMap, GameSession.LoadPath, MapAssets.Current);
        bool kept = RemakeSettings.Keep; RemakeSettings.Keep = false; bool drawn = DisplayServer.GetName() != "headless"; if (drawn) GetWindow().Size = new(1280, 960);
        await Frames(); var director = RemakeDirector.Install(GetTree()); SkirmishMain? game = null;
        string campaign = System.IO.Path.Combine(System.IO.Path.GetTempPath(), $"northwind-legend-look-{System.Guid.NewGuid():N}.sav");
        try
        {
            (GameSession.Slot, GameSession.HeroName, GameSession.HeroRecord, GameSession.TestMode, GameSession.Survival, GameSession.NewGame, GameSession.StartMap, GameSession.LoadPath) = (9969, "Олег", 0, false, false, true, 1, null);
            game = GD.Load<PackedScene>("res://scenes/skirmish.tscn").Instantiate<SkirmishMain>(); game.CampaignSavePath = campaign; AddChild(game); await Frames(3);
            var b = game.Battle; b.AiEnabled = false; b.Paused = true; game.ShowFog = false; b.SetCheats(SkirmishCheats.OpenMap);
            Check(b.Legends && b.LocalLegends.Count == 3, "Three legends on map 1");
            foreach (var site in b.LocalLegends)
            {
                var actor = site.Actor!; var picture = game.PictureOf(actor);
                Check(SkirmishMain.LookOf?.Invoke(b, actor) is (LegendModels.File, _) && picture?.Frame.TemplateFile == LegendModels.File, $"{site.Name} is drawn by its own model ({picture?.Frame.TemplateFile} {picture?.Frame.TemplateIndex}:{actor.Frame})");
                var knight = b.SpawnForTest(18, actor.Cell + new Vector2I(-3, 1), 0); var ballista = b.SpawnForTest(26, actor.Cell + new Vector2I(4, 1), 0);
                Check(game.PictureOf(knight)?.Frame.TemplateFile == "ARMY__02.DAT" && SkirmishMain.LookOf?.Invoke(b, knight) == null, "a knight beside it keeps his own frames");
                if (!drawn) continue;
                game.Camera.Zoom = Vector2.One * game.HudScale * 1.3f; Input.WarpMouse(new Vector2(5, 5)); game.FocusWorld(actor.Position); await Frames(4); await RemakeShot($"legend-look-{site.Key}");
            }
            // the Leshy over the trees of his own forest: drawn, found by the pointer, with a bar and without an outline; the others and the rules of sight as before
            var shades = game.GetChildren().OfType<RemakeOverlay>().Single().Shades; int me = b.Rules.PlayerSlot; var leshy = b.LocalLegends.Single(s => s.Key == "leshy").Actor!; var polevik = b.LocalLegends.Single(s => s.Key == "polevik").Actor!; var den = polevik.Position;
            game.FocusWorld(leshy.Position); await Frames();
            Check(b.UnderTrees(leshy) && !b.HiddenFrom(leshy, me) && (leshy.VisibleTo & 1 << me) != 0, "The Leshy stands among the trees, and the forest does not hide him (01.01.2027)");
            Check(game.OverTrees(leshy) && !game.HiddenFromPlayer(leshy) && game.Pick(leshy.Position) == leshy && !shades.Hidden().Contains(leshy), "The player sees him over the trees, the pointer finds him");
            byte seen = leshy.Record[0x20]; leshy.Record[0x20] = (byte)(seen & ~(1 << me)); Check(!game.OverTrees(leshy) && game.HiddenFromPlayer(leshy) && game.Pick(leshy.Position) == null, "Without the bit of the player he stays unseen"); leshy.Record[0x20] = seen;
            Vector2 home = leshy.Position; void Stand(SkirmishActor actor, Vector2 at) { System.BitConverter.TryWriteBytes(actor.Record.AsSpan(4), (uint)at.X); System.BitConverter.TryWriteBytes(actor.Record.AsSpan(8), (uint)at.Y); }
            Stand(leshy, den); Stand(polevik, home); byte pseen = polevik.Record[0x20]; polevik.Record[0x20] = seen; Check(b.UnderTrees(polevik) && game.OverTrees(polevik) && !game.HiddenFromPlayer(polevik), "Another legend in the same place is seen over the trees as well (01.01.2027: «все будут видны в лесу как леший»)"); polevik.Record[0x20] = pseen; Stand(polevik, den); Stand(leshy, home);
            var look = SkirmishMain.OverTreesOf; SkirmishMain.OverTreesOf = null; Check(!game.OverTrees(leshy), "In the port nobody is drawn over the trees"); SkirmishMain.OverTreesOf = look;
            if (drawn) { leshy.Health = leshy.MaxHealth / 2; game.SelectOne(leshy.Id); game.FocusWorld(home); await Frames(4); await RemakeShot("legend-forest-leshy"); leshy.Health = leshy.MaxHealth; game.SelectOne(b.Hero.Id); }
            var atlas = GameData.Read<BattleFramesData>("res://assets/imported/battle_frames.json").Frames;
            // the portraits, and every frame of the plan with a picture in its sheet
            foreach (var site in b.LocalLegends) Check(LegendModels.Portrait(site.Actor!)?.GetSize() == new Vector2(640, 400), $"{site.Name} has a portrait of its model");
            using (var plan = GameData.Read<System.Text.Json.JsonDocument>("res://data/remake_legend_models.json"))
                foreach (var model in plan.RootElement.GetProperty("legends").EnumerateArray().Concat(plan.RootElement.GetProperty("falls").EnumerateArray()))
                {
                    int key = model.GetProperty("key").GetInt32(); using var sheet = GameData.Read<System.Text.Json.JsonDocument>($"{LegendModels.Folder}LEGENDS_DAT_{key}.json"); var cells = sheet.RootElement.GetProperty("frames");
                    var wanted = new[] { "frames", "remains" }.Where(n => model.TryGetProperty(n, out _)).SelectMany(n => model.GetProperty(n).EnumerateArray().Select(f => f[0].GetInt32())).ToArray();
                    Check(wanted.All(f => cells.TryGetProperty(f.ToString(), out _)), $"The sheet {key} has all its {wanted.Length} frames");
                }
            // the real deaths: every picture of the fall and of the corpse is that of the model
            // side by side on open ground (the Leshy's own square is all forest, where nobody is drawn), each chosen in his turn for the portrait of the panel
            void Put(SkirmishActor actor, Vector2 at) { System.BitConverter.TryWriteBytes(actor.Record.AsSpan(4), (uint)at.X); System.BitConverter.TryWriteBytes(actor.Record.AsSpan(8), (uint)at.Y); }
            var homes = b.LocalLegends.Select(s => s.Actor!.Position).ToArray(); var meadow = b.LocalLegends[0].Actor!.Position; foreach (var other in b.Actors.Where(a => a.LegendName == null && a.Position.DistanceTo(meadow) < 400).ToArray()) Put(other, other.Position + new Vector2(3000, 0));
            if (drawn)
            {
                var units = new[] { b.SpawnForTest(18, b.LocalLegends[0].Actor!.Cell + new Vector2I(2, 3), 0), b.SpawnForTest(26, b.LocalLegends[0].Actor!.Cell + new Vector2I(4, 3), 0) }; Put(units[0], meadow + new Vector2(-40, 90)); Put(units[1], meadow + new Vector2(150, 95));
                for (int k = 0; k < 3; k++) Put(b.LocalLegends[k].Actor!, meadow + new Vector2(-50 + 115 * k, 0));
                foreach (var site in b.LocalLegends)
                {
                    for (int d = 0; d < 8; d += 3)
                    {   // three headings of the walk with each choice
                        foreach (var each in b.LocalLegends) { int first = System.BitConverter.ToUInt16(each.Actor!.Parameters, 0x48); System.BitConverter.TryWriteBytes(each.Actor.Record.AsSpan(1), (ushort)(first + (d + 3) % 8 * 11 + 3 + d)); }
                        if (d > 0 && site != b.LocalLegends[0]) continue;
                        game.SelectOne(site.Actor!.Id); game.FocusWorld(meadow + new Vector2(60, 40)); await Frames(4); await RemakeShot($"legend-meadow-{site.Key}-{d}");
                    }
                }
                for (int k = 0; k < 3; k++) Put(b.LocalLegends[k].Actor!, homes[k]); foreach (var u in units) Put(u, u.Position + new Vector2(3000, 0));
            }
            game.SetProcess(false); b.Paused = false; b.FrameBudgetMs = b.SearchTimeLimitMs = 0; QuietLegendNeighbours(b); HordeSteps(b, 3);
            var striker = b.SpawnForTest(18, leshy.Cell + new Vector2I(0, 2), 0); int whole = leshy.Health; bool taken = b.Attack([striker.Id], leshy.Id), inside = b.UnderTrees(leshy); int beats = 0;
            var lair = b.LocalLegends.First(q => ReferenceEquals(q.Actor, leshy)); lair.LastAttacker = 0; for (; beats < 600 && lair.LastAttacker != striker.Id && striker.Alive; beats++) { HordeSteps(b, 1); if (beats % 100 == 0) GD.Print($"DBG {beats}: leshy {leshy.Cell} goal {leshy.Goal} striker {striker.Cell} target {striker.Target:X} r14 {striker.Record[0x14]:x2}"); if (striker.Alive) striker.Health = striker.MaxHealth; leshy.Target = 0; }
            Check(taken && inside && lair.LastAttacker == striker.Id, $"By the order of the player a knight strikes the Leshy in the forest (taken {taken}, struck after {beats} updates; a lone knight's blows are healed at once, as the leader's)"); leshy.Health = leshy.MaxHealth; Put(striker, striker.Position + new Vector2(-1500, 0));
            foreach (var site in b.LocalLegends)
            {
                var actor = site.Actor!; for (int hits = 0; actor.Alive && hits < 1000; hits++) LegendControlledHit(b, b.Hero, actor);
                Put(actor, meadow);   // struck down, not yet fallen: under the trees nobody is drawn and no corpse stays (A4DF, the class 1)
                var shown = new System.Collections.Generic.HashSet<(int, int)>(); int falling = 0, shots = 0;
                for (int n = 0; n < 700 && (n < 10 || actor.Dying); n++)
                {
                    HordeSteps(b, 1); if (!actor.Dying) continue;
                    var picture = game.PictureOf(actor); if (actor.Record[0x19] < 0xf0) continue; falling++;
                    if (picture?.Frame.TemplateFile != LegendModels.File || picture?.Frame.Frame != actor.Frame) { Check(false, $"{site.Name} dying: frame {actor.Frame} of its own model, not {picture?.Frame.TemplateFile} {picture?.Frame.Frame}"); break; }
                    shown.Add((picture.Value.Frame.TemplateIndex, actor.Frame));
                    if (drawn && shots < 3 && falling is 6 or 16 or 40) { game.FocusWorld(actor.Position); game.QueueRedraw(); await Frames(3); await RemakeShot($"legend-fall-{site.Key}-{++shots}"); }
                }
                GD.Print($"LEGEND_LOOK {site.Key}: {falling} updates of the fall, {shown.Count} frames"); Check(shown.Count >= 7 && !actor.Dying, $"{site.Name} falls in the frames of its model ({shown.Count})");
                var corpse = b.Corpses.FirstOrDefault(r => r[2] == Skirmish.LegendOwner && r[0] == OriginalCorpseRules.Corpse);
                if (site.File == "ARMY__05.DAT") { Check(LegendModels.Frames(atlas).Any(), "The Leshy leaves no corpse: his fall lasts till he is gone"); continue; }
                Check(corpse != null && SkirmishMain.CorpseLookOf?.Invoke(b, corpse) is (LegendModels.File, _), $"{site.Name} leaves a corpse of its own model");
                var stages = Enumerable.Range(0, 4).Select(_ => { int frame = System.BitConverter.ToUInt16(corpse!, 3); for (int n = 0; n < 0x258; n++) OriginalCorpseRules.Step(corpse, corpse[1] == 1 ? OriginalCorpseRules.HordeFrames : OriginalCorpseRules.Frames); return frame; }).ToArray();
                var known = LegendModels.Frames(atlas).Where(f => f.TemplateIndex == b.LocalLegends.ToList().IndexOf(site)).Select(f => f.Frame).ToHashSet(); Check(stages.All(known.Contains), $"{site.Name}: the stages of the decay {string.Join(" ", stages)} have pictures");
            }
            var bear = b.SpawnForTest(3, new(100, 100), 7, "ARMY__05.DAT"); Check(SkirmishMain.LookOf?.Invoke(b, bear) == null, "An ordinary bear is no legend");
        }
        finally
        {
            game?.QueueFree(); director.QueueFree(); await Frames(2); RemakeSettings.Keep = kept; System.IO.File.Delete(campaign);
            (GameSession.Slot, GameSession.HeroName, GameSession.HeroRecord, GameSession.TestMode, GameSession.Survival, GameSession.NewGame, GameSession.StartMap, GameSession.LoadPath, MapAssets.Current) = before;
        }
    }
}
