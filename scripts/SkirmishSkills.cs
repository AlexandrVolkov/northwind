using System.Buffers.Binary;
using Godot;
namespace Northwind;

/// <summary>The skills of the troops. The order is part of the saves: new kinds go to the end.</summary>
public enum SkillKind : byte { Shields, Volley, Ambush, HeavyBlow, Charge, BurningGround, Grapeshot, PiercingBolt, FieldRepair, Rage, Inspire, March, Raise }
/// <summary>What a shot in the air carries besides itself, or a flame of the burning ground (<see cref="Left"/>: seconds): see <see cref="Skirmish.UseSkill"/>.</summary>
public sealed class SkillShot
{
    public SkillKind Kind { get; init; }
    /// <summary>Ambush: the halves of the damage; the others: the rank (1..3) of the shooter.</summary>
    public int Power { get; init; }
    public Vector2I From { get; init; }
    public Vector2I To { get; init; }
    public double Left { get; set; }
}

/// <summary>The skills (NOT the original's, asked for by the user, 27.12; <see cref="SkirmishRules.Skills"/>, off in the port; docs/remake.md, «Умения»). A people learns a skill once, for gold, where such men are trained; every man has it in
/// three ranks by his own experience. A man has one skill at most that is recharged, so its state lies in the actor. The numbers without a remark in docs/remake.md are the user's.</summary>
public sealed partial class Skirmish
{
    public const int SkillKinds = 10;
    private const int SkillOwners = 32;
    /// <summary>Experience of the second and of the third rank.</summary>
    public const int LessonSeconds = 30;
    public const int SecondRank = 40, ThirdRank = 80;
    /// <summary>Ore and wood for a point of a machine mended in the field.</summary>
    public const uint MendMetal = 3, MendWood = 3;
    private const int BoltReach = 8, RunRest = 36, AmbushRest = 90, VolleyPause = 4;

    /// <summary>What the peoples have learned: 32 participants by <see cref="SkillKinds"/>; null until the first lesson.</summary>
    [ImageDefault] private byte[]? _skills;
    [ImageDefault] private Dictionary<byte[], SkillShot>? _skillShots;
    /// <summary>The cells of the burning ground: the participant who has lit it + 1; null when nothing burns.</summary>
    [ImageDefault] private byte[]? _burning;

    private static readonly SkillKind[] NoSkills = [], Footman = [SkillKind.Shields], Archer = [SkillKind.Volley, SkillKind.Ambush], Knight = [SkillKind.HeavyBlow], Rider = [SkillKind.Charge],
        Burner = [SkillKind.BurningGround], Catapult = [SkillKind.Grapeshot], Ballista = [SkillKind.PiercingBolt], Hand = [SkillKind.FieldRepair], Moor = [SkillKind.Rage];
    public static SkillKind[] SkillsOf(SkirmishActor actor) => (actor.Source.TemplateFile, actor.Source.TemplateIndex) switch
    {
        ("ARMY__02.DAT", 0) or ("ARMY__01.DAT", 0) => Footman, ("ARMY__02.DAT", 1) or ("ARMY__01.DAT", 1) => Archer, ("ARMY__02.DAT", 18) => Knight, ("ARMY__02.DAT", 21) or ("ARMY__01.DAT", 7) => Rider,
        ("ARMY__02.DAT", 17) or ("ARMY__01.DAT", 12) => Burner, ("ARMY__02.DAT", 16) => Catapult, ("ARMY__02.DAT", 26) => Ballista, ("ARMY__02.DAT", 8 or 10 or 11) or ("ARMY__01.DAT", 15 or 16 or 17) => Hand, ("ARMY__01.DAT", 5) => Moor, _ => NoSkills,
    };
    public static bool HasSkill(SkirmishActor actor, SkillKind kind) => IsGift(kind) ? actor.Hero && actor.Team == 0 : Array.IndexOf(SkillsOf(actor), kind) >= 0;
    /// <summary>The template of ARMY__02 the skill belongs to; −1: the Moor, whom only the horde trains.</summary>
    public static int SkillTemplate(SkillKind kind) => kind switch { SkillKind.Shields => 0, SkillKind.Volley or SkillKind.Ambush => 1, SkillKind.HeavyBlow => 18, SkillKind.Charge => 21, SkillKind.BurningGround => 17, SkillKind.Grapeshot => 16, SkillKind.PiercingBolt => 26, SkillKind.FieldRepair => 10, _ => -1 };
    /// <summary>Works by itself and has no button.</summary>
    public static bool SkillPassive(SkillKind kind) => kind is SkillKind.Ambush or SkillKind.Charge or SkillKind.Rage;
    /// <summary>May be left to the man himself.</summary>
    public static bool SkillHasAuto(SkillKind kind) => kind is SkillKind.Shields or SkillKind.Volley or SkillKind.HeavyBlow or SkillKind.Grapeshot or SkillKind.PiercingBolt;
    /// <summary>Asks for a place or for an object.</summary>
    public static bool SkillAims(SkillKind kind) => kind is SkillKind.BurningGround or SkillKind.FieldRepair;
    public static string SkillName(SkillKind kind) => kind switch
    {
        SkillKind.Shields => "Сомкнуть щиты", SkillKind.Volley => "Залп", SkillKind.Ambush => "Засада", SkillKind.HeavyBlow => "Тяжёлый удар", SkillKind.Charge => "Натиск", SkillKind.BurningGround => "Горящая земля",
        SkillKind.Grapeshot => "Дробь", SkillKind.PiercingBolt => "Сквозной болт", SkillKind.FieldRepair => "Полевая починка", SkillKind.Inspire => "Воодушевить", SkillKind.March => "Быстрый марш", SkillKind.Raise => "Поднять раненых", _ => "Ярость",
    };
    public static string SkillOwner(SkillKind kind) => kind switch
    {
        SkillKind.Shields => "Ополченец", SkillKind.Volley or SkillKind.Ambush => "Лучник", SkillKind.HeavyBlow => "Рыцарь", SkillKind.Charge => "Всадник", SkillKind.BurningGround => "Поджигатель",
        SkillKind.Grapeshot => "Катапульта", SkillKind.PiercingBolt => "Баллиста", SkillKind.FieldRepair => "Рабочий", >= SkillKind.Inspire => "Предводитель", _ => "Мавр",
    };
    /// <summary>What the skill does at the rank, in a line.</summary>
    public string SkillText(SkillKind kind, int rank) => kind switch
    {
        >= SkillKind.Inspire => GiftText(kind, rank),
        SkillKind.Shields => $"{ShieldSeconds(rank)} с бьёт {(Rules.Balance > 0 ? "на четверть" : "вдвое")} слабее, половина ударов и стрел ему не вредит", SkillKind.Volley => $"{2 + rank} {(rank == 3 ? "стрел" : "стрелы")} подряд по одной цели",
        SkillKind.Ambush => $"Первый выстрел из леса сильнее в {AmbushHalves(rank) / 2f:0.#} раза", SkillKind.HeavyBlow => $"Удар сильнее в {HeavyHalves(rank) / 2f:0.#} раза, броня не спасает", SkillKind.Charge => $"После разбега в {RunCells(rank)} {(rank == 3 ? "клетки" : "клеток")} первый удар втрое сильнее",
        SkillKind.BurningGround => $"Место горит {4 + 2 * rank} с и не пускает врага, жжёт и своих", SkillKind.Grapeshot => $"Россыпь {2 + rank}×{2 + rank} клеток: по людям; зданиям почти не вредит", SkillKind.PiercingBolt => rank == 3 ? "Пробивает 4 цели на одной линии" : $"Пробивает {1 + rank} цели на одной линии",
        SkillKind.FieldRepair => $"Чинит катапульту или баллисту: {MendSeconds(rank):0.##} с, {MendMetal} металла и {MendWood} дерева за единицу", _ => $"При здоровье 50 % и ниже {RageSeconds:0} с бьёт чаще в {1.25 + .25 * rank:0.##} раза",
    };
    /// <summary>The gold for the lesson.</summary>
    public static ResourceQuad SkillPrice(SkillKind kind) => new(0, 0, kind switch { SkillKind.FieldRepair => 100, SkillKind.Shields => 150, SkillKind.Volley or SkillKind.Ambush => 200, SkillKind.HeavyBlow or SkillKind.Grapeshot or SkillKind.PiercingBolt => 300, _ => 250 }, 0);
    /// <summary>Seconds until the skill is ready again: after its use, that of the shields after their end.</summary>
    public double SkillPause(SkillKind kind, int rank) => kind switch
    {
        >= SkillKind.Inspire => GiftPause(kind, rank),
        SkillKind.Shields => 20, SkillKind.Volley => rank switch { 1 => 20, 2 => 17, _ => 15 }, SkillKind.HeavyBlow => rank switch { 1 => 10, 2 => 8, _ => 5 }, SkillKind.BurningGround => Rules.Balance > 0 ? 20 : 10,
        SkillKind.Grapeshot or SkillKind.PiercingBolt => 35 - 5 * rank, _ => 0,
    };
    /// <summary>The heavy blow in halves of a plain one.</summary>
    private int HeavyHalves(int rank) => Rules.Balance > 0 ? rank switch { 1 => 3, 2 => 4, _ => 6 } : 2 + 2 * rank;
    private static int ShieldSeconds(int rank) => 6 + 2 * rank;
    private static int AmbushHalves(int rank) => 3 + rank;
    private static int RunCells(int rank) => 7 - rank;
    private static double MendSeconds(int rank) => rank switch { 1 => 3, 2 => 2, _ => 1.5 };
    public double RageSeconds => Rules.Balance > 0 ? 8 : 5;
    /// <summary>1..3 by the man's own experience.</summary>
    public static int SkillRank(SkirmishActor actor) => (sbyte)actor.Record[0x16] switch { >= ThirdRank => 3, >= SecondRank => 2, _ => 1 };

    // ---- the lesson ----
    public bool HasLearned(int owner, SkillKind kind) => IsGift(kind) ? Rules.HeroSkills && owner == Rules.PlayerSlot && GiftRank(kind) > 0 : _skills != null && owner is >= 0 and < SkillOwners && _skills[owner * SkillKinds + (int)kind] != 0;
    private void Teach(int owner, SkillKind kind) => (_skills ??= new byte[SkillOwners * SkillKinds])[owner * SkillKinds + (int)kind] = 1;
    internal void TeachForTest(int owner, SkillKind kind) => Teach(owner, kind);
    internal void GiveAiForTest(int slot, uint gold) => SetAiResources(slot, new(3000, 3000, gold, 30));
    private bool Can(SkirmishActor actor, SkillKind kind) => Rules.Skills && HasSkill(actor, kind) && HasLearned(actor.Record[3], kind);
    /// <summary>The building trains the men of this skill: the castle, the barracks, the stable, the factory of either people.</summary>
    public static bool Teaches(SkirmishActor house, SkillKind kind) => kind switch
    {
        SkillKind.FieldRepair => (house.Source.TemplateFile, house.Source.TemplateIndex) is ("ARMY__02.DAT", 2) or ("ARMY__01.DAT", 2 or 18),
        SkillKind.Charge => (house.Source.TemplateFile, house.Source.TemplateIndex) is ("ARMY__02.DAT", 22) or ("ARMY__01.DAT", 14),
        SkillKind.Grapeshot or SkillKind.PiercingBolt => (house.Source.TemplateFile, house.Source.TemplateIndex) is ("ARMY__02.DAT", 15) or ("ARMY__01.DAT", 6),
        _ => (house.Source.TemplateFile, house.Source.TemplateIndex) is ("ARMY__02.DAT", 3) or ("ARMY__01.DAT", 3),
    };
    /// <summary>The people has such men or can train them.</summary>
    public bool KnowsSkill(int owner, SkillKind kind)
    {
        if (!Rules.Skills) return false; if (Actors.Any(a => a.Alive && a.Record[3] == owner && HasSkill(a, kind))) return true;
        int template = SkillTemplate(kind); if (template is 0 or 10) return true; var tree = TreeOf(owner);
        return template > 0 && tree.Length > 0 && OriginalTechRules.Available(tree, (byte)template);
    }
    /// <summary>The order of the player: the skill is paid for and known after <see cref="LessonSeconds"/>; a house teaches one at a time.</summary>
    public bool Learn(SkirmishActor house, SkillKind kind)
    {
        LogOrder("Learn", [house.Id], (int)kind);
        if (Paused || Outcome != "" || !Rules.Skills || (int)kind >= SkillKinds || house.Team != 0 || house is not { Standing: true, ConstructionRemaining: <= 0 } || !Teaches(house, kind) || !KnowsSkill(house.Record[3], kind) || HasLearned(house.Record[3], kind) || house.Lesson != 0 || Learning(house.Record[3], kind)) return false;
        var payment = OriginalConstructionRules.TryDebitUpfront(Resources, SkillPrice(kind)); if (!payment.Accepted) { Log(MissingResources(SkillPrice(kind))); return false; }
        Book(LedgerKind.Research, house.Record[3], Resources, payment.Balances); SetResources(payment.Balances); BeginLesson(house, kind); return true;
    }
    /// <summary>The lesson is broken off, the gold comes back.</summary>
    public bool CancelLesson(SkirmishActor house)
    {
        LogOrder("LearnCancel", [house.Id]); if (Paused || Outcome != "" || house.Team != 0 || LessonOf(house) is not { } kind) return false;
        var back = Resources with { Third = Resources.Third + SkillPrice(kind).Third }; Book(LedgerKind.Research, house.Record[3], Resources, back); SetResources(back); house.Lesson = 0; return true;
    }
    /// <summary>What is being learned in the house, and the seconds of it that have passed.</summary>
    public static SkillKind? LessonOf(SkirmishActor house) => house.Lesson == 0 ? null : (SkillKind)(house.Lesson - 1);
    /// <summary>The people is learning it somewhere.</summary>
    public bool Learning(int owner, SkillKind kind) => Actors.Any(a => a.Lesson == (int)kind + 1 && a.LessonOwner == owner && a.Alive);
    private static void BeginLesson(SkirmishActor house, SkillKind kind) { house.Lesson = (byte)(kind + 1); house.LessonDone = 0; house.LessonOwner = house.Record[3]; }
    /// <summary>The lessons go on; a house that has fallen or been taken teaches no longer.</summary>
    private void StepLessons(double dt)
    {
        for (int i = 0; i < Actors.Count; i++)
        {
            var house = Actors[i]; if (house.Lesson == 0) continue; int owner = house.LessonOwner; if (!house.Standing || house.Record[3] != owner) { house.Lesson = 0; continue; }
            if (HordeWorkBlocked(owner)) continue; // C166: keep paid lessons until a home is available again.
            house.LessonDone += dt * MillSpeed(house.Record[3]); if (house.LessonDone < LessonSeconds && !(house.Team == 0 && Cheat(SkirmishCheats.FastUnits))) continue;
            var kind = (SkillKind)(house.Lesson - 1); house.Lesson = 0; Teach(owner, kind); if (house.Team == 0) Log($"Изучено умение «{SkillName(kind)}».");
        }
    }
    /// <summary>What the player's people has learned: it goes with his leader to the next map.</summary>
    public byte[] SkillState() => _skills?.AsSpan(Rules.PlayerSlot * SkillKinds, SkillKinds).ToArray() ?? new byte[SkillKinds];
    public void TakeSkillState(byte[] known)
    {
        if (!Rules.Skills || known.All(k => k == 0)) return;
        LogOrder("Skills", null, known.Select(k => (int)k).ToArray()); for (int k = 0; k < Math.Min(known.Length, SkillKinds); k++) if (known[k] != 0) Teach(Rules.PlayerSlot, (SkillKind)k);
    }

    // ---- the orders ----
    /// <summary>The skill can be used now: learned, recharged and not at work.</summary>
    public bool SkillReady(SkirmishActor actor, SkillKind kind) => actor.Alive && Can(actor, kind) && (IsGift(kind) ? GiftWait(kind) <= 0 && GiftLeft(kind) <= 0 : actor.SkillWait <= 0 && actor.SkillLeft <= 0);
    /// <summary>The order of the player. The shields close at once; the next blow or shot is a heavy blow, a volley, a grapeshot, a piercing bolt; one arsonist, the nearest that is ready, sets fire to the place; the workers mend the machine.</summary>
    public int UseSkill(IEnumerable<uint> ids, SkillKind kind, Vector2I cell = default, uint target = 0)
    {
        var list = ids.ToArray(); LogOrder("Skill", list, (int)kind, cell.X, cell.Y, (int)target);
        if (Paused || Outcome != "" || !Rules.Skills || SkillPassive(kind)) return 0;
        var men = list.Distinct().Select(Find).OfType<SkirmishActor>().Where(a => a.Team == 0 && TakesOrders(a) && SkillReady(a, kind)).ToList(); if (IsGift(kind)) return UseGift(men.FirstOrDefault(), kind);
        if (kind == SkillKind.BurningGround)
        {
            if (!Inside(cell) || men.OrderBy(a => Far(a.Cell, cell)).ThenBy(a => a.Id).FirstOrDefault() is not { } one) return 0;
            EndErrand(one); one.SkillPoint = cell; if (!Within(one.Cell, cell, one.Parameters[0x72])) SendTo(one, cell); return 1;
        }
        if (kind == SkillKind.FieldRepair)
        {
            if (Find(target) is not { } machine || !Mendable(machine)) return 0;
            foreach (var a in men) { EndErrand(a); a.Mending = target; a.SkillClock = 0; if (Far(a.Cell, machine.Cell) > 2) SendTo(a, machine.Cell); else Stand(a); }
            return men.Count;
        }
        foreach (var a in men) if (kind == SkillKind.Shields) { a.SkillLeft = ShieldSeconds(SkillRank(a)); SkillSound(1, a.Position); } else a.SkillAsked = true;
        return men.Count;
    }
    /// <summary>Whether the men use the skill by themselves.</summary>
    public bool SetSkillAuto(IEnumerable<uint> ids, SkillKind kind, bool on)
    {
        var list = ids.ToArray(); LogOrder("SkillAuto", list, (int)kind, on ? 1 : 0); if (Paused || Outcome != "" || !Rules.Skills || !SkillHasAuto(kind)) return false;
        var men = list.Select(Find).OfType<SkirmishActor>().Where(a => a.Team == 0 && HasSkill(a, kind)).ToList(); foreach (var a in men) a.SkillByOrder = !on; return men.Count > 0;
    }
    /// <summary>A damaged machine of the player.</summary>
    public static bool Mendable(SkirmishActor a) => a is { Team: 0, Alive: true, Index02: 16 or 26 } && a.Health < a.MaxHealth;
    private static int Far(Vector2I a, Vector2I b) => Math.Max(Math.Abs(a.X - b.X), Math.Abs(a.Y - b.Y));
    /// <summary>The walk to the place of the skill, inside an order or an update: no order of the journal.</summary>
    private void SendTo(SkirmishActor actor, Vector2I cell) { bool inTick = _inTick; _inTick = true; try { Move([actor.Id], cell); } finally { _inTick = inTick; } }
    private static void Stand(SkirmishActor a) { a.Target = 0; a.Goal = null; a.ResumeGoal = null; a.LastJob = null; WriteOrder(a, 0x40); }
    private static void EndErrand(SkirmishActor a) { a.SkillPoint = null; a.Mending = 0; a.Holding = false; a.Withdraws = null; }
    /// <summary>Another order of the player takes the man away from the fire he was going to light or the machine he mends.</summary>
    private void EndErrands(string op, IEnumerable<uint>? ids, int[] ints)
    {
        if (!Rules.Skills) return;
        if (op is "SquadMove" or "SquadAttack" or "SquadTimber" or "SquadMine" or "SquadCapture" or "SquadIdle") { foreach (var a in SquadMembers((byte)ints[0])) { a.SkillPoint = null; a.Mending = 0; } }
        else if (op is "Move" or "Attack" or "Stop" or "Hold" or "GatherTimber" or "WorkMine" or "CarryLoad" or "OrderCapture" or "OrderLeaderBuild" or "OrderDig" && ids != null) foreach (uint id in ids) if (Find(id) is { } a) { a.SkillPoint = null; a.Mending = 0; }
    }

    // ---- an update ----
    private void StepSkills(double dt)
    {
        if (!Rules.Skills) return; StepLessons(dt); StepGift(dt); if (_skills == null) return;
        if (_skillShots != null && (_globalTick & 63) == 0)
        {
            var flying = new HashSet<byte[]>(Stones, ReferenceEqualityComparer.Instance); foreach (var gone in _skillShots.Keys.Where(r => !flying.Contains(r)).ToList()) _skillShots.Remove(gone);
            if (_burning != null && !_skillShots.Values.Any(IsFlame)) _burning = null;
        }
        if (FastTick)   // G196: skip unit scan when no owner has learned any skill
        {
            bool anySkill = false;
            for (int i = 0; i < _skills.Length; i++) if (_skills[i] != 0) { anySkill = true; break; }
            if (!anySkill) return;
        }
        for (int i = 0; i < Actors.Count; i++)
        {
            var a = Actors[i]; if (!a.Alive || a.Structure || SkillsOf(a) is not { Length: > 0 } kinds) continue;
            using var source = LegendDamageFrom(a.Id); // C167: volley and arson happen before the actor pass.
            if (a.SkillWait > 0) a.SkillWait = Math.Max(0, a.SkillWait - dt);
            if (a.Turncoat) { a.SkillLeft = 0; a.VolleyLeft = 0; continue; }   // a bribed man lies low
            int rank = SkillRank(a), owner = a.Record[3]; bool half = a.Health * 2 <= a.MaxHealth;
            foreach (var kind in kinds)
            {
                if (!HasLearned(owner, kind)) continue;
                switch (kind)
                {
                    case SkillKind.Shields:
                        if (a.SkillLeft > 0) { if ((a.SkillLeft -= dt) <= 0) { a.SkillLeft = 0; a.SkillWait = SkillPause(kind, rank); } }
                        else if (half && !a.SkillByOrder && a.SkillWait <= 0 && (a.Target != 0 || a.Health < (sbyte)a.Record[0x1a])) { a.SkillLeft = ShieldSeconds(rank); SkillSound(1, a.Position); }
                        break;
                    case SkillKind.Rage:
                        if (a.SkillLeft > 0 && (a.SkillLeft = half ? Math.Max(0, a.SkillLeft - dt) : 0) > 0) break;
                        if (!half) a.SkillSpent = false; else if (!a.SkillSpent) { a.SkillSpent = true; a.SkillLeft = RageSeconds; a.SkillClock = 0; SkillSound(14, a.Position); }
                        break;
                    case SkillKind.Volley: if (a.VolleyLeft > 0) StepVolley(a); break;
                    case SkillKind.Ambush:   // ready again outside of the forest, or after five quiet seconds in it
                        if (!InForestCell(a.Cell)) { a.SkillSpent = false; a.QuietUpdates = 0; } else if (a.Target != 0) a.QuietUpdates = 0; else if (a.SkillSpent && ++a.QuietUpdates >= AmbushRest) { a.SkillSpent = false; a.QuietUpdates = 0; }
                        break;
                    case SkillKind.Charge:
                        if (a.RunFrom != a.Cell) { if (a.RunFrom != null) a.RunLength++; a.RunFrom = a.Cell; a.QuietUpdates = 0; } else if (a.RunLength > 0 && ++a.QuietUpdates > RunRest) a.RunLength = 0;
                        break;
                    case SkillKind.BurningGround: StepArsonist(a, rank); break;
                    case SkillKind.FieldRepair: if (a.Mending != 0) StepMending(a, rank, dt); break;
                }
            }
        }
    }
    /// <summary>The Moor in his rage has more turns than the others: half of one, three quarters, a whole one more in every update, but only while he fights where he stands.</summary>
    private bool RageTurn(SkirmishActor actor)
    {
        if (!Rules.Skills || actor.SkillLeft <= 0 || !Can(actor, SkillKind.Rage) || !actor.Alive || actor.Target == 0 || (actor.Record[0x2d] & 15) == 2) return false;
        actor.SkillClock += .25 + .25 * SkillRank(actor); if (actor.SkillClock < 1) return false; actor.SkillClock -= 1; return true;
    }
    /// <summary>The skill is used for this blow or shot: ordered, or left to the man himself when <paramref name="worth"/> says so.</summary>
    private bool Spend(SkirmishActor actor, SkillKind kind, Func<bool> worth)
    {
        if (actor.Turncoat || !SkillReady(actor, kind) || !(actor.SkillAsked || !actor.SkillByOrder && worth())) return false;
        actor.SkillAsked = false; actor.SkillWait = SkillPause(kind, SkillRank(actor)); return true;
    }
    private bool Foe(int owner, SkirmishActor? foe) => foe is { Alive: true, Scenery: false } && Diplomacy.AtWar(owner, foe.Record[3]) && !Overlooked((byte)owner, null, foe);   // the bribed are left alone
    private List<SkirmishActor> MenNear(Vector2I cell, int reach) => Actors.Where(a => a is { Alive: true, Structure: false, Scenery: false } && Far(a.Cell, cell) <= reach).ToList();

    // ---- the blows ----
    /// <summary>A blow of a hand after the formula of the original: the heavy blow, the charge, the shields of either man. True: the armour of the smithy does not count.</summary>
    private bool SkilledBlow(SkirmishActor actor, SkirmishActor? victim, int before)
    {
        if (!Rules.Skills || _skills == null || victim == null || before <= 0) return false; bool heavy = false; int lost = before - victim.Health;
        if (Foe(actor.Record[3], victim) || victim.Health <= 0)
        {
            if (HasSkill(actor, SkillKind.HeavyBlow) && Spend(actor, SkillKind.HeavyBlow, static () => true)) { heavy = true; lost = (OriginalCombatRules.StrikeAttack(actor.Record[0x16]) * HeavyHalves(SkillRank(actor)) + 1) / 2; }
            if (Can(actor, SkillKind.Charge)) { if (actor.RunLength >= RunCells(SkillRank(actor))) lost *= 3; actor.RunLength = 0; }
        }
        // A quarter as every fourth blow, not a part of each: 5 less a quarter would need three blows for a man of 10 in place of two.
        if (lost > 0 && actor.SkillLeft > 0 && Can(actor, SkillKind.Shields)) lost = Rules.Balance > 0 ? (_terrainCatalog.NextRandomByte() & 3) != 0 ? lost : 0 : (lost + (_terrainCatalog.NextRandomByte() & 1)) / 2;
        if (lost > 0 && Shielded(victim)) lost = 0;
        victim.Health = before - lost; if (lost > 0) NoteLegendHit(victim, lost); return heavy; // C167
    }
    private bool Shielded(SkirmishActor victim) => victim.SkillLeft > 0 && Can(victim, SkillKind.Shields) && (_terrainCatalog.NextRandomByte() & 1) != 0;
    /// <summary>An arrow or a fire shot has landed.</summary>
    private void SkilledShot(byte[] shot, SkirmishActor? victim, int before)
    {
        if (!Rules.Skills || _skills == null) return; var tag = TagOf(shot); _skillShots?.Remove(shot);
        if (tag is { Kind: SkillKind.BurningGround }) LightGround(tag.To, shot[2], tag.Power);
        if (victim == null || before <= 0) return; int lost = before - victim.Health; if (lost <= 0) return;
        if (tag is { Kind: SkillKind.Ambush }) lost = (lost * tag.Power + 1) / 2; if (Shielded(victim)) lost = 0; victim.Health = before - lost;
    }
    private SkillShot? TagOf(byte[] shot) => _skillShots?.GetValueOrDefault(shot);
    private void Tag(byte[] shot, SkillShot tag) => (_skillShots ??= new(ReferenceEqualityComparer.Instance))[shot] = tag;

    // ---- the shots ----
    /// <summary>The man has just let a shot go toward the point.</summary>
    private void SkilledLaunch(SkirmishActor actor, SkirmishActor? target, byte[] shot, WorkerImpact impact)
    {
        if (!Rules.Skills || _skills == null) return; var kinds = SkillsOf(actor); if (kinds.Length == 0) return; int rank = SkillRank(actor); var at = new Vector2I(impact.TargetX >> 5, impact.TargetY >> 5);
        if (kinds == Archer)
        {
            if (Can(actor, SkillKind.Ambush) && !actor.SkillSpent && InForestCell(actor.Cell)) { actor.SkillSpent = true; Tag(shot, new() { Kind = SkillKind.Ambush, Power = AmbushHalves(rank) }); }
            if (target != null && Spend(actor, SkillKind.Volley, () => !target.Structure)) { actor.VolleyLeft = 1 + rank; actor.VolleyAt = target.Id; actor.VolleyFrom = new Vector2I((int)impact.X, (int)impact.Y) - (Vector2I)actor.Position; actor.QuietUpdates = 0; actor.VolleyWait = VolleyPause; }
        }
        else if (kinds == Catapult)
        {
            bool Crowd() { int me = actor.Record[3]; return MenNear(at, 1).Count(a => SeenFoe(me, a)) >= 3 && !MenNear(at, CarefulAim ? (2 + rank) / 2 : 1).Exists(a => Spared(me, a)); }   // the stones of the higher ranks fly wider
            if (Spend(actor, SkillKind.Grapeshot, Crowd)) Tag(shot, new() { Kind = SkillKind.Grapeshot, Power = rank });
        }
        else if (kinds == Ballista && Spend(actor, SkillKind.PiercingBolt, () => target != null && Behind(actor.Cell, at).Any(c => MenNear(c, 0).Exists(a => SeenFoe(actor.Record[3], a)))))
            Tag(shot, new() { Kind = SkillKind.PiercingBolt, Power = rank, From = (Vector2I)actor.Position, To = new(impact.TargetX, impact.TargetY) });
    }
    private void StepVolley(SkirmishActor archer)
    {
        if (--archer.VolleyWait > 0) return; archer.VolleyWait = VolleyPause;
        if (Find(archer.VolleyAt) is not { Alive: true } target || !Within(archer.Cell, target.Cell, archer.Parameters[0x72] + 2) || !VolleyGoesOn(archer, target)) { archer.VolleyLeft = 0; return; }
        archer.VolleyLeft--; var from = (Vector2I)archer.Position + archer.VolleyFrom; uint w = (uint)(Map.Width * 32), h = (uint)(Map.Height * 32); if (from.X < 0 || from.Y < 0 || from.X >= w || from.Y >= h) return;
        var arrow = new byte[0x22]; arrow[0] = ArrowType; arrow[5] = target.Record[0x0d]; BinaryPrimitives.WriteUInt32LittleEndian(arrow.AsSpan(7), (uint)from.X); BinaryPrimitives.WriteUInt32LittleEndian(arrow.AsSpan(0xc), (uint)from.Y);
        EffectSound(arrow, OriginalArrowRules.Create(arrow, archer.Record, (uint)target.Position.X, (uint)target.Position.Y, w, h, _terrainCatalog.NextRandomByte, _terrainCatalog.NextSecondaryByte));
        uint now = _striker; _striker = archer.Id; Shot(arrow); _striker = now; Stones.Add(arrow);
    }
    /// <summary>The cells beyond the point on the line from the shooter.</summary>
    private IEnumerable<Vector2I> Behind(Vector2I from, Vector2I at)
    {
        var way = ((Vector2)(at - from)).Normalized(); if (way == Vector2.Zero) yield break; var last = at;
        for (int k = 1; k <= BoltReach * 2; k++) { var cell = (Vector2I)((Vector2)at + way * k / 2).Round(); if (cell == last) continue; if (!Inside(cell)) yield break; last = cell; yield return cell; }
    }
    /// <summary>The blow BD0F on the cells around the place, with the health everybody had before.</summary>
    private List<(SkirmishActor Victim, int Before)> Blast(byte kind, Vector2I cell, int size)
    {
        int plane = Occupancy.Width * Occupancy.Height; var struck = new List<SkirmishActor>(); var whole = new List<int>();
        OriginalCatapultRules.Hit(OriginalCatapultRules.Attack, kind, 3, (byte)cell.X, (byte)cell.Y, (byte)size, (byte)size, (byte)Map.Width, (byte)Map.Height, (p, c) => p * plane + c < Occupancy.Cells.Length ? Occupancy.Cells[p * plane + c] : 0, r => StruckRecord(r, struck, whole), ExtendedReceiver); // C167
        return [.. struck.Zip(whole)];
    }
    private void EndBlow(byte owner, SkirmishActor victim, int before) { ForgedBlow(owner, UpgradeBranch.Siege, victim, before); OneBlow(owner, victim, victim.Health); if (!victim.Alive) Kill(victim); }
    private void Burst(Vector2I cell)
    {
        var puff = new byte[0x22]; puff[5] = 1; BinaryPrimitives.WriteUInt32LittleEndian(puff.AsSpan(7), (uint)(cell.X * 32 + 16)); BinaryPrimitives.WriteUInt32LittleEndian(puff.AsSpan(0xc), (uint)(cell.Y * 32 + 16));
        OriginalCatapultRules.Explode(puff); Stones.Add(puff);
    }
    /// <summary>The grapeshot lands: 10 in the middle and 6 around it for men and machines, a point for a building. False: a stone like any other.</summary>
    private bool ScatterStones(byte[] stone, byte x, byte y)
    {
        if (TagOf(stone) is not { Kind: SkillKind.Grapeshot } tag) return false; _skillShots!.Remove(stone); var middle = new Vector2I(x, y); bool tower = tag.Power == TowerStones; int size = tower ? 3 : 2 + tag.Power;
        foreach (var (victim, before) in Blast(2, middle, size))
        {
            int lost = before - victim.Health;
            if (tower && !(victim.Structure ? Bounds(victim).HasPoint((Vector2)middle * 32 + Vector2.One * 16) : victim.Cell == middle))
            {   // the splinters spare the buildings and the friends
                if (victim.Structure || !Diplomacy.AtWar(stone[2], victim.Record[3]) || Overlooked(stone[2], null, victim)) { victim.Health = before; continue; }
                victim.Health = before - Math.Min(lost, Math.Max(0, TowerSplash - victim.Parameters[0x44]));
            }
            else if (lost > 0 && !tower) victim.Health = before - (victim.Structure ? 1 : victim.Cell == middle ? lost : Math.Min(lost, 6)); EndBlow(stone[2], victim, before);
        }
        for (int dy = 0; dy < size; dy += 2) for (int dx = 0; dx < size; dx += 2) if (middle - Vector2I.One * (size / 2) + new Vector2I(dx, dy) is var cell && cell != middle && Inside(cell)) Burst(cell);
        return true;
    }
    /// <summary>The bolt has struck its place and flies on along its line until it has met as many as its rank lets it.</summary>
    private void PierceOn(byte[] bolt, IEnumerable<SkirmishActor> first)
    {
        if (TagOf(bolt) is not { Kind: SkillKind.PiercingBolt } tag) return; _skillShots!.Remove(bolt); var met = first.ToHashSet(); int left = 1 + tag.Power - Math.Min(1 + tag.Power, met.Count(a => Diplomacy.AtWar(bolt[2], a.Record[3]) && !(CarefulAim && Overlooked(bolt[2], null, a))));
        foreach (var cell in Behind(tag.From / 32, tag.To / 32).Prepend(tag.To / 32))   // the line of the order: the bolt itself lands a little aside, as all do
        {
            if (left <= 0) return; if (!Inside(cell) || !Actors.Any(a => a.Alive && !met.Contains(a) && Foe(bolt[2], a) && (a.Cell == cell || a.Structure && Bounds(a).HasPoint((Vector2)cell * 32 + Vector2.One * 16)))) continue;
            foreach (var (victim, before) in Blast(3, cell, 1)) { if (!met.Add(victim)) { victim.Health = before; continue; } EndBlow(bolt[2], victim, before); left--; }
            Burst(cell);
        }
    }

    // ---- the burning ground ----
    private static bool IsFlame(SkillShot tag) => tag is { Kind: SkillKind.BurningGround, Left: > 0 };
    /// <summary>An enemy of the one who has lit the ground does not step into the fire; whoever stands in it may go.</summary>
    private bool FireStops(SkirmishActor actor, Vector2I cell)
    {
        if (_burning == null) return false; int fire = _burning[cell.Y * Map.Width + cell.X]; if (fire == 0) return false;
        return Diplomacy.AtWar(fire - 1, actor.Record[3]) && !(Inside(actor.Cell) && _burning[actor.Cell.Y * Map.Width + actor.Cell.X] != 0);
    }
    public bool Burns(Vector2I cell) => _burning != null && Inside(cell) && _burning[cell.Y * Map.Width + cell.X] != 0;
    private void StepArsonist(SkirmishActor a, int rank)
    {
        if (a.SkillWait > 0) return;
        if (a.SkillPoint is { } place)
        {
            if (!Within(a.Cell, place, a.Parameters[0x72])) { if (a.Goal == null && !a.Stepping) { if (++a.QuietUpdates < 40) SendTo(a, place); else { a.SkillPoint = null; a.QuietUpdates = 0; } } return; }
            if ((a.Record[0x2d] & 15) == 2) { if (a.Goal != null) Stand(a); return; }   // he ends his step first
            a.SkillPoint = null; a.QuietUpdates = 0; ThrowFire(a, place, rank); return;
        }
        if (a.Team == 0 || Level == 0 || a.Target == 0 || ((_globalTick + a.Id) & 7) != 0 || Find(a.Target) is not { Structure: false } target || !Within(a.Cell, target.Cell, a.Parameters[0x72])) return;
        var near = MenNear(target.Cell, 1); if (near.Count(o => SeenFoe(a.Record[3], o)) >= 3 && !near.Exists(o => !Foe(a.Record[3], o))) ThrowFire(a, target.Cell, rank);
    }
    private void ThrowFire(SkirmishActor a, Vector2I place, int rank)
    {
        a.SkillWait = SkillPause(SkillKind.BurningGround, rank); uint w = (uint)(Map.Width * 32), h = (uint)(Map.Height * 32);
        var shot = new byte[0x22]; shot[5] = 1; BinaryPrimitives.WriteUInt32LittleEndian(shot.AsSpan(7), (uint)a.Position.X); BinaryPrimitives.WriteUInt32LittleEndian(shot.AsSpan(0xc), (uint)a.Position.Y);
        EffectSound(shot, OriginalFireRules.Create(shot, ReadOnlySpan<byte>.Empty, (uint)(place.X * 32 + 16), (uint)(place.Y * 32 + 16), w, h, _terrainCatalog.NextRandomByte, _terrainCatalog.NextSecondaryByte)); shot[2] = a.Record[3];
        uint now = _striker; _striker = a.Id; Shot(shot); _striker = now; Tag(shot, new() { Kind = SkillKind.BurningGround, Power = rank, To = place }); Stones.Add(shot);
    }
    /// <summary>Nine cells burn, as far as a man can stand there: a flame in each of them, with the pictures of the original's fire.</summary>
    private void LightGround(Vector2I middle, byte owner, int rank)
    {
        SkillSound(5, (Vector2)middle * 32 + Vector2.One * 16); _burning ??= new byte[Map.Width * Map.Height]; var man = Convert.FromHexString(TemplateOf(0).RawRecordHex);
        for (int y = -1; y <= 1; y++) for (int x = -1; x <= 1; x++)
        {
            var cell = middle + new Vector2I(x, y); if (!Inside(cell) || man[0x58 + (TerrainByte(cell) & 7)] == 0) continue; _burning[cell.Y * Map.Width + cell.X] = (byte)(owner + 1);
            var flame = new byte[0x22]; flame[0] = x == 0 && y == 0 ? OriginalBurnRules.Medium : OriginalBurnRules.Small; flame[2] = owner; flame[5] = 1; flame[0x11] = (byte)(flame[0] == OriginalBurnRules.Medium ? 15 : 5); flame[0x0b] = (byte)((x * 5 + y * 11 + 16) % 25);
            BinaryPrimitives.WriteUInt32LittleEndian(flame.AsSpan(7), (uint)(cell.X * 32 + 16)); BinaryPrimitives.WriteUInt32LittleEndian(flame.AsSpan(0xc), (uint)(cell.Y * 32 + 24)); FlameFrame(flame); Tag(flame, new() { Kind = SkillKind.BurningGround, Power = rank, To = cell, Left = 4 + 2 * rank }); Stones.Add(flame);
        }
    }
    /// <summary>The frames of the full fire of either size, 25 in a ring (CE3 after its flaring up).</summary>
    private static void FlameFrame(byte[] flame) => BinaryPrimitives.WriteUInt16LittleEndian(flame.AsSpan(3), (ushort)((flame[0] == OriginalBurnRules.Medium ? 0x104 : 0xce) + 29 + flame[0x0b]));
    /// <summary>A step of the pool for a flame of the burning ground: a point of health in a second for whoever stands in its cell, friend or foe, but not for a building.</summary>
    private bool StepFlame(byte[] flame)
    {
        if (TagOf(flame) is not { } tag || !IsFlame(tag)) return false; double before = tag.Left; tag.Left -= .5 / Rules.TicksPerSecond; int at = tag.To.Y * Map.Width + tag.To.X;
        if (_poolStep == 0) { flame[0x0b] = (byte)((flame[0x0b] + 1) % 25); FlameFrame(flame); }
        if (flame[0] == OriginalBurnRules.Medium && (int)Math.Ceiling(before / 3) != (int)Math.Ceiling(tag.Left / 3) && tag.Left > 0) SkillSound(8, (Vector2)tag.To * 32 + Vector2.One * 16);   // the middle flame crackles for the nine
        if ((int)Math.Ceiling(before) != (int)Math.Ceiling(tag.Left))
            foreach (var a in Actors.Where(a => a is { Alive: true, Structure: false, Scenery: false } && a.Cell == tag.To).ToList()) { a.Record[0x17] |= 3; a.Health--; NoteLegendHit(a); if (!a.Alive) Kill(a); }
        if (tag.Left > 0) return true;
        _skillShots!.Remove(flame); flame[0] = 0xff; if (_burning != null && !_skillShots.Values.Any(t => IsFlame(t) && t.To == tag.To)) _burning[at] = 0; if (!_skillShots.Values.Any(IsFlame)) _burning = null; return true;
    }

    // ---- the repair in the field ----
    private void StepMending(SkirmishActor a, int rank, double dt)
    {
        if (Find(a.Mending) is not { } machine || !Mendable(machine)) { if (Find(a.Mending) is { Alive: true } done) Log($"{done.Source.TemplateName}: починка закончена."); a.Mending = 0; return; }
        if (Far(a.Cell, machine.Cell) > 2) { if (a.Goal == null && !a.Stepping && ((_globalTick + a.Id) & 15) == 0) SendTo(a, machine.Cell); return; }
        if (a.Goal != null) { if (!a.Stepping) Stand(a); return; }
        if ((a.SkillClock += dt) < MendSeconds(rank)) return; a.SkillClock = 0; var payment = OriginalConstructionRules.TryDebitUpfront(Resources, new ResourceQuad(MendMetal, MendWood, 0, 0));
        if (!payment.Accepted) { Log("Для починки не хватает металла или дерева."); a.Mending = 0; return; }
        Book(LedgerKind.Repair, a.Record[3], Resources, payment.Balances); SetResources(payment.Balances); machine.Health = Math.Min(machine.MaxHealth, machine.Health + 1); Raise(ArmyBank(0), 1, machine.Position);
    }

    // ---- the AI ----
    /// <summary>The strong AI learns what the most of its men can use, one skill on the first map, all of them from the tenth, and only with gold to spare. Its men use what they know by themselves.</summary>
    private void LearnAi(int slot)
    {
        if (!Rules.Skills || HordeWorkBlocked(slot) || ((_globalTick + slot * 16 + 32) & 127) != 0 || _aiBlocks[slot] is not { } ai || Enumerable.Range(0, SkillKinds).Count(k => HasLearned(slot, (SkillKind)k)) >= Level) return; // C166
        var have = AiResources(slot); if (ai[0x1a02] == 0 && have.Third < 1500) return; SkillKind? best = null; int most = 3;   // the last gold is for the mine, as in ForgeAi
        for (var kind = SkillKind.Shields; kind <= SkillKind.Rage; kind++)
        {
            if (kind == SkillKind.FieldRepair || HasLearned(slot, kind) || Learning(slot, kind) || have.Third < SkillPrice(kind).Third + 400) continue; int men = Actors.Count(a => a.Alive && a.Record[3] == slot && HasSkill(a, kind));
            if (men > most && Actors.Any(a => a.Record[3] == slot && a is { Standing: true, ConstructionRemaining: <= 0 } && a.Lesson == 0 && AiTeaches(a, kind))) { most = men; best = kind; } // C166
        }
        if (best is not { } chosen) return;
        var rest = have with { Third = have.Third - SkillPrice(chosen).Third }; Book(LedgerKind.Research, slot, have, rest); SetAiResources(slot, rest); BeginLesson(Actors.First(a => a.Record[3] == slot && a is { Standing: true, ConstructionRemaining: <= 0, Lesson: 0 } && AiTeaches(a, chosen)), chosen); // C166
    }
}
