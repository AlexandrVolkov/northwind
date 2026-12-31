using Godot;
namespace Northwind;

/// <summary>What a smithy forges. The order is part of the saves: new kinds go to the end.</summary>
public enum UpgradeKind : byte
{
    ArchersAttack, FootAttack, HorseAttack, SiegeAttack, ArchersArmour, FootArmour, HorseArmour, SiegeArmour,
    Walls, ArchersReach, FootBandage, HorseSpeed, SiegeAim, Training,
}
/// <summary>The kinds of troops the smithy tells apart.</summary>
public enum UpgradeBranch : byte { Archers, Foot, Horse, Siege }

/// <summary>The smithy (NOT the original's, asked for by the user, 27.12; <see cref="SkirmishRules.Smithy"/>, off in the port): a building that improves the attack and the armour of the troops by their kinds, like the forge of StarCraft,
/// and teaches them a few things more. The levels belong to a participant and count for all his people at once, also for those he gets later. The building is the laboratory of ARMY__02 (template 12) that researches nothing
/// (<see cref="SkirmishActor.Smithy"/>). A man has 10 points of health and a sword takes 5, so a point of damage more would often change nothing: a level is a chance that the whole blow counts twice or not at all.</summary>
public sealed partial class Skirmish
{
    public const int UpgradeKinds = 14, UpgradeBranches = 4, ForgeQueue = 5;
    private const int SmithyOwners = 32, SmithyTemplate = 12;
    /// <summary>Per cent for each level: of a double blow by the attack, of a blow stopped by the armour.</summary>
    public const int AttackStep = 20, ArmourStep = 15;
    /// <summary>«Каменная кладка»: per cent for each level; less than the armour of the men, because the levels of the buildings come on top of it.</summary>
    public int WallsStep => Rules.Balance > 0 ? 10 : ArmourStep;
    /// <summary>«Обучение»: the experience of a new soldier. A man of 32 is a veteran who loses a point less by every blow, one of 40 has the second rank of his skill; the first enemy he beats gives 5.</summary>
    public byte TrainedExperience => Rules.Balance > 0 ? (byte)28 : (byte)0x28;
    private const byte AimExperience = 0x60;

    /// <summary>The levels: 32 participants by <see cref="UpgradeKinds"/>; null until the first update with the rule.</summary>
    [ImageDefault] private byte[]? _smithy;

    public static bool IsAttack(UpgradeKind kind) => kind <= UpgradeKind.SiegeAttack;
    public static bool IsArmour(UpgradeKind kind) => kind is >= UpgradeKind.ArchersArmour and <= UpgradeKind.SiegeArmour;
    public static int MaxLevel(UpgradeKind kind) => kind <= UpgradeKind.Walls ? 3 : 1;
    /// <summary>The troops the kind is for; null: the buildings, everybody.</summary>
    public static UpgradeBranch? BranchOf(UpgradeKind kind) => kind switch
    {
        <= UpgradeKind.SiegeArmour => (UpgradeBranch)((int)kind & 3),
        UpgradeKind.ArchersReach => UpgradeBranch.Archers, UpgradeKind.FootBandage => UpgradeBranch.Foot, UpgradeKind.HorseSpeed => UpgradeBranch.Horse, UpgradeKind.SiegeAim => UpgradeBranch.Siege, _ => null,
    };
    /// <summary>The troops a unit belongs to; null: a worker, a mage, an animal, a building.</summary>
    public static UpgradeBranch? BranchOf(SkirmishActor actor) => (actor.Source.TemplateFile, actor.Source.TemplateIndex) switch
    {
        ("ARMY__02.DAT", 1 or 17) or ("ARMY__01.DAT", 1 or 12) => UpgradeBranch.Archers,
        ("ARMY__02.DAT", 0 or 18 or 20 or 27) or ("ARMY__01.DAT", 0 or 5 or 19) => UpgradeBranch.Foot,
        ("ARMY__02.DAT", 21) or ("ARMY__01.DAT", 7) => UpgradeBranch.Horse,
        ("ARMY__02.DAT", 16 or 26) => UpgradeBranch.Siege,
        _ => null,
    };
    public static string UpgradeName(UpgradeKind kind) => kind switch
    {
        UpgradeKind.ArchersAttack => "Калёные стрелы", UpgradeKind.FootAttack => "Острые клинки", UpgradeKind.HorseAttack => "Тяжёлые копья", UpgradeKind.SiegeAttack => "Окованные снаряды",
        UpgradeKind.ArchersArmour => "Стёганки стрелков", UpgradeKind.FootArmour => "Кольчуги пехоты", UpgradeKind.HorseArmour => "Конский доспех", UpgradeKind.SiegeArmour => "Щиты для машин",
        UpgradeKind.Walls => "Каменная кладка", UpgradeKind.ArchersReach => "Дальний выстрел", UpgradeKind.FootBandage => "Перевязка", UpgradeKind.HorseSpeed => "Боевые кони", UpgradeKind.SiegeAim => "Точная наводка", _ => "Обучение",
    };
    /// <summary>What the next level gives, in a line.</summary>
    public string UpgradeText(UpgradeKind kind, int level)
    {
        string who = BranchOf(kind) switch { UpgradeBranch.Archers => "Лучники и поджигатели", UpgradeBranch.Foot => "Пехота", UpgradeBranch.Horse => "Конница", UpgradeBranch.Siege => "Катапульты и баллисты", _ => "Здания и стены" };
        return kind switch
        {
            <= UpgradeKind.SiegeAttack => $"{who}: {AttackStep * level} % ударов наносят двойной урон",
            UpgradeKind.Walls => $"{who}: {WallsStep * level} % ударов не причиняют вреда",
            <= UpgradeKind.SiegeArmour => $"{who}: {ArmourStep * level} % ударов не причиняют вреда",
            UpgradeKind.ArchersReach => $"{who}: стреляют на клетку дальше", UpgradeKind.FootBandage => $"{who}: раны заживают вне боя",
            UpgradeKind.HorseSpeed => $"{who}: на четверть быстрее", UpgradeKind.SiegeAim => $"{who}: бьют заметно точнее",
            _ => Rules.Balance > 0 ? "Новые воины становятся ветеранами после первой победы" : "Новые воины приходят с опытом",
        };
    }

    public static ResourceQuad SmithyPrice => new(60, 100, 200, 3);
    /// <summary>The price of a level (1..3) and the seconds of work.</summary>
    public (ResourceQuad Price, int Seconds) UpgradeCost(UpgradeKind kind, int level)
    {
        if (kind == UpgradeKind.HorseSpeed && Rules.Balance > 0) return (new(50, 50, 150, 0), 90);
        if (MaxLevel(kind) == 1) return (new(100, 100, 300, 0), 90);
        var (metal, gold, seconds) = level switch { 1 => (80u, 150u, 60), 2 => (140u, 250u, 90), _ => (200u, 400u, 120) };
        // The archers and the walls take half of the metal as wood.
        return (BranchOf(kind) is UpgradeBranch.Archers or null ? new(metal / 2, metal, gold, 0) : new(metal, 0, gold, 0), seconds);
    }

    public int UpgradeLevel(int owner, UpgradeKind kind) => _smithy != null && owner is >= 0 and < SmithyOwners ? _smithy[owner * UpgradeKinds + (int)kind] : 0;
    private void SetUpgrade(int owner, UpgradeKind kind, int level) => (_smithy ??= new byte[SmithyOwners * UpgradeKinds])[owner * UpgradeKinds + (int)kind] = (byte)Math.Clamp(level, 0, MaxLevel(kind));
    internal void SetUpgradeForTest(int owner, UpgradeKind kind, int level) => SetUpgrade(owner, kind, level);

    // ---- the building ----
    /// <summary>A finished smithy of its owner.</summary>
    public static bool IsSmithy(SkirmishActor actor) => actor is { Smithy: true, Standing: true, ConstructionRemaining: <= 0 };
    /// <summary>The smiths come to where the soldiers live: a standing barracks.</summary>
    public bool KnowsSmithy(int owner) => Rules.Smithy && Actors.Any(a => a.Index02 == 3 && a.Record[3] == owner && a is { Standing: true, ConstructionRemaining: <= 0 });
    /// <summary>The order of the player: a smithy at the cell, like <see cref="BuildIndex"/>.</summary>
    public SkirmishActor? BuildSmithy(Vector2I cell)
    {
        LogOrder("BuildSmithy", null, cell.X, cell.Y);
        if (Paused || Outcome != "" || !PlayerCastle.Alive || !KnowsSmithy(Rules.PlayerSlot)) return null;
        if (ProbeIndex(SmithyTemplate, cell).Status != ConstructionPlacementStatus.Clear) { Log("Для кузницы нужна свободная площадка рядом с замком."); return null; }
        var payment = OriginalConstructionRules.TryDebitUpfront(Resources, SmithyPrice); if (!payment.Accepted) { Log(MissingResources(SmithyPrice)); return null; }
        Book(LedgerKind.Build, Rules.PlayerSlot, Resources, payment.Balances); SetResources(payment.Balances); var smithy = PlaceIndex(SmithyTemplate, cell, true); Log("Кузница строится."); return smithy;
    }

    // ---- the work ----
    /// <summary>The kind makes sense for the people of the owner: they have such troops or can get them.</summary>
    public bool KnowsUpgrade(int owner, UpgradeKind kind)
    {
        if (!Rules.Smithy) return false;
        var plain = BranchOf(kind); if (plain is not (UpgradeBranch.Horse or UpgradeBranch.Siege)) return true;
        if (UpgradeLevel(owner, kind) > 0 || Actors.Any(a => a.Alive && a.Record[3] == owner && BranchOf(a) == plain)) return true;
        var tree = TreeOf(owner); if (tree.Length == 0) return false;
        if (_aiContexts.TryGetValue(owner, out var context) && context.Army == 1) return plain == UpgradeBranch.Horse;
        return plain == UpgradeBranch.Horse ? Actors.Any(a => a.Alive && a.Index02 == 22 && a.Record[3] == owner) || OriginalTechRules.Available(tree, 22) : OriginalTechRules.Available(tree, 16) || OriginalTechRules.Available(tree, 26);
    }
    /// <summary>The kind stands in the queue of one of the smithies of the owner.</summary>
    public bool Forging(int owner, UpgradeKind kind) => Actors.Any(a => a.Forge != null && a.Alive && a.Record[3] == owner && Array.IndexOf(a.Forge, (byte)kind) >= 0);
    /// <summary>The queue of a smithy, the work of the first in seconds and its whole time.</summary>
    public (UpgradeKind[] Queue, double Done, double Whole) ForgeWork(SkirmishActor smithy)
    {
        var queue = (smithy.Forge ?? []).Where(k => k != 0xff).Select(k => (UpgradeKind)k).ToArray();
        return (queue, smithy.ForgeDone, queue.Length == 0 ? 0 : UpgradeCost(queue[0], UpgradeLevel(smithy.Record[3], queue[0]) + 1).Seconds);
    }
    /// <summary>The next level of the kind may be ordered here; money is another matter.</summary>
    public bool CanForge(SkirmishActor smithy, UpgradeKind kind)
    {
        int owner = smithy.Record[3];
        return Rules.Smithy && (int)kind < UpgradeKinds && KnowsUpgrade(owner, kind) && UpgradeLevel(owner, kind) < MaxLevel(kind) && !Forging(owner, kind) && (smithy.Forge == null || smithy.Forge[^1] == 0xff);
    }
    /// <summary>The order of the player: the level is paid for now and waits for its turn.</summary>
    public bool Forge(SkirmishActor smithy, UpgradeKind kind)
    {
        LogOrder("Forge", [smithy.Id], (int)kind);
        if (Paused || Outcome != "" || smithy.Team != 0 || !IsSmithy(smithy) || !CanForge(smithy, kind)) return false;
        var price = UpgradeCost(kind, UpgradeLevel(smithy.Record[3], kind) + 1).Price; var payment = OriginalConstructionRules.TryDebitUpfront(Resources, price);
        if (!payment.Accepted) { Log(MissingResources(price)); return false; }
        Book(LedgerKind.Research, smithy.Record[3], Resources, payment.Balances); SetResources(payment.Balances); QueueForge(smithy, kind); return true;
    }
    private static void QueueForge(SkirmishActor smithy, UpgradeKind kind)
    {
        if (smithy.Forge == null) { smithy.Forge = new byte[ForgeQueue]; Array.Fill(smithy.Forge, (byte)0xff); }
        int place = Array.IndexOf(smithy.Forge, (byte)0xff); if (place == 0) smithy.ForgeDone = 0; smithy.Forge[place] = (byte)kind;
    }
    /// <summary>The player takes an order of the queue back: the whole price returns.</summary>
    public bool CancelForge(SkirmishActor smithy, int place)
    {
        LogOrder("CancelForge", [smithy.Id], place);
        if (Paused || Outcome != "" || smithy.Team != 0 || smithy.Forge is not { } queue || place is < 0 or >= ForgeQueue || queue[place] == 0xff) return false;
        var kind = (UpgradeKind)queue[place]; var price = UpgradeCost(kind, UpgradeLevel(smithy.Record[3], kind) + 1).Price; var have = Resources;
        var back = new ResourceQuad(have.First + price.First, have.Second + price.Second, have.Third + price.Third, have.Fourth); Book(LedgerKind.Research, smithy.Record[3], have, back); SetResources(back); DropForge(smithy, place); return true;
    }
    private static void DropForge(SkirmishActor smithy, int place)
    {
        var queue = smithy.Forge!; Array.Copy(queue, place + 1, queue, place, ForgeQueue - 1 - place); queue[^1] = 0xff; if (place == 0) smithy.ForgeDone = 0;
    }

    /// <summary>One update of the world: the smiths work, the wounds of the infantry heal, the weapons of new soldiers and of those who have changed sides are those of their people.</summary>
    private void StepSmithies(double dt)
    {
        if (!Rules.Smithy) return;
        if (_smithy == null) { _smithy = new byte[SmithyOwners * UpgradeKinds]; ArmAi(); }
        ArmHordeAtHome(); bool hordeBlocked = Horde && HordeWorkBlocked(Rules.HordeSlot); // C166
        if (FastTick)   // G196: check if any smithy upgrade is active; if none, only step forging structures
        {
            bool anyUpgrade = false;
            for (int i = 0; i < _smithy.Length; i++) if (_smithy[i] != 0) { anyUpgrade = true; break; }
            if (!anyUpgrade)
            {
                var structs = StaticStructures();
                for (int i = 0; i < structs.Count; i++)
                {
                    var a = structs[i];
                    if (!a.Alive || a.Forge == null || a.Forge[0] == 0xff || !a.Standing) continue;
                    int owner = a.Record[3];
                    if (hordeBlocked && owner == Rules.HordeSlot) continue;
                    var kind = (UpgradeKind)a.Forge[0]; a.ForgeDone += dt * WorkSpeed(a);
                    if (a.ForgeDone < UpgradeCost(kind, UpgradeLevel(owner, kind) + 1).Seconds && !(a.Team == 0 && Cheat(SkirmishCheats.FastUnits))) continue;
                    SetUpgrade(owner, kind, UpgradeLevel(owner, kind) + 1); DropForge(a, 0);
                    if (a.Team == 0) Log($"Кузница: {UpgradeName(kind)}{(MaxLevel(kind) > 1 ? $", уровень {UpgradeLevel(owner, kind)}" : "")}.");
                }
                return;
            }
        }
        for (int idx = 0; idx < Actors.Count; idx++)
        {
            var a = Actors[idx];
            if (!a.Alive) continue; int owner = a.Record[3];
            if (a.Forge != null && a.Forge[0] != 0xff && a.Standing)
            {
                if (hordeBlocked && owner == Rules.HordeSlot) continue; // C166: paid work waits for a replacement home.
                var kind = (UpgradeKind)a.Forge[0]; a.ForgeDone += dt * WorkSpeed(a);
                if (a.ForgeDone < UpgradeCost(kind, UpgradeLevel(owner, kind) + 1).Seconds && !(a.Team == 0 && Cheat(SkirmishCheats.FastUnits))) continue;
                SetUpgrade(owner, kind, UpgradeLevel(owner, kind) + 1); DropForge(a, 0);
                if (a.Team == 0) Log($"Кузница: {UpgradeName(kind)}{(MaxLevel(kind) > 1 ? $", уровень {UpgradeLevel(owner, kind)}" : "")}.");
                continue;
            }
            if (a.Structure || BranchOf(a) is not { } branch) continue;
            byte tuned = (byte)(branch == UpgradeBranch.Archers ? UpgradeLevel(owner, UpgradeKind.ArchersReach) : branch == UpgradeBranch.Horse ? 2 * UpgradeLevel(owner, UpgradeKind.HorseSpeed) : 0);
            if (tuned != a.Tuned) Tune(a, tuned);
            if (branch == UpgradeBranch.Foot && a.Target == 0 && a.Health < a.MaxHealth && ((_globalTick + a.Id) & (Rules.Balance > 0 ? 31u : 63u)) == 0 && UpgradeLevel(owner, UpgradeKind.FootBandage) > 0) a.Health++;
        }
    }
    /// <summary>The template of a unit with the bow or the horse of its people: the reach DAT[72], the speeds DAT[58..5F].</summary>
    private static void Tune(SkirmishActor unit, byte tuned)
    {
        var made = Convert.FromHexString(unit.Template.RawRecordHex); unit.Tuned = tuned;
        if ((tuned & 1) != 0) made[0x72]++;
        if ((tuned & 2) != 0) for (int k = 0x58; k < 0x60; k++) if (made[k] is > 0 and < 0x30) made[k] += (byte)((made[k] + 2) / 4);
        unit.Parameters = made;
    }

    // ---- the blows ----
    /// <summary>After a blow of <paramref name="owner"/> with the weapon of <paramref name="by"/> on somebody who had the health <paramref name="before"/>: the attack less the armour is the chance that it counts twice, the armour less the
    /// attack that it does nothing. Equal levels take no random number. The fire that burns on is nobody's blow.</summary>
    private void ForgedBlow(int owner, UpgradeBranch? by, SkirmishActor? victim, int before, bool through = false)
    {
        GradedBlow(victim, before); if (!Rules.Smithy || _smithy == null || victim == null || before <= 0) return;
        int lost = before - victim.Health; if (lost <= 0) return;
        int attack = by is { } arm ? UpgradeLevel(owner, (UpgradeKind)arm) : 0, foe = victim.Record[3];
        int armour = through ? 0 : victim.Structure ? UpgradeLevel(foe, UpgradeKind.Walls) : BranchOf(victim) is { } branch ? UpgradeLevel(foe, (UpgradeKind)((int)UpgradeKind.ArchersArmour + (int)branch)) : 0;
        int net = attack - armour; if (net == 0 || net > 0 && !victim.Alive) return;
        if (_terrainCatalog.NextRandomByte() * 100 >= (net > 0 ? AttackStep * net : -(victim.Structure ? WallsStep : ArmourStep) * net) * 256) return;
        victim.Health = net > 0 ? before - 2 * lost : before;
    }
    /// <summary>How much of a blow counts on the average between these two (<see cref="ForgedBlow"/>): 1 without the smithy or with equal levels.</summary>
    public double ForgeShare(SkirmishActor by, SkirmishActor victim)
    {
        if (!Rules.Smithy || _smithy == null) return 1;
        int attack = by.Structure || BranchOf(by) is not { } arm ? 0 : UpgradeLevel(by.Record[3], (UpgradeKind)arm);
        int armour = victim.Structure ? UpgradeLevel(victim.Record[3], UpgradeKind.Walls) : BranchOf(victim) is { } branch ? UpgradeLevel(victim.Record[3], (UpgradeKind)((int)UpgradeKind.ArchersArmour + (int)branch)) : 0;
        int net = attack - armour; return net >= 0 ? 1 + AttackStep * net / 100.0 : Math.Max(0.01, 1 + (victim.Structure ? WallsStep : ArmourStep) * net / 100.0);
    }
    /// <summary>The shooter for the scatter of 9A1B: with «Точная наводка» the machine aims like one of a much greater experience.</summary>
    private byte[] AimOf(SkirmishActor shooter, byte accuracy)
    {
        if (UpgradeLevel(shooter.Record[3], UpgradeKind.SiegeAim) == 0) return shooter.Record;
        var steady = shooter.Record.ToArray(); steady[0x16] = (byte)Math.Max(steady[0x16], Math.Min(steady[0x16] + AimExperience, (15 - accuracy) * 16 + 15)); return steady;
    }

    // ---- the campaign ----
    /// <summary>The levels of the player, which go with his leader to the next map.</summary>
    public byte[] SmithyState() => _smithy?.AsSpan(Rules.PlayerSlot * UpgradeKinds, UpgradeKinds).ToArray() ?? new byte[UpgradeKinds];
    /// <summary>The leader brings what his people have learned elsewhere; what they know here already stays.</summary>
    public void TakeSmithyState(byte[] levels)
    {
        if (!Rules.Smithy || levels.All(l => l == 0)) return;
        LogOrder("Smithy", null, levels.Select(l => (int)l).ToArray());
        if (_smithy == null) { _smithy = new byte[SmithyOwners * UpgradeKinds]; ArmAi(); }
        for (int k = 0; k < Math.Min(levels.Length, UpgradeKinds); k++) SetUpgrade(Rules.PlayerSlot, (UpgradeKind)k, Math.Max(levels[k], UpgradeLevel(Rules.PlayerSlot, (UpgradeKind)k)));
    }

    /// <summary>The leader is back: what he has learned elsewhere is no longer made here, and its price returns. <paramref name="before"/>: the levels of this map before he brought the others.</summary>
    public void DropOutrun(byte[] before)
    {
        if (!Rules.Smithy && !Rules.Skills) return; int me = Rules.PlayerSlot; bool Raised(byte k) => k < before.Length && UpgradeLevel(me, (UpgradeKind)k) > before[k];
        var smithies = Actors.Where(a => a is { Team: 0, Alive: true, Forge: not null } && a.Forge.Any(Raised)).ToList(); var houses = Actors.Where(a => a is { Team: 0, Alive: true } && LessonOf(a) is { } kind && HasLearned(me, kind)).ToList();
        if (smithies.Count + houses.Count == 0) return; LogOrder("Outrun", null, before.Select(l => (int)l).ToArray()); var have = Resources; var back = have;
        void Return(ResourceQuad price) => back = new(back.First + price.First, back.Second + price.Second, back.Third + price.Third, back.Fourth);
        foreach (var a in smithies) for (int k = ForgeQueue - 1; k >= 0; k--) if (a.Forge![k] is var kind && Raised(kind)) { Return(UpgradeCost((UpgradeKind)kind, before[kind] + 1).Price); DropForge(a, k); }
        foreach (var a in houses) { Return(SkillPrice(LessonOf(a)!.Value)); a.Lesson = 0; }
        Book(LedgerKind.Research, me, have, back); SetResources(back);
    }

    // ---- the AI ----
    /// <summary>The settlements of the later maps have had time to forge before the leader comes: a level from the 5th map, two from the 9th.</summary>
    private void ArmAi()
    {
        if (Level < 5) return;
        foreach (int slot in AiSlots) // C166: the horde receives the same prehistory once its tent or castle stands.
            if (!(HordeForge && slot == Rules.HordeSlot))
                for (var k = UpgradeKind.ArchersAttack; k <= UpgradeKind.Walls; k++) SetUpgrade(slot, k, (Level - 1) / 4);
    }
    /// <summary>How far the AI goes: one level on the first maps, all three from the 6th.</summary>
    private int AiForgeLimit => Math.Min(3, 1 + Level / 3);
    private bool IsAiForge(SkirmishActor a) => HordeTentWork(a.Record[3]) ? HordeTent(a) : a.Smithy ? IsSmithy(a) : a.Source.TemplateFile == "ARMY__01.DAT" && a.Source.TemplateIndex == 3 && a is { Standing: true, ConstructionRemaining: <= 0 };   // C166: before a castle, the tent replaces the ordinary horde's barracks forge.
    /// <summary>The strong AI builds its smithy (the second laboratory it lays) and forges what its army has most of, as long as the stores are far from empty.</summary>
    private void ForgeAi(int slot)
    {
        if (!Rules.Smithy || HordeWorkBlocked(slot) || _aiBlocks[slot] is not { } ai) return; // C166
        foreach (var b in Actors) if (b.Index02 == SmithyTemplate && b.Record[3] == slot && b is { Alive: true, Smithy: false, ConstructionRemaining: > 0 } && HasLab(slot)) SmithyOfAi(b, slot);
        if (((_globalTick + slot * 16 + 64) & 127) != 0 || ai[0x1a02] == 0 && AiResources(slot).Third < 1500) return;   // without a gold mine the last gold is for the mine (TidyOrders)
        if (_participants[slot][0] == 2 && KnowsSmithy(slot) && KnowsBuilding(SmithyTemplate, slot) && AiResources(slot) is { First: > 200, Second: > 300, Third: > 500, Fourth: >= 6 })
            if ((!HasLab(slot) || !Actors.Any(a => a.Alive && a.Smithy && a.Record[3] == slot)) && SmithyPlace(slot) is { } cell)
                OriginalAiMilitary.Request(ai, OriginalAiMilitary.Orders, 3, StrongKey + 4, 0xc4, (byte)cell.X, (byte)cell.Y, (byte)cell.X, (byte)cell.Y, SmithyTemplate | 2u << 8);
        if (Actors.FirstOrDefault(a => a.Record[3] == slot && IsAiForge(a) && (a.Forge == null || a.Forge[0] == 0xff)) is not { } forge) return;
        var army = new int[UpgradeBranches]; int houses = 0;
        foreach (var a in Actors) if (a.Alive && a.Record[3] == slot) { if (a.Structure) houses++; else if (BranchOf(a) is { } branch) army[(int)branch]++; }
        UpgradeKind? best = null; float worth = 0;
        for (var kind = UpgradeKind.ArchersAttack; kind <= UpgradeKind.Training; kind++)
        {
            int level = UpgradeLevel(slot, kind); if (level >= AiForgeLimit || !CanForge(forge, kind)) continue;
            int men = BranchOf(kind) is { } b ? army[(int)b] : 0;
            float score = IsAttack(kind) ? men : IsArmour(kind) ? men * .9f : kind == UpgradeKind.Walls ? houses * .3f : kind == UpgradeKind.Training ? army.Sum() * .3f : men * (b2(kind) > 0 ? .8f : 0);
            score /= 1 + level; if (men < 3 && BranchOf(kind) != null || score <= worth) continue;
            worth = score; best = kind;
        }
        int b2(UpgradeKind special) => UpgradeLevel(slot, (UpgradeKind)BranchOf(special)!.Value);   // the special ones after the first level of the weapon
        if (best is not { } chosen) return;
        var price = UpgradeCost(chosen, UpgradeLevel(slot, chosen) + 1).Price; var have = AiResources(slot);
        if (have.First < price.First + 100 || have.Second < price.Second + 150 || have.Third < price.Third + 400) return;
        var rest = new ResourceQuad(have.First - price.First, have.Second - price.Second, have.Third - price.Third, have.Fourth); Book(LedgerKind.Research, slot, have, rest); SetAiResources(slot, rest); QueueForge(forge, chosen);
    }
    /// <summary>The nearest free place to the castle, and not right at its door.</summary>
    private Vector2I? SmithyPlace(int slot)
    {
        if (Actors.Find(a => a.Alive && a.Index02 == 2 && a.Record[3] == slot) is not { } castle) return null;
        for (int r = 5; r <= 18; r++) for (int y = -r; y <= r; y++) for (int x = -r; x <= r; x += Math.Abs(y) == r ? 1 : 2 * r)
            if (Free(SmithyTemplate, slot, castle.Cell + new Vector2I(x, y))) return castle.Cell + new Vector2I(x, y);
        return null;
    }
    private bool HasLab(int slot) => Actors.Any(a => a.Index02 == SmithyTemplate && a.Record[3] == slot && a is { Smithy: false, Standing: true, ConstructionRemaining: <= 0 });
    /// <summary>The laboratory the AI has begun beside its first one becomes a smithy; it pays the difference like the player.</summary>
    private void SmithyOfAi(SkirmishActor site, int slot)
    {
        if (Actors.Any(a => a.Alive && a.Smithy && a.Record[3] == slot)) return;
        ResourceQuad paid = Price(TemplateOf(SmithyTemplate)), price = SmithyPrice, have = AiResources(slot); uint First = price.First - paid.First, Second = price.Second - paid.Second, Third = price.Third - paid.Third;
        if (have.First < First || have.Second < Second || have.Third < Third) return;
        var rest = new ResourceQuad(have.First - First, have.Second - Second, have.Third - Third, have.Fourth); Book(LedgerKind.Build, slot, have, rest); SetAiResources(slot, rest); site.Smithy = true;
    }
}
