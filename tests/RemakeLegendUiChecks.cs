using Godot;
using Northwind;
using Northwind.Remake;
using System.Buffers.Binary;

public partial class TestRunner
{
    private async System.Threading.Tasks.Task RemakeLegendUiChecks()
    {
        async System.Threading.Tasks.Task Frames(int count = 2) { for (int n = 0; n < count; n++) await ToSignal(GetTree(), SceneTree.SignalName.ProcessFrame); }
        var before = (GameSession.Slot, GameSession.HeroName, GameSession.HeroRecord, GameSession.TestMode, GameSession.Survival, GameSession.NewGame, GameSession.StartMap, GameSession.LoadPath, MapAssets.Current);
        bool kept = RemakeSettings.Keep; RemakeSettings.Keep = false;
        int slot = 9970; while (new[] { "game", "campaign", "auto" }.Any(k => System.IO.File.Exists(SkirmishMain.SlotFile(k, slot)))) slot++;
        await Frames(); // Leave TestRunner._Ready before adding a sibling to the root.
        var director = RemakeDirector.Install(GetTree()); SkirmishMain? game = null;
        string campaign = System.IO.Path.Combine(System.IO.Path.GetTempPath(), $"northwind-c167-ui-{Guid.NewGuid():N}.sav");
        try
        {
            (GameSession.Slot, GameSession.HeroName, GameSession.HeroRecord, GameSession.TestMode, GameSession.Survival, GameSession.NewGame, GameSession.StartMap, GameSession.LoadPath) = (slot, "Олег", 0, false, false, true, 1, null);
            game = GD.Load<PackedScene>("res://scenes/skirmish.tscn").Instantiate<SkirmishMain>();
            game.ProcessMode = ProcessModeEnum.Disabled; game.CampaignSavePath = campaign; AddChild(game); await Frames(3);
            var overlay = game.GetChildren().OfType<RemakeOverlay>().Single(); overlay.SetProcess(false);
            var b = game.Battle; b.AiEnabled = false; b.Recording = true; game.ShowFog = false;
            Check(b.Map.MapNumber == 1 && b.Legends, "C167 UI fixture starts a genuine map 1 with automatic campaign activation");
            Check(b.TryTakeLegends() && b.TryTakeLegends() && b.Journal.Count(e => e.Op == "Legends") == 1, "Soft activation succeeds once and is idempotent");
            var masks = b.Diplomacy.Hostile.ToArray(); game.SelectOne(b.Hero.Id);
            var ordinary = b.SpawnForTest(3, new(100, 100), 7, "ARMY__05.DAT");
            Check(!game.DrawnObjects.Contains(ordinary) && b.At(ordinary.Position) != ordinary, "Ordinary bear drawing/picking remains unchanged with the legend rule active");
            foreach (var site in b.LocalLegends)
            {
                var actor = site.Actor!; actor.Record[0x20] = 255;
                // The original forest rule stays in force: an actual scout tower supplies sight.
                var scout = b.SpawnForTest(13, site.Home + new Vector2I(0, 4), 0); scout.TowerKind = TowerKind.Scout;
                Check(b.Scouted(actor.Cell, b.Rules.PlayerSlot), $"{site.Key}: controlled native scout coverage");
                Check(game.DrawnObjects.Contains(actor) && game.PictureOf(actor) != null, $"{site.Key}: drawing={game.DrawnObjects.Contains(actor)}, frame={actor.Frame}, picture={game.PictureOf(actor) != null}; actual drawing list and atlas resolve the legend");
                foreach (var (hp, palette) in new[] { (300, 0xb0), (151, 0xb0), (150, 0x31), (76, 0x31), (75, 0xfe), (1, 0xfe) })
                { actor.Health = hp; Check(game.ForestHealthPalette(actor) == palette, $"{site.Key}: the visible forest contour uses {hp}/300, not the saturated byte"); }
                actor.Health = 300;
                Check(game.Pick(actor.Position) == actor, $"{site.Key}: native picking includes the visible named animal");
                Check(b.At(actor.Position) == actor && b.AtEveryObject(actor.Position) == actor, $"{site.Key}: C167 indexed and reference picking both include the named animal");
                Check((b.PlayerObjectClass(actor) & 3) == 3 && b.Attackable(actor), $"{site.Key}: hostile local object class, no peace prompt");
                Check(overlay.RightClick(actor) == ("Атаковать местную легенду", false), "One attack action without a national declaration");
                Check(overlay.SignAt(actor.Position) == OriginalOrderCursor.TargetEnemy, "The hover cursor offers the actual enemy strike family");
                overlay.Panel.TipAt = actor.Position;
                var lines = overlay.Panel.TipLines().Select(l => l.Text).ToArray();
                Check(lines.Contains(site.Name) && lines.Contains(Skirmish.LocalLegendStatus) && lines.Contains("Здоровье 300 из 300") && lines.Any(l => l.StartsWith("Удар 150 ")) && string.Join(" ", lines).Contains(site.Story), $"{site.Key}: own name, neutral status, full HP and story in the real tooltip");
                Check(b.Attack([b.Hero.Id], actor.Id) && masks.SequenceEqual(b.Diplomacy.Hostile), "The first real attack order succeeds without changing national war masks");
                game.SelectOne(actor.Id); game.FocusWorld(actor.Position); overlay.Panel.TipAt = null;
                game.QueueRedraw(); overlay.Panel.QueueRedraw(); overlay.QueueRedraw();
                if (DisplayServer.GetName() != "headless") { await RemakeShot($"remake-legend-{site.Key}"); overlay.Panel.TipAt = actor.Position; overlay.Panel.QueueRedraw(); await RemakeShot($"remake-legend-{site.Key}-tip"); overlay.Panel.TipAt = null; }
                game.SelectOne(b.Hero.Id);
            }
            var ordinaryHealth = ordinary.Health;
            for (int hp = 0; hp < 128; hp++)
            {
                ordinary.Health = hp; int full = ordinary.Parameters[0x45];
                Check(game.ForestHealthPalette(ordinary) == (hp > full / 2 ? 0xb0 : hp > full / 4 ? 0x31 : 0xfe), "Every ordinary byte-health contour keeps the original threshold result");
            }
            ordinary.Health = ordinaryHealth;
            var bear = b.LocalLegends.Single(s => s.Key == "leshy").Actor!;
            var atlas = GameData.Read<BattleFramesData>("res://assets/imported/battle_frames.json").Frames;
            var aliases = LegendPictures.Frames(atlas).Where(f => f.TemplateFile == "ARMY__05.DAT" && f.TemplateIndex == 3).ToArray();
            Check(aliases.Length == 144 && aliases.All(f => f.Width == 62 && f.Height == 62 && atlas.Any(a => a.TemplateFile == "ARMY__01.DAT" && a.TemplateIndex == 5 && a.X == f.X && a.Y == f.Y && a.Page == f.Page)), "All 144 visual aliases use actual warrior atlas regions, never the bear text label");
            var native = bear.Record.ToArray();
            foreach (var alias in aliases)
            {
                BinaryPrimitives.WriteUInt16LittleEndian(bear.Record.AsSpan(1), (ushort)alias.Frame);
                Check(game.PictureOf(bear)?.Frame == alias || game.PictureOf(bear) is { } p && p.Frame.Frame == alias.Frame && p.Frame.X == alias.X && p.Frame.Y == alias.Y, "Every native bear movement/strike frame has an existing picture");
            }
            native.CopyTo(bear.Record, 0);
            b.MeetForTest(3); b.MeetForTest(Skirmish.LegendOwner);
            Check((b.Diplomacy.Relations[0, Skirmish.LegendOwner] | b.Diplomacy.Relations[Skirmish.LegendOwner, 0]) != 0, "The legacy-contact control really has a native relation with slot 5");
            Check(!overlay.Journal.Knows(Skirmish.LegendOwner) && !overlay.Journal.Peoples.Contains(Skirmish.LegendOwner) && overlay.Journal.Knows(3) && overlay.Journal.NameOf(3) == "Илья", "Legends are absent from peoples even with legacy contacts; actual Ilya stays a neighbour");
            using (var occupied = StrongBattle(1, 1))
            {
                var other = occupied.SpawnForTest(18, new(16, 64), 15); occupied.Recording = true;
                var image = WorldImage.Write(occupied);
                Check(!occupied.TryTakeLegends() && !occupied.Legends && occupied.Journal.All(e => e.Op != "Legends") && image.SequenceEqual(WorldImage.Write(occupied)) && occupied.Actors.Contains(other), "An occupied chain refuses softly with exactly no world or journal mutation");
            }
            GD.Print("C167 neutral UI, soft refusal and original warrior visual aliases PASS; no new artwork; automatic campaign activation");
        }
        finally
        {
            game?.QueueFree(); director.QueueFree(); await Frames();
            System.IO.File.Delete(campaign);
            foreach (string kind in new[] { "game", "campaign", "auto" }) { string path = SkirmishMain.SlotFile(kind, slot); if (System.IO.File.Exists(path)) System.IO.File.Delete(path); }
            (GameSession.Slot, GameSession.HeroName, GameSession.HeroRecord, GameSession.TestMode, GameSession.Survival, GameSession.NewGame, GameSession.StartMap, GameSession.LoadPath, MapAssets.Current) = before;
            RemakeSettings.Keep = kept;
        }
    }
}
