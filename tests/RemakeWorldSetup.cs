using Northwind;

public partial class TestRunner
{
    // Match RemakeOverlay._Process without loading UI or personal settings. These are the defaults of a new game.
    private static void ApplyRemakeWorldPolicy(Skirmish b)
        => ApplyRemakeWorldPolicyForHostility(b, true);

    private static void ApplyRemakeWorldPolicyForHostility(Skirmish b, bool hostile)
    {
        b.SetCheats(0);
        b.SetSlowMood(true);
        b.SetRoundShots(true);
        b.SetCarefulAim(true);
        b.SetLateRepair(true);
        b.SetLongPeace(true);
        b.SetWageMood(true);
        b.SetAlliesSpare(true);
        b.TakeGiftsInOrder();
        b.TakeRichMines();
        if (b.Rules.ChooseResearch) { b.TakeQuickLab(); b.TakeLabLessons(); }
        b.TakeWorkerCrafts(); b.TakeCalmGrades(); b.TakeSteadyMarch(); // #1168: live overlay defaults.
        if (hostile) b.TakeHostile();
        b.TakeHordeIncome();
        b.TakeHordeForge(); // C166
        b.TakeWildBeasts();
        b.TakeEvenTax();
        b.TakeCrowds();
        b.TakeMillDetours();
        // C160: current overlay defaults; frozen #1141 collectors use their own immutable copy.
        b.TakeFeasts(); b.TakeTreaties(); b.TakeUnevenWaves(); b.TakePacks(); b.SetNoPeeking(true); b.TakeMarchAlerts(); b.TakeWorkerPanel();
        b.TakeBigPools(); b.TakeLongRoutes(); // C160: overlay defaults after G193/G194; earlier cohorts stay frozen.
        if (b.Rules.AiLevel > 0) { b.TakeOpenDoors(); b.TakeWarySites(); b.TakeTopAi(); b.TakeWideSites(); }
        b.SetAbsence(AbsenceOrder.AsOriginal);
        if (b.Rules.Grades) b.SetAutoGrades(true);
        // C167/C160: same campaign-only activation as RemakeOverlay.TickLegends, without UI notices.
        if (b.Legends && !b.LegendsHeroLike && b.Outcome == "") b.TakeHeroLegends();
        if (b.Legends && b.LegendsHeroLike && !b.LegendsAlive && b.Outcome == "") b.TakeLegendLife();
        if (b.Map.MapNumber == 1 && !b.Survival) b.TryTakeLegends();
    }
}
