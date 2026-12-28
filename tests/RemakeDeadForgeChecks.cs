using Godot;
using Northwind;
using Northwind.Remake;
using System.Text.Json;

public partial class TestRunner
{
    // A short diagnostic report. The strict dead-queue invariant remains in remake-random.
    private void RemakeDeadForgeReport()
    {
        int previous = MapAssets.Current;
        try
        {
            MapAssets.Current = 1;
            foreach (bool save in new[] { false, true })
            {
                TemplatesData Tables() => GameData.Read<TemplatesData>("res://assets/imported/templates.json");
                var scenario = GameData.Read<ScenarioData>(MapAssets.Path("scenario.json"));
                var rules = SkirmishMain.CampaignRules(scenario, 0);
                RemakeDirector.Rules(rules); rules.AiLevel = 1; rules.TestMode = false;
                using var b = new Skirmish(GameData.Read<MapData>(MapAssets.Path("map.json")), scenario, Tables(), rules)
                    { ImprovedAi = true, FrameBudgetMs = 0, SearchTimeLimitMs = 0 };
                SkirmishMain.StartTweaks(b); ApplyRemakeWorldPolicy(b);
                int tick = 0;
                for (; tick < 4000 && !b.Forging(0, UpgradeKind.FootAttack); tick++)
                {
                    if (tick % 25 == 0) RemakePreparationOrder(b);
                    b.Advance(1 / b.Rules.TicksPerSecond);
                }
                Check(b.Forging(0, UpgradeKind.FootAttack), "C150 dead-forge setup must start a paid upgrade");
                var smithy = b.Actors.Single(a => a.Team == 0 && a.Smithy && a.Forge?.Any(k => k != 0xff) == true);
                uint id = smithy.Id;
                Check(b.Demolish(smithy), "C150 dead-forge demolition accepted");
                for (int n = 0; n < 500; n++) b.Advance(1 / b.Rules.TicksPerSecond);
                using var loaded = save ? WorldImage.Read(WorldImage.Write(b), Tables(), b.Rules) : null;
                Check(!save || loaded != null, $"C150 dead-forge image {WorldImage.Refused}");
                if (loaded != null) Check(WorldImage.Differ(b, loaded) == "", "C150 dead-forge image must preserve the actual state");
                var world = loaded ?? b;
                var dead = world.Actors.Single(a => a.Id == id);
                Check(!dead.Alive, "C150 dead-forge target must be dead after 500 updates");
                string queue = dead.Forge == null ? "" : Convert.ToHexStringLower(dead.Forge);
                bool retained = dead.Forge?.Any(k => k != 0xff) == true;
                var before = world.Resources;
                bool canceled = world.CancelForge(dead, 0);
                var after = world.Resources;
                GD.Print("C150 dead-forge " + JsonSerializer.Serialize(new {
                    save, setup_ticks = tick, after_death = 500, id, dead.Removed, queue, retained, canceled,
                    delta = new long[] { (long)after.First-before.First, (long)after.Second-before.Second, (long)after.Third-before.Third, (long)after.Fourth-before.Fourth }
                }));
            }
        }
        finally { MapAssets.Current = previous; }
    }
}
