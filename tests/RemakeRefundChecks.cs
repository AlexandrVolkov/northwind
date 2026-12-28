using Godot;
using Northwind;
using Northwind.Remake;

public partial class TestRunner
{
    private void RemakeRefundChecks()
    {
        int previous = MapAssets.Current;
        try
        {
            MapAssets.Current = 1;
            TemplatesData Tables() => GameData.Read<TemplatesData>("res://assets/imported/templates.json");
            foreach (bool free in new[] { false, true })
            foreach (bool change in new[] { false, true })
            foreach (bool save in new[] { false, true })
            foreach (int percent in new[] { 0, 40, 80 })
            {
                var scenario = GameData.Read<ScenarioData>(MapAssets.Path("scenario.json"));
                var rules = SkirmishMain.CampaignRules(scenario, 0);
                RemakeDirector.Rules(rules);
                rules.AiLevel = 1;
                rules.TestMode = false;
                using var b = new Skirmish(GameData.Read<MapData>(MapAssets.Path("map.json")), scenario, Tables(), rules)
                    { ImprovedAi = true, FrameBudgetMs = 0, SearchTimeLimitMs = 0 };
                SkirmishMain.StartTweaks(b);
                b.Advance(1 / b.Rules.TicksPerSecond); // initialize the settlement population before measuring
                b.SetResources(new(100, 100, 100, 10));
                string tag = $"C151 worker free={free} change={change} save={save} percent={percent}";
                b.SetCheats(free ? SkirmishCheats.FreeUnits : SkirmishCheats.None);
                var before = b.Resources;
                b.Paused = true;
                Check(!b.QueueWorker() && b.Resources == before && b.RecruitmentTemplate == null, $"{tag} pause");
                b.Paused = false;
                Check(b.QueueWorker(), $"{tag} queue");
                int limit = b.WorkerTemplate.InitialCondition;
                int progress = 0;
                for (int tick = 0; tick < 2000; tick++)
                {
                    b.Advance(1 / b.Rules.TicksPerSecond);
                    progress = b.PlayerCastle.Record[0x27];
                    if (b.PlayerCastle.Record[0x15] != 0 && progress * 100 >= percent * limit) break;
                }
                Check(b.PlayerCastle.Record[0x15] != 0 && progress * 100 >= percent * limit, $"{tag} stage");
                var paid = b.Resources;
                if (change) b.SetCheats(free ? SkirmishCheats.None : SkirmishCheats.FreeUnits);
                using var copy = save ? WorldImage.Read(WorldImage.Write(b), Tables(), rules)
                    ?? throw new InvalidDataException(WorldImage.Refused) : null;
                var w = copy ?? b;
                Check(w.Resources == paid && w.CancelRecruitment(), $"{tag} cancel");
                var after = w.Resources;
                GD.Print($"{tag} progress={progress}/{limit} before={before} paid={paid} after={after}");
                Check(paid == (free ? before : before with { First = before.First - 5, Third = before.Third - 40, Fourth = before.Fourth - 1 }),
                    $"{tag} payment {before} -> {paid}");
                Check(after == (free ? paid : paid with { First = paid.First + (uint)(5 * progress / limit), Third = paid.Third + (uint)(40 * progress / limit), Fourth = paid.Fourth + 1 }),
                    $"{tag} refund {paid} -> {after}");
                Check(!w.CancelRecruitment() && w.Resources == after, $"{tag} double refund");
            }
        }
        finally { MapAssets.Current = previous; }
    }
}
