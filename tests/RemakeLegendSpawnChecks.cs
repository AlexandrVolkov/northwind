using Godot;
using Northwind;
using System.Reflection;
using System.Text.Json;
using System.Text.Json.Nodes;

public partial class TestRunner
{
    private void RemakeLegendSpawnChecks()
    {
        int previous = MapAssets.Current;
        try
        {
            foreach (bool image in new[] { false, true })
            {
                using var b = StrongBattle(1, 1); b.FrameBudgetMs = b.SearchTimeLimitMs = 0; b.Recording = true;
                var place = CampaignEpisode.Load().PlaceOf(1)!.Value; b.CampaignPlace = ((byte)place.X, (byte)place.Y);
                HordeSteps(b, 3); // The rule also works on a map already being played.
                int count = b.Actors.Count; var resources = b.Resources;
                b.TakeLegends(); b.TakeLegends();
                Check(b.Legends && b.LocalLegends.Count == 3 && b.Actors.Count == count + 3, "Exactly three once-only births on an already-started map 1");
                Check(b.Journal.Count(e => e.Op == "Legends") == 1 && b.Resources == resources, "One journal order and no fictional debit from the player");
                Check(b.LegendAttack == 210 && b.LegendMaximum == 300 && b.LegendsHeroLike, "Configured strength is six times the leader's health and thirty times his strike at experience 127: 300 health, strike 210");
                foreach (var site in b.LocalLegends)
                {
                    var actor = site.Actor!;
                    Check(actor is { Alive: true, MaxHealth: 300, Health: 300 } && actor.Record[0x19] == 127, $"{site.Key} is born with the real wide counter");
                    Check(actor.Record[0x16] == Skirmish.LegendExperience && b.LegendArmour == 2, $"{site.Key} has the leader's top experience and the armour 2");
                    Check(actor.Record[3] == Skirmish.LegendOwner && !actor.Structure && !actor.Hero && !actor.Worker, "The dedicated empty neutral chain has no settlement");
                    Check(actor.Source.TemplateFile == site.File && actor.Source.TemplateIndex == site.Template && actor.Title == site.Name, "Native visual/template identity and displayed folklore name are separate");
                    Check(site.Square.HasPoint(actor.Cell) && actor.PoolRecord >= 0 && b.Occupancy.Cells[b.Map.Width * b.Map.Height + actor.Cell.Y * b.Map.Width + actor.Cell.X] == actor.Id,
                        "Birth occupies a tested free square in the actual object pool");
                }
                HordeSteps(b, 50); b.Sounds.Clear(); b.SyncObjectPool();
                using var restored = SkirmishMain.RestoreSkirmish(SkirmishSave.Capture(b, "C167 births", image: image));
                restored.SyncObjectPool();
                string difference = WorldImage.Differ(b, restored, image ? [] : WorldImage.OfReplay);
                Check(restored.LoadedFromImage == image && difference == "", $"The complete birth/hold world survives {(image ? "image" : "journal")} ({difference})");
                Check(restored.LocalLegends.Count == 3 && restored.LocalLegends.All(s => restored.Actors.Contains(s.Actor!)), "Saved sites retain the actor aliases, not detached duplicates");
            }
            using (var b = StrongBattle(1, 1))
            {
                var blocker = b.SpawnForTest(18, new(5, 64), 1); b.TakeLegends();
                var first = b.LocalLegends[0];
                Check(first.Actor != null && first.Actor.Cell != blocker.Cell && first.Square.HasPoint(first.Actor.Cell), "An occupied home uses a free cell within the same square");
                var victim = first.Actor!; b.StrikeForTest(victim); HordeSteps(b, 2);
                using var loaded = WorldImage.Read(WorldImage.Write(b), GameData.Read<TemplatesData>("res://assets/imported/templates.json"), b.Rules)!;
                loaded.TakeLegends(); HordeSteps(loaded, 2);
                Check(loaded.LocalLegends[0].Actor is { Health: 0 } && loaded.Actors.Count(a => a.LegendName == first.Name) == 1, "An image retains a dead birth instead of treating it as not-yet-created");
            }
            using (var b = StrongBattle(1, 1))
            {
                // Team 15 maps back to owner 5 through the existing founded-team encoding.
                var other = b.SpawnForTest(18, new(5, 64), 15); bool refused = false;
                try { b.TakeLegends(); } catch (InvalidOperationException) { refused = true; }
                Check(other.Record[3] == Skirmish.LegendOwner && refused && !b.Legends && b.LocalLegends.Count == 0, "Never borrow an occupied owner chain");
            }
            LegendPendingBirthChecks(); LegendConfigurationChecks();
            using (var b = StrongBattle(2, 1)) { b.TakeLegends(); Check(b.Legends && b.LocalLegends.Count == 0, "This trio belongs only to actual map 1"); }
            MapAssets.Current = 1;
            var scenario = GameData.Read<ScenarioData>(MapAssets.Path("scenario.json"));
            using (var port = new Skirmish(GameData.Read<MapData>(MapAssets.Path("map.json")), scenario,
                GameData.Read<TemplatesData>("res://assets/imported/templates.json"), SkirmishMain.CampaignRules(scenario, 0))
                { FrameBudgetMs = 0, SearchTimeLimitMs = 0 })
            {
                SkirmishMain.StartTweaks(port); HordeSteps(port, 20);
                Check(!port.Legends && port.LocalLegends.Count == 0 && port.Actors.All(a => a.ExtendedHealth == null), "An actual port world, without RemakeDirector.Rules, creates no legends");
            }
            var old = SkirmishSave.Unpack(Godot.FileAccess.GetFileAsBytes("res://tests/fixtures/save-compatibility/1101-map1-500.sav"));
            MapAssets.Current = 1;
            using (var b = SkirmishMain.RestoreSkirmish(old)) { Check(b.LoadedFromImage && !b.Legends, "Actual pre-rule image keeps the flag off"); b.TakeLegends(); Check(b.LocalLegends.Count == 3 && b.LocalLegends.All(s => s.Actor is { Health: 300 }), "The order creates all three legends on an actual old image"); }
            GD.Print("C167 once-only birth, neutral chain, journal, image and old-save activation PASS; combat/return tested separately");
        }
        finally { MapAssets.Current = previous; }
    }
    // Deliberately synthetic occupancy/pool failures, distinct from natural births above.
    private void LegendPendingBirthChecks()
    {
        static uint[] BlockSites(Skirmish b)
        {
            var original = b.Occupancy.Cells.ToArray();
            using var document = GameData.Read<JsonDocument>("res://data/remake_legends.json");
            foreach (var row in document.RootElement.GetProperty("legends").EnumerateArray())
            {
                var square = row.GetProperty("square"); int left = square[0].GetInt32(), top = square[1].GetInt32(), size = square[2].GetInt32();
                for (int y = top; y < top + size; y++) for (int x = left; x < left + size; x++)
                    b.Occupancy.SetCell(b.Map.Width * b.Map.Height + y * b.Map.Width + x, b.Hero.Id);
            }
            return original;
        }
        using (var b = StrongBattle(1, 1))
        {
            var original = BlockSites(b); b.TakeLegends();
            Check(b.Legends && b.LocalLegends.All(s => s.Actor == null), "Fully occupied squares remain pending without creating overlapping actors");
            using var loaded = WorldImage.Read(WorldImage.Write(b), GameData.Read<TemplatesData>("res://assets/imported/templates.json"), b.Rules)!;
            loaded.Occupancy.LoadCells(original); HordeSteps(loaded, 1);
            Check(loaded.LocalLegends.Count == 3 && loaded.LocalLegends.All(s => s.Actor is { Health: 300 }), "Pending sites survive an image and create their actor once occupancy clears");
            int count = loaded.Actors.Count; HordeSteps(loaded, 1);
            Check(loaded.Actors.Count == count, "Further passes never duplicate a successful retry");
        }
        using (var b = StrongBattle(1, 1))
        {
            var original = BlockSites(b); b.TakeLegends(); b.Occupancy.LoadCells(original);
            int filled = 0;
            for (; filled < 2000; filled++) if (b.ObjectPool.Place(Skirmish.LegendOwner, 2, 18, 16, 16, 1, 10, 0) < 0) break;
            Check(filled is > 0 and < 2000, "The real native-size neutral pool is full");
            var reference = typeof(Skirmish).GetField("_nextEconomyId", BindingFlags.Instance | BindingFlags.NonPublic)!;
            uint before = (uint)reference.GetValue(b)!; b.SeedForTest(91, 0);
            var random = (OriginalTerrainCatalog)typeof(Skirmish).GetField("_terrainCatalog", BindingFlags.Instance | BindingFlags.NonPublic)!.GetValue(b)!;
            byte[] pool = b.ObjectPool.Bytes.ToArray(); HealthCall(b, "PlaceLegends"); HealthCall(b, "PlaceLegends");
            Check(b.LocalLegends.All(s => s.Actor == null) && random.RandomIndex == 91 && (uint)reference.GetValue(b)! == before && b.ObjectPool.Bytes.SequenceEqual(pool),
                "Failed allocation spends no initialization RNG/reference and changes no pool bytes on retries");
        }
    }
    private void LegendConfigurationChecks()
    {
        string source = Godot.FileAccess.GetFileAsString("res://data/remake_legends.json");
        foreach (int sabotage in new[] { 0, 1, 2 })
        {
            using var b = StrongBattle(1, 1); b.Recording = true; int count = b.Actors.Count;
            var json = JsonNode.Parse(source)!; var legends = json["legends"]!;
            if (sabotage == 0) legends[2]!["file"] = "missing.DAT";
            else if (sabotage == 1) legends[2]!["id"] = legends[0]!["id"]!.GetValue<string>();
            else legends[2]!["home"]![0] = -1;
            using var document = JsonDocument.Parse(json.ToJsonString()); bool refused = false;
            try { b.TakeLegendsFrom(document.RootElement); } catch (Exception e) when (e is KeyNotFoundException or InvalidDataException) { refused = true; }
            Check(refused && !b.Legends && b.LocalLegends.Count == 0 && b.Actors.Count == count && b.Journal.Count == 0,
                "A bad later template/site leaves no half-enabled rule, journal entry or earlier births");
            b.TakeLegends(); Check(b.LocalLegends.Count == 3 && b.Journal.Count(e => e.Op == "Legends") == 1, "A valid order still works after a rejected configuration");
        }
    }

}
