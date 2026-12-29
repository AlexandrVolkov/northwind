using Godot;
using Northwind;
using Northwind.Remake;
using System.Reflection;

public partial class TestRunner
{
    private async System.Threading.Tasks.Task RemakeHordeChecks()
    {
        int previous = MapAssets.Current;
        try
        {
            if (System.Environment.GetEnvironmentVariable("C166_UI_ONLY") != "1")
            {
                HordeForgePaidChecks(); GD.Print("C166 paid queues PASS");
                HordeForgeSaveChecks(); GD.Print("C166 save and replay PASS");
                HordeForgeIncomeChecks(); GD.Print("C166 unchanged income PASS");
                foreach (int map in new[] { 1, 7 }) HordeForgeThirtyMinutes(map);
            }
            await HordeForgeStatisticsCheck();
        }
        finally { MapAssets.Current = previous; }
    }

    private static void HordeThink(Skirmish b, string method) => typeof(Skirmish)
        .GetMethod(method, BindingFlags.Instance | BindingFlags.NonPublic)!.Invoke(b, [b.Rules.HordeSlot]);

    // Explicitly synthetic unit fixtures. Natural 30-minute cases below do not spawn or fund anything.
    private SkirmishActor HordeFixtureActor(Skirmish b, int index)
    {
        var template = GameData.Read<TemplatesData>("res://assets/imported/templates.json").Armies[Skirmish.HordeFile].Templates[index];
        var raw = Convert.FromHexString(template.RawRecordHex);
        var world = (IBuildCheckWorld)Activator.CreateInstance(typeof(Skirmish).GetNestedType("SkirmishBuildCheckWorld", BindingFlags.NonPublic)!,
            BindingFlags.Instance | BindingFlags.Public | BindingFlags.NonPublic, null, [b, b.Rules.HordeSlot], null)!;
        for (int y = 2; y < 60; y++) for (int x = 2; x < 60; x++)
        {
            uint px = (uint)(x * 32 + ((raw[3] << 4) & 0x10)), py = (uint)(y * 32 + ((raw[4] << 4) & 0x10));
            if (world.CreationProbe((byte)index, 1, (byte)(raw[0x77] & 3), px, py) == BuilderProbe.Clear)
                return b.SpawnForTest(index, new(x, y), 3, Skirmish.HordeFile);
        }
        throw new InvalidOperationException($"C166 no free fixture plot for {index}");
    }
    private static void HordeSteps(Skirmish b, int count)
    {
        for (int n = 0; n < count; n++) b.Advance(1 / b.Rules.TicksPerSecond);
    }

    private void HordeForgePaidChecks()
    {
        using var b = StrongBattle(1, 1); b.AiEnabled = false; b.FrameBudgetMs = b.SearchTimeLimitMs = 0;
        int owner = b.Rules.HordeSlot; b.GiveAiForTest(owner, 6000);
        Check(!b.HordeForge, "C166 is off until its journal order");
        b.Recording = true; b.TakeHordeForge(); b.TakeHordeForge();
        Check(b.Journal.Count(e => e.Op == "HordeForge") == 1, "C166 one idempotent order");
        HordeSteps(b, 1); HordeThink(b, "ForgeAi"); HordeThink(b, "GradeAi"); HordeThink(b, "LearnAi");
        Check(Enumerable.Range(0, Skirmish.UpgradeKinds).All(k => b.UpgradeLevel(owner, (UpgradeKind)k) == 0), "No home grants no forging levels");
        var tent = HordeFixtureActor(b, 18);
        for (int k = 0; k < 8; k++) HordeFixtureActor(b, 0);
        var farms = Enumerable.Range(0, 3).Select(_ => HordeFixtureActor(b, 4)).ToArray();
        ResourceQuad before = default; bool queued = false;
        for (int n = 0; n < 130 && !queued; n++)
        {
            before = b.AiResources(owner); HordeThink(b, "ForgeAi");
            queued = tent.Forge is { } f && f[0] != 0xff;
            if (!queued) HordeSteps(b, 1);
        }
        Check(queued && !tent.Smithy && tent.Source.TemplateIndex == 18, "The real tent hosts the queue without becoming a fake laboratory");
        var kind = (UpgradeKind)tent.Forge![0]; var price = b.UpgradeCost(kind, 1).Price; var after = b.AiResources(owner);
        Check(before.First - after.First == price.First && before.Second - after.Second == price.Second && before.Third - after.Third == price.Third, "The horde pays exactly the ordinary forge price");
        bool lesson = false, grade = false;
        for (int n = 0; n < 130 && !(lesson && grade); n++)
        {
            HordeThink(b, "LearnAi"); HordeThink(b, "GradeAi");
            lesson |= tent.Lesson != 0; grade |= farms.Any(a => a.GradeLeft > 0);
            HordeSteps(b, 1);
        }
        Check(lesson, "The tent hosts the ordinary AI's paid troop lesson");
        Check(grade, "Actual ARMY__01 farms enter the paid building improvement queue");
        HordeSteps(b, (int)Math.Ceiling(130 * b.Rules.TicksPerSecond));
        Check(b.UpgradeLevel(owner, kind) == 1 && b.HasLearned(owner, SkillKind.Shields), "Forge and lesson finish through the shared clocks");
        Check(farms.Any(a => a.Grade == 1), "The horde's building grade completes");
        var farm = farms.First(a => a.Grade == 1);
        var original = Convert.FromHexString(farm.Template.RawRecordHex);
        Check(BitConverter.ToUInt32(farm.Parameters, 0x78) == BitConverter.ToUInt32(original, 0x78) * 150 / 100, "The graded farm really increases its DAT population capacity");

        // Removing the only venue stops further work, without refunding or erasing earned knowledge.
        for (int n = 0; n < 130 && (tent.Forge == null || tent.Forge[0] == 0xff); n++) { HordeThink(b, "ForgeAi"); HordeSteps(b, 1); }
        tent.Health = 0; var levels = Enumerable.Range(0, Skirmish.UpgradeKinds).Select(k => b.UpgradeLevel(owner, (UpgradeKind)k)).ToArray();
        HordeSteps(b, (int)Math.Ceiling(150 * b.Rules.TicksPerSecond));
        Check(levels.SequenceEqual(Enumerable.Range(0, Skirmish.UpgradeKinds).Select(k => b.UpgradeLevel(owner, (UpgradeKind)k))), "Losing the tent yields no new forging and keeps knowledge");

        var castle = HordeFixtureActor(b, 2); var barracks = HordeFixtureActor(b, 3); b.GiveAiForTest(owner, 6000);
        for (int n = 0; n < 130 && (barracks.Forge == null || barracks.Forge[0] == 0xff); n++) { HordeThink(b, "ForgeAi"); HordeSteps(b, 1); }
        Check(castle.Alive && barracks.Forge is { } queue && queue[0] != 0xff, "With a full castle the ordinary horde barracks forge works without a tent");
        using var noHome = StrongBattle(1, 10); noHome.AiEnabled = false; noHome.TakeHordeForge(); HordeSteps(noHome, 2);
        Check(Enumerable.Range(0, Skirmish.UpgradeKinds).All(k => noHome.UpgradeLevel(noHome.Rules.HordeSlot, (UpgradeKind)k) == 0), "Even high-level prehistory waits for a home");
    }

    private void HordeForgeSaveChecks()
    {
        foreach (bool image in new[] { false, true })
        {
            using var b = StrongBattle(1, 1); b.FrameBudgetMs = b.SearchTimeLimitMs = 0; b.Recording = true;
            var place = CampaignEpisode.Load().PlaceOf(1)!.Value; b.CampaignPlace = ((byte)place.X, (byte)place.Y);
            b.TakeTopAi(); b.TakeHordeIncome(); b.TakeHordeForge(); HordeSteps(b, 350);
            b.Sounds.Clear(); b.SyncObjectPool();
            using var restored = SkirmishMain.RestoreSkirmish(SkirmishSave.Capture(b, "C166", image: image));
            Check(restored.HordeForge && restored.HordeIncome && restored.TopAi && restored.UpdatesRun == b.UpdatesRun, $"C166 {(image ? "image" : "journal")} keeps the orders and clock");
            restored.SyncObjectPool();
            string difference = WorldImage.Differ(b, restored, image ? [] : WorldImage.OfReplay);
            Check(restored.LoadedFromImage == image && difference == "", $"The whole restored world agrees (image={image}: {difference})");
        }
        var old = SkirmishSave.Unpack(Godot.FileAccess.GetFileAsBytes("res://tests/fixtures/save-compatibility/1101-map1-500.sav"));
        using var legacy = SkirmishMain.RestoreSkirmish(old);
        Check(legacy.LoadedFromImage && !legacy.HordeForge, "A real pre-C166 WorldImage loads with the rule off");
    }

    private void HordeForgeIncomeChecks()
    {
        (long, long, long, int) Paid(bool forge)
        {
            using var b = StrongBattle(1, 1); b.AiEnabled = false; b.TakeHordeIncome(); if (forge) b.TakeHordeForge();
            long metal = 0, wood = 0, gold = 0; int count = 0;
            b.Booked = l => { if (l.Slot == b.Rules.HordeSlot && l.Kind == LedgerKind.Tribute) { metal += l.Metal; wood += l.Wood; gold += l.Gold; count++; } };
            HordeSteps(b, (int)Skirmish.HordePayUpdates + 2); return (metal, wood, gold, count);
        }
        var plain = Paid(false); Check(plain == Paid(true) && plain == (125L, 125L, 125L, 1), "HordeForge does not change the income amount or period");
    }

    private void HordeForgeThirtyMinutes(int map)
    {
        using var b = StrongBattle(map, 1); b.FrameBudgetMs = b.SearchTimeLimitMs = 0;
        b.TakeTopAi(); b.TakeHordeIncome(); b.TakeHordeForge();
        int owner = b.Rules.HordeSlot, total = (int)Math.Ceiling(1800 * b.Rules.TicksPerSecond);
        bool sawHome = false; uint peak = 0; int researchCharges = 0;
        b.Booked = line => { if (line.Slot == owner && line.Kind == LedgerKind.Research && (line.Metal < 0 || line.Wood < 0 || line.Gold < 0)) researchCharges++; };
        for (int n = 0; n < total; n++)
        {
            b.Advance(1 / b.Rules.TicksPerSecond);
            if (n % 64 == 0)
            {
                var have = b.AiResources(owner); peak = Math.Max(peak, Math.Max(have.First, Math.Max(have.Second, have.Third)));
                sawHome |= b.Actors.Any(a => a.Alive && a.Record[3] == owner && a.Source.TemplateFile == Skirmish.HordeFile && a.Source.TemplateIndex is 2 or 18);
            }
        }
        var levels = Enumerable.Range(0, Skirmish.UpgradeKinds).Select(k => b.UpgradeLevel(owner, (UpgradeKind)k)).ToArray();
        GD.Print($"C166 map={map} ticks={b.UpdatesRun} stores={b.AiResources(owner)} upgrades={string.Join(',', levels)} researchCharges={researchCharges} peak={peak}");
        Check(b.UpdatesRun == total && sawHome && levels.Any(k => k > 0) && researchCharges > 0, $"Map {map}: the real horde has upgrades after thirty minutes");
        Check(peak < int.MaxValue, $"Map {map}: no unsigned treasury underflow");
    }

    private async System.Threading.Tasks.Task HordeForgeStatisticsCheck()
    {
        for (int n = 0; n < 2; n++) await ToSignal(GetTree(), SceneTree.SignalName.ProcessFrame);
        var director = RemakeDirector.Install(GetTree());
        var game = GD.Load<PackedScene>("res://scenes/skirmish.tscn").Instantiate<SkirmishMain>(); AddChild(game);
        for (int n = 0; n < 3; n++) await ToSignal(GetTree(), SceneTree.SignalName.ProcessFrame);
        var overlay = game.GetChildren().OfType<RemakeOverlay>().Single();
        int horde = game.Battle.Rules.HordeSlot; game.Battle.MeetForTest(horde); game.Battle.SetUpgradeForTest(horde, UpgradeKind.FootAttack, 2);
        overlay.Journal.Tick(); overlay.ShowJournal(4); overlay.CountsOf = horde;
        overlay.Panel.Press(overlay.Panel.CountForgeRect.GetCenter(), MouseButton.Left);
        Check(overlay.Panel.ForgeStatisticsShown && game.Battle.HordeForge && game.Battle.UpgradeLevel(horde, UpgradeKind.FootAttack) == 2, "The overlay enables the rule and statistics select Teymur's levels");
        if (DisplayServer.GetName() != "headless") await RemakeShot("remake-horde-forge-statistics");
        if (System.Environment.GetEnvironmentVariable("C166_UI_HOLD") == "1")
        {
            RenderingServer.RenderLoopEnabled = true;
            await ToSignal(GetTree().CreateTimer(45), SceneTreeTimer.SignalName.Timeout);
        }
        overlay.Panel.Press(overlay.Panel.CountForgeRect.GetCenter(), MouseButton.Left);
        Check(!overlay.Panel.ForgeStatisticsShown, "The forge view returns to the ordinary statistics");
        game.QueueFree(); await ToSignal(GetTree(), SceneTree.SignalName.ProcessFrame);
    }
}
