namespace Northwind;

/// <summary>C166: the remake's horde works in its tent until it owns a full castle.
/// The planners, prices, reserves, queues and clocks are the same as those of the settlements.</summary>
public sealed partial class Skirmish
{
    [field: ImageDefault] public bool HordeForge { get; private set; }
    [ImageDefault] private bool _hordeArmed;
    private const int HordeTentTemplate = 18;

    public void TakeHordeForge()
    {
        if (HordeForge) return;
        LogOrder("HordeForge", null); HordeForge = true;
    }

    private bool HordeHouse(SkirmishActor a, int template) => Horde && a.Record[3] == Rules.HordeSlot
        && a is { Standing: true, ConstructionRemaining: <= 0 }
        && a.Source.TemplateIndex == template && a.Source.TemplateFile == HordeFile;
    private bool HordeCastle() => Horde && Actors.Any(a => a.Record[3] == Rules.HordeSlot
        && a is { Standing: true, ConstructionRemaining: <= 0 }
        && a.Source.TemplateIndex == CastleIndex && a.Source.TemplateFile is HordeFile or "ARMY__02.DAT");
    private bool HordeTent(SkirmishActor a) => HordeHouse(a, HordeTentTemplate);
    private bool HordeWorkBlocked(int owner) => HordeForge && Horde && owner == Rules.HordeSlot
        && !HordeCastle() && !Actors.Any(HordeTent);
    private bool HordeTentWork(int owner) => HordeForge && Horde && owner == Rules.HordeSlot && !HordeCastle();
    private bool AiTeaches(SkirmishActor house, SkillKind kind) => HordeTentWork(house.Record[3])
        ? HordeTent(house) : Teaches(house, kind);

    // ArmAi's existing prehistory is granted once, only after the horde has a place to work.
    // Loss of that place pauses new work; it does not erase knowledge already earned.
    private void ArmHordeAtHome()
    {
        if (!HordeForge || !Rules.Smithy || !Horde || _hordeArmed || _smithy == null || HordeWorkBlocked(Rules.HordeSlot)) return;
        _hordeArmed = true;
        if (Level < 5) return;
        for (var kind = UpgradeKind.ArchersAttack; kind <= UpgradeKind.Walls; kind++)
            SetUpgrade(Rules.HordeSlot, kind, Math.Max(UpgradeLevel(Rules.HordeSlot, kind), (Level - 1) / 4));
    }

    // ARMY__01's actual building table, not ARMY__02 indices written into its records.
    // An earned grade still works after capture. The new rule schedules horde work only.
    private int GradeIndex(SkirmishActor a)
    {
        if (a.Index02 >= 0) return a.Index02;
        if (a.Source.TemplateFile != HordeFile || !(HordeForge && Horde && a.Record[3] == Rules.HordeSlot || a.Grade > 0 || a.GradeLeft > 0)) return -1;
        return a.Source.TemplateIndex switch
        {
            2 => CastleIndex, 3 => 3, 4 => FarmIndex, 6 => 15, 10 => TowerIndex,
            13 => SawmillIndex, 14 => 22, HordeTentTemplate => LabIndex, _ => -1,
        };
    }
    private bool GradableHere(SkirmishActor a) => Gradable(a) || a.Structure && GradeIndex(a)
        is CastleIndex or 3 or SawmillIndex or MineIndex or FarmIndex or SmithyTemplate or TowerIndex or 15 or 22 or MillIndex or ChurchIndex;
}
