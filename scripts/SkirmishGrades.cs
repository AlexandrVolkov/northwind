using System.Buffers.Binary;
using Godot;
namespace Northwind;

/// <summary>The three levels of the buildings (NOT the original's, asked for by the user, 27.12; <see cref="SkirmishRules.Grades"/>, off in the port). A level belongs to the building and stays with it when it is taken; the building works on while it is
/// improved. What a level gives: the farm more people, the sawmill and the mine more for every load, the best windmill a faster training, forging, research and improving, the best church more gold of the tax, the barracks, the stable and
/// the factory a longer queue and at last three units at once, the tower damage, speed and reach, the castle armour, the end of fires, a wider border and a faster building; and every building is tougher.</summary>
public sealed partial class Skirmish
{
    public const int MaxGrade = 3;
    /// <summary>How many units a barracks of the last level makes beside the first one.</summary>
    public const int SideLines = 2;
    private const int LineBytes = 0x29, MillIndex = 23, ChurchIndex = 24, FarmIndex = 9, SawmillIndex = 4, MineIndex = 6, CastleIndex = 2, LabIndex = 12;

    /// <summary>Per cent over a building without a level: the farms, the mines, the mills, the church and the toughness of all.</summary>
    public static int GradeShare(int grade) => grade switch { <= 0 => 0, 1 => 50, 2 => 100, 3 => 200, 4 => 300, _ => 400 };   // 4 and 5: the calm of a building of the last level (01.01.2027)
    /// <summary>Per cent for the towers (damage, speed, reach, sight) and for the castle (the border, the speed of building).</summary>
    public static int TowerShare(int grade) => grade switch { <= 0 => 0, 1 => 25, 2 => 50, 3 => 100, 4 => 150, _ => 200 };
    /// <summary>The castle: per cent of every blow that its walls take away.</summary>
    public const int CastleArmour = 10;

    /// <summary>Everything that stands by itself; the fences, the gates and the bridges have no levels.</summary>
    public static bool Gradable(SkirmishActor a) => a.Structure && a.Index02 is CastleIndex or 3 or SawmillIndex or MineIndex or FarmIndex or SmithyTemplate or TowerIndex or 15 or 22 or MillIndex or ChurchIndex;
    private bool HasQueue(SkirmishActor a) => GradeIndex(a) is 3 or 15 or 22; // C166: the matching horde producers.
    public ResourceQuad GradePrice(SkirmishActor a, int level)
    {
        if (GradeIndex(a) == CastleIndex) return new((uint)(150 * level), (uint)(200 * level), (uint)(250 * level), 0); // C166
        var price = PriceOf(a); bool whole = GradeIndex(a) is SawmillIndex or MineIndex; uint Part(uint cost) => whole ? cost * (uint)level : (cost * (uint)level + 1) / 2;
        return new(Part(price.First), Part(price.Second), Part(price.Third), 0);
    }
    public static int GradeSeconds(int level) => level switch { 1 => 40, 2 => 60, _ => 90 };
    /// <summary>The best level of the finished buildings of this kind the owner has.</summary>
    private int BestGrade(int owner, int index)
    {
        int best = 0; if (Rules.Grades) foreach (var a in Actors) if (a.Power > best && GradeIndex(a) == index && a.Record[3] == owner && a is { Standing: true, ConstructionRemaining: <= 0 }) best = a.Power; // C166
        return best;
    }

    // ---- the improving ----
    public bool CanImprove(SkirmishActor a) => Rules.Grades && GradableHere(a) && a is { Standing: true, ConstructionRemaining: <= 0, Grade: < MaxGrade, GradeLeft: <= 0 }; // C166
    /// <summary>The order of the player: the next level is paid for now.</summary>
    public bool Improve(SkirmishActor building)
    {
        LogOrder("Improve", [building.Id]);
        if (Paused || Outcome != "" || building.Team != 0 || !CanImprove(building)) return false;
        var price = GradePrice(building, building.Grade + 1); if (!CanAfford(price)) { Log(MissingResources(price)); return false; }
        BeginGrade(building); return true;
    }
    private void BeginGrade(SkirmishActor building)
    {
        var price = GradePrice(building, building.Grade + 1); var have = Wallet(building.Team); var payment = OriginalConstructionRules.TryDebitUpfront(have, price); if (!payment.Accepted) return;
        Book(LedgerKind.Build, building.Record[3], have, payment.Balances); SetWallet(building.Team, payment.Balances); building.GradeLeft = GradeSeconds(building.Grade + 1);
    }
    /// <summary>The whole price comes back.</summary>
    public bool CancelImprove(SkirmishActor building)
    {
        LogOrder("CancelImprove", [building.Id]);
        if (Paused || Outcome != "" || building.Team != 0 || !building.Alive || building.GradeLeft <= 0) return false;
        var price = GradePrice(building, building.Grade + 1); var have = Resources; var back = new ResourceQuad(have.First + price.First, have.Second + price.Second, have.Third + price.Third, have.Fourth);
        Book(LedgerKind.Build, building.Record[3], have, back); SetResources(back); building.GradeLeft = 0; return true;
    }
    /// <summary>The seconds to the next level with the mills of now, and the part that is done; (0, 0): nothing is improved.</summary>
    public (double Left, double Share) GradeWork(SkirmishActor a) => a.GradeLeft <= 0 ? default : (a.GradeLeft / MillSpeed(a.Record[3]), 1 - a.GradeLeft / GradeSeconds(a.Grade + 1));
    private void SetGrade(SkirmishActor a, int grade)
    {
        a.Grade = (byte)grade; a.GradeLeft = 0; if (grade < MaxGrade) a.CalmBonus = 0; ApplyGrade(a); if (grade > 0) Reveal(a);
    }
    /// <summary>The template of the building with the level that works (<see cref="SkirmishActor.Power"/>).</summary>
    private void ApplyGrade(SkirmishActor a)
    {
        int grade = a.Power; var made = Convert.FromHexString(a.Template.RawRecordHex);
        if (GradeIndex(a) == FarmIndex) BinaryPrimitives.WriteUInt32LittleEndian(made.AsSpan(0x78), BinaryPrimitives.ReadUInt32LittleEndian(made.AsSpan(0x78)) * (uint)(100 + GradeShare(grade)) / 100); // C166
        if (GradeIndex(a) == TowerIndex) { made[0x72] += (byte)grade; made[0x47] += (byte)grade; made[0x75] = (byte)TowerLoading(TowerKind.Plain, grade); }
        a.Parameters = made;
        if (GradeIndex(a) == FarmIndex && a.Team == 0) RecountPopulation(); // C166: include a captured horde farm.
    }
    internal void SetGradeForTest(SkirmishActor a, int grade) => SetGrade(a, grade);

    /// <summary>One update: the masons work, the side lines make their units, the player's buildings improve one after another.</summary>
    private void StepGrades(double dt)
    {
        if (!Rules.Grades) return;
        var list = FastTick ? StaticStructures() : Actors;   // G196: iterate only structures
        for (int k = 0; k < list.Count; k++)
        {
            var a = list[k]; if (!a.Structure || !a.Alive) continue;
            if (a.GradeLeft > 0 && a.Standing && !HordeWorkBlocked(a.Record[3])) // C166: pause improving, but keep existing production lines working.
            {
                a.GradeLeft -= dt * MillSpeed(a.Record[3]); if (a.Team == 0 && Cheat(SkirmishCheats.FastBuildings)) a.GradeLeft = 0;
                if (a.GradeLeft <= 0) { SetGrade(a, a.Grade + 1); if (a.Team == 0) Log($"{a.Title}: уровень {a.Grade}."); }
            }
            if (a.Waiting != null || a.Lines != null || SideLinesOf(a) > 0) StepLines(a);
            if (CalmGrades) Calm(a, dt);   // 01.01.2027
        }
        if ((_globalTick & 31) == 7) AutoGrade();
    }

    // ---- the towers ----
    /// <summary>The updates between two shots. The original looks for an enemy at every eighth update only, so its plain tower shoots every 16th and a machine every 64th; the levels count from there.</summary>
    public static int TowerLoading(TowerKind kind, int grade)
    {
        bool machine = kind is TowerKind.Catapult or TowerKind.Ballista; return grade <= 0 ? machine ? 60 : 10 : ((machine ? 64 : 16) * 100 + 50) / (100 + TowerShare(grade));
    }
    /// <summary>A tower with a level looks also in the update in which it is loaded, else the step of eight updates would eat the difference.</summary>
    private static void LookWhenLoaded(SkirmishActor tower, byte loading) { if (tower.Grade > 0 && tower.Record[0x24] + 1 == loading) tower.Record[0x23] |= 7; }
    /// <summary>The cells a scout tower sees.</summary>
    public static int ScoutSight(SkirmishActor tower) => ScoutRadius * (100 + TowerShare(tower.Power)) / 100;
    /// <summary>Over a longer way 9A1B scatters more: the crew of a level aims better.</summary>
    private static byte[] SteadyTower(SkirmishActor tower, byte[] shooter, byte accuracy)
    {
        if (tower.Grade == 0) return shooter; var steady = shooter.ToArray(); steady[0x16] = (byte)Math.Max((int)steady[0x16], Math.Min(steady[0x16] + 0x18 * tower.Power, (15 - accuracy) * 16 + 15)); return steady;
    }
    /// <summary>A shot of a tower with a level is a byte longer than the records of the original and carries the level.</summary>
    private static byte[] ShotRecord(SkirmishActor tower) { var shot = new byte[tower.Grade > 0 ? 0x23 : 0x22]; if (tower.Grade > 0) shot[0x22] = (byte)tower.Power; return shot; }
    /// <summary>The level of the tower whose shot lands now.</summary>
    [ImageSkip] private int _shotGrade;

    /// <summary>The player's order: this tower takes its turn in the improving by itself, or not.</summary>
    public bool SetAutoGrade(SkirmishActor tower, bool on)
    {
        LogOrder("AutoGrade", [tower.Id], on ? 1 : 0); if (Paused || Outcome != "" || tower.Team != 0 || tower.Index02 != TowerIndex || !tower.Alive) return false;
        tower.NoAutoGrade = !on; return true;
    }
    /// <summary>The improving by itself (on from the start) begins a work when the stores hold so many of its prices.</summary>
    public const int AutoGradeTimes = 10;
    /// <summary>The player has switched the improving by itself off for all buildings.</summary>
    [field: ImageDefault] public bool NoAutoGrades { get; private set; }
    /// <summary>All the buildings the stores are enough for improve at the same time (the wish of the user, 27.12.2026). False: one after another, as the journals of older saves repeat it.</summary>
    [field: ImageDefault] public bool GradesAtOnce { get; private set; }
    public void SetAutoGrades(bool on) => SetAutoGrades(on ? 2 : 0);
    /// <summary>0: off, 1: one after another (older journals only), 2: all at once.</summary>
    private void SetAutoGrades(int way) { if (NoAutoGrades == (way == 0) && (way == 0 || GradesAtOnce == (way == 2))) return; LogOrder("AutoGrades", null, way); NoAutoGrades = way == 0; GradesAtOnce = way == 2; }
    /// <summary>Whose turn comes first, in the words of the user: the farms, the church, the sawmills, the mines, the towers, the mills, the barracks, the factory, the stables, then the rest.</summary>
    public static int GradeRank(SkirmishActor a) => a.Index02 switch { FarmIndex => 0, ChurchIndex => 1, SawmillIndex => 2, MineIndex => 3, TowerIndex => 4, MillIndex => 5, 3 => 6, 15 => 7, 22 => 8, _ => 9 };
    /// <summary>The buildings that wait for the improving by itself, the first in turn first: nothing goes from the second level to the third while there is a building below the second, also one that is being improved.</summary>
    public List<SkirmishActor> AutoGradeTurns()
    {
        if (!Rules.Grades || NoAutoGrades) return []; var own = Actors.Where(a => a is { Team: 0, Structure: true, Alive: true }).ToList(); if (!GradesAtOnce && own.Exists(a => a.GradeLeft > 0)) return [];
        var turns = own.Where(a => !a.NoAutoGrade && CanImprove(a)).OrderBy(a => a.Grade >= 2).ThenBy(GradeRank).ThenBy(a => a.Grade).ThenBy(a => a.Id).ToList();
        if (turns.Exists(a => a.Grade < 2) || own.Exists(a => a is { GradeLeft: > 0, Grade: < 2 })) turns.RemoveAll(a => a.Grade >= 2); return turns;
    }
    /// <summary>The first in turn. Null: nothing waits.</summary>
    public SkirmishActor? NextAutoGrade() => AutoGradeTurns().FirstOrDefault();
    /// <summary>What the stores must hold before this building is improved by itself.</summary>
    public ResourceQuad AutoGradeNeeds(SkirmishActor a) { var price = GradePrice(a, a.Grade + 1); return new(price.First * AutoGradeTimes, price.Second * AutoGradeTimes, price.Third * AutoGradeTimes, 0); }
    private void AutoGrade()
    {
        if (PlayerLed && Absence == AbsenceOrder.SpendNothing) return;
        foreach (var next in AutoGradeTurns())
        {
            if (Leaves(Resources, AutoGradeNeeds(next), default)) BeginGrade(next);
            if (!GradesAtOnce) return;   // who is too dear now does not hold up the others otherwise
        }
    }
    private static bool Leaves(ResourceQuad have, ResourceQuad price, ResourceQuad rest) => have.First >= price.First + rest.First && have.Second >= price.Second + rest.Second && have.Third >= price.Third + rest.Third;

    // ---- the mill, the church, the loads ----
    /// <summary>How many times faster the people of the owner train, forge, research and improve: by the best windmill. The original's own rule stays beside it: each mill halves the time of the training.</summary>
    public double MillSpeed(int owner) => 1 + GradeShare(BestGrade(owner, MillIndex)) / 100.0;
    /// <summary>The steps of the training that the mill adds to the one of this update.</summary>
    private int MillSteps(int owner) => BestGrade(owner, MillIndex) switch { 0 => 0, 1 => _globalTick & 1, 2 => 1, _ => 2 };
    /// <summary>How many times faster this laboratory or smithy works: the mill and its own level, added together.</summary>
    public double WorkSpeed(SkirmishActor house) => MillSpeed(house.Record[3]) + (GradeIndex(house) == LabIndex ? TowerShare(house.Power) / 100.0 : 0); // C166
    /// <summary>The counter for the laboratory CCCB, which takes its coins when it is zero, once in 256 updates: with a speed of s it is zero s times in 256 updates, evenly.</summary>
    private byte ResearchTick(SkirmishActor lab)
    {
        if (!Rules.Grades || (int)(4 * WorkSpeed(lab)) is var speed && speed == 4) return _globalTick;
        int at = (int)(WorldTime >> 9 & 3) * 256 + _globalTick; return at * speed / 1024 != (at - 1 + 1024) * speed / 1024 - speed ? (byte)0 : (byte)1;
    }
    /// <summary>The tithe: the gold of the tax with the best church.</summary>
    private uint Tithe(int owner, uint gold) => gold + gold * (uint)GradeShare(BestGrade(owner, ChurchIndex)) / 100;
    /// <summary>The sawmill has cut a load: the boards over the ten of the original go to the owner's record.</summary>
    private uint MoreWood(SkirmishActor sawmill, uint wood)
    {
        uint more = Rules.Grades ? wood * (uint)GradeShare(sawmill.Power) / 100 : 0; if (more == 0 || sawmill.Record[3] >= _participants.Length) return 0;
        var p = _participants[sawmill.Record[3]]; BinaryPrimitives.WriteUInt32LittleEndian(p.AsSpan(0x1c), BinaryPrimitives.ReadUInt32LittleEndian(p.AsSpan(0x1c)) + more); return more;
    }

    // ---- the castle ----
    /// <summary>How far from this building the player may build.</summary>
    public float ReachOf(SkirmishActor a) => (float)Rules.Economy.BuildRadius * (Rules.Grades && GradeIndex(a) == CastleIndex ? 1 + TowerShare(a.Power) / 100f : 1); // C166
    public double BuildSpeed(int owner) => 1 + TowerShare(BestGrade(owner, CastleIndex)) / 100.0;
    /* a building is visited every 16 updates */ private bool BuildsFaster(int owner) => BestGrade(owner, CastleIndex) switch { 0 => false, 1 => (_globalTick >> 4 & 3) == 0, 2 => (_globalTick >> 4 & 1) == 0, _ => true };
    /// <summary>The steps a fire on a building burns before the people of an improved castle beat it down by a size (36 in a second).</summary>
    private static int FireSteps(int grade) => grade switch { 1 => 72, 2 => 36, _ => 9 };
    /// <summary>Before the step of a fire: CE3 dies down when the condition of the object has risen since its last step, so it is told that it has.</summary>
    private void FightFire(byte[] fire)
    {
        if (!Rules.Grades || fire[0x16] == 0 || fire[0x17] != 2 || Find(BinaryPrimitives.ReadUInt32LittleEndian(fire.AsSpan(0x18))) is not { Structure: true, Alive: true } house) return;
        int castle = BestGrade(house.Record[3], CastleIndex); if (castle > 0 && 0x5a - fire[6] >= FireSteps(castle)) fire[0x1e] = (byte)(house.Record[0x19] - 1);
    }

    // ---- the toughness ----
    /// <summary>What the building bears in per cent of one without a level: the health with its level, the castle also by its armour. The health itself is a signed byte of the original's record, so the blows are made smaller instead.</summary>
    public int Toughness(SkirmishActor a) => !Rules.Grades || a.Grade == 0 || !a.Structure ? 100 : 100 + GradeShare(a.Power);
    private int Chance(int below) => _terrainCatalog.NextRandomByte() * below >> 8;
    /// <summary>After a blow on somebody who had the health <paramref name="before"/>: the shot of a tower with a level takes more, a building with a level loses less. The parts of a point are chances.</summary>
    private void GradedBlow(SkirmishActor? victim, int before)
    {
        if (!Rules.Grades || victim == null || before <= 0) return; int lost = before - victim.Health; if (lost <= 0) return;
        if (_shotGrade > 0) lost += (lost * TowerShare(_shotGrade) + Chance(100)) / 100;
        if (victim.Structure && victim.Grade > 0)
        {
            int part = lost * 100; if (GradeIndex(victim) == CastleIndex) part = part * (100 - CastleArmour * victim.Power) / 100; // C166
            int whole = Toughness(victim); lost = (part + Chance(whole)) / whole;
        }
        victim.Health = before - lost;
    }

    // ---- the longer queue and the side lines ----
    /// <summary>The orders a building takes: five as in the original, with the levels 8, 10 and 15.</summary>
    /// <summary>The units a barracks, a stable or a factory makes beside the first one: one from the second level, two at the last.</summary>
    public int SideLinesOf(SkirmishActor a) => !Rules.Grades || !HasQueue(a) ? 0 : Math.Clamp(a.Grade - 1, 0, SideLines);
    /// <summary>The church takes ten people instead of the twenty of the original (accepted by the user, 27.12).</summary>
    internal static void LightenChurch(TemplatesData templates)
    {
        var church = templates.Armies["ARMY__02.DAT"].Templates[ChurchIndex]; var raw = Convert.FromHexString(church.RawRecordHex); BinaryPrimitives.WriteUInt32LittleEndian(raw.AsSpan(0x88), 10); church.RawRecordHex = Convert.ToHexString(raw).ToLowerInvariant();
    }
    public int QueueLimit(SkirmishActor a) => !Rules.Grades || !HasQueue(a) ? 5 : a.Grade switch { 0 => 5, 1 => 8, 2 => 10, _ => 15 };
    /// <summary>Everything ordered here: the one in work, the side lines (<paramref name="Place"/> 100 and 101), the slots of the record (0..4), those that wait behind them (5 and on). The share is below zero while nothing is done.</summary>
    public List<(byte Template, int Place, float Share)> Orders(SkirmishActor p)
    {
        var list = new List<(byte, int, float)>(); if (p.Record.Length < 0x27) return list;
        void Add(ReadOnlySpan<byte> r, int place) => list.Add((r[0x22], place, r[0x15] == 0 ? -1 : (float)r[0x27] / Math.Max(1, (int)_templates.Armies[p.Source.TemplateFile].Templates[r[0x22]].InitialCondition)));
        if (p.Record[0x22] != 0xff) Add(p.Record, 0);
        for (int k = 0; k < SideLines; k++) if (p.Lines != null && Line(p, k)[0x22] != 0xff) Add(Line(p, k), 100 + k);
        for (int k = 1; k < 5; k++) if (p.Record[0x22 + k] != 0xff) list.Add((p.Record[0x22 + k], k, -1));
        for (int k = 0; k < (p.Waiting?.Length ?? 0); k++) list.Add((p.Waiting![k], 5 + k, -1));
        return list;
    }
    private static Span<byte> Line(SkirmishActor p, int k) => p.Lines.AsSpan(k * LineBytes, LineBytes);
    private static int LinesBusy(SkirmishActor p) { int n = 0; if (p.Lines != null) for (int k = 0; k < SideLines; k++) if (Line(p, k)[0x22] != 0xff) n++; return n; }
    /// <summary>All orders of the building together.</summary>
    public static int QueueCount(SkirmishActor p) => CountQueue(p) + (p.Waiting?.Length ?? 0) + LinesBusy(p);
    /// <summary>An order for the player's queue: into the five slots of the record, else behind them.</summary>
    private bool Enqueue(SkirmishActor p, byte template)
    {
        int limit = QueueLimit(p); if (limit > 5 && QueueCount(p) >= limit) return false;
        if (p.Waiting == null && OriginalProductionRules.Enqueue(p.Record, template)) return true;
        if (limit <= 5) return false; p.Waiting = [.. p.Waiting ?? [], template]; Refill(p); return true;
    }
    private static void Refill(SkirmishActor p)
    {
        while (p.Waiting is { Length: > 0 } w && OriginalProductionRules.Enqueue(p.Record, w[0])) p.Waiting = w[1..];
        if (p.Waiting is { Length: 0 }) p.Waiting = null;
    }
    /// <summary>What a stopped side line gives back: the share of the original's «Отмена» (AA65).</summary>
    private void RefundLine(SkirmishActor p, int k)
    {
        var line = Line(p, k); var template = _templates.Armies[p.Source.TemplateFile].Templates[line[0x22]]; var have = Wallet(p.Team); var back = OriginalProductionRules.Refund(have, PaidPrice(p, template), line[0x27], template.InitialCondition);
        Book(LedgerKind.Army, p.Record[3], have, back); SetWallet(p.Team, back); line.Clear(); line[0x22] = 0xff;
    }
    /// <summary>The whole queue is emptied; or, with <paramref name="keep"/>, only the work stops and the units of the side lines wait first.</summary>
    private void StopLines(SkirmishActor p, bool keep)
    {
        for (int k = SideLines - 1; k >= 0 && p.Lines != null; k--) if (Line(p, k)[0x22] is not 0xff and var unit) { RefundLine(p, k); if (keep) p.Waiting = [unit, .. p.Waiting ?? []]; }
        p.Lines = null; if (!keep) p.Waiting = null; else Refill(p);
    }
    private bool CancelBehind(SkirmishActor p, int place)
    {
        if (place >= 100) { int k = place - 100; if (p.Lines == null || k >= SideLines || Line(p, k)[0x22] == 0xff) return false; RefundLine(p, k); return true; }
        if (p.Waiting is not { } w || place - 5 >= w.Length) return false; p.Waiting = [.. w[..(place - 5)], .. w[(place - 4)..]]; if (p.Waiting.Length == 0) p.Waiting = null; return true;
    }
    private void StepLines(SkirmishActor p)
    {
        if (!p.Standing || p.ConstructionRemaining > 0 || !ScriptLed(p)) return; Refill(p);
        int lines = SideLinesOf(p); if (lines == 0 && p.Lines == null) return;
        if (p.Lines == null) { p.Lines = new byte[SideLines * LineBytes]; for (int k = 0; k < SideLines; k++) Line(p, k)[0x22] = 0xff; }
        for (int k = 0; k < SideLines; k++)
        {
            if (Line(p, k)[0x22] == 0xff)
            {   // the next order comes to the side while the first one is in work
                byte next = p.Record[0x23]; if (k >= lines || next == 0xff || p.Record[0x22] == 0xff || (p.Record[0x14] & 0x47) != 4 || p.Record[0x15] == 0 || !InTable(p, next)) continue;
                var unit = _templates.Armies[p.Source.TemplateFile].Templates[next];
                if (!UnpaidOrder(p)) { var have = Wallet(p.Team); var paid = OriginalConstructionRules.TryDebitUpfront(have, Price(unit)); if (!paid.Accepted) continue; Book(LedgerKind.Army, p.Record[3], have, paid.Balances); SetWallet(p.Team, paid.Balances); }
                p.Record.AsSpan(0x24, 3).CopyTo(p.Record.AsSpan(0x23)); p.Record[0x26] = 0xff; Refill(p); var fresh = Line(p, k); fresh.Clear(); fresh[0x22] = next; OriginalProductionRules.StartPaid(fresh); continue;
            }
            byte made = Line(p, k)[0x22]; var template = _templates.Armies[p.Source.TemplateFile].Templates[made]; byte interval = p.Team == 0 ? _production.Interval(p.Source.TemplateName, made) : EnemyInterval(p, made);
            byte shift = p.Record[3] < _aiBlocks.Length && _aiBlocks[p.Record[3]] is { } block ? block[0x1a26] : (byte)0; if (p.Team == 0 && Cheat(SkirmishCheats.FastUnits)) { Line(p, k)[0x27] = template.InitialCondition; Line(p, k)[0x28] = 0xfe; }
            bool ready = false; for (int n = MillSteps(p.Record[3]); n >= 0 && !ready; n--) ready = OriginalProductionRules.Tick(Line(p, k), interval, shift, template.InitialCondition);
            if (!ready) continue;
            if (ReleaseRecruit(p, template) == null) { Line(p, k)[0x28] = 0xfe; if (p.Team == 0) ClearExit(p, template); } else Line(p, k)[0x22] = 0xff;
        }
        if (lines == 0 && LinesBusy(p) == 0) p.Lines = null;
    }

    // ---- the AI ----
    /// <summary>How far the AI goes, as with its smithy.</summary>
    private int AiGradeLimit => Math.Min(MaxGrade, 1 + Level / 3);
    /// <summary>The strong AI improves one building at a time (from the 6th map two) while its stores are far from empty: the lowest level first, what feeds the settlement before what guards it.</summary>
    private void GradeAi(int slot)
    {
        if (!Rules.Grades || HordeWorkBlocked(slot) || ((_globalTick + slot * 16 + 32) & 127) != 0 || _aiBlocks[slot] is not { } ai || ai[0x1a02] == 0 && AiResources(slot).Third < 1500) return; // C166
        var own = Actors.Where(a => a.Alive && a.Record[3] == slot && GradableHere(a)).ToList(); if (own.Count(a => a.GradeLeft > 0) >= (Level >= 6 ? 2 : 1) || own.Count(a => GradeIndex(a) == FarmIndex) < 3) return;
        int Rank(SkirmishActor a) => GradeIndex(a) switch { MineIndex => 0, SawmillIndex => 1, FarmIndex => 2, MillIndex => 3, TowerIndex => 4, 3 => 5, ChurchIndex => 6, CastleIndex => 7, 22 or 15 => 8, _ => 20 };
        var have = AiResources(slot); ResourceQuad rest = new(150, 250, 500, 0);
        foreach (var a in own.Where(a => a.Grade < AiGradeLimit && CanImprove(a) && Rank(a) < 20 && (GradeIndex(a) != MineIndex || BinaryPrimitives.ReadUInt32LittleEndian(a.Record.AsSpan(0x24)) > 3000)).OrderBy(a => a.Grade * 6 + Rank(a)).ThenBy(a => a.Id))
            if (Leaves(have, GradePrice(a, a.Grade + 1), rest)) { BeginGrade(a); return; }
    }

    // ---- for the checks ----
    internal void BlowForTest(SkirmishActor target, int points) { int before = target.Health; target.Health = before - points; GradedBlow(target, before); }
    /// <summary>A fire on the roof as a burning arrow leaves it (9727, the type 13h).</summary>
    internal void IgniteForTest(SkirmishActor house) => FireWorld.Spawn(0, OriginalBurnRules.Small, house.Record[0x0d], (uint)house.Position.X, (uint)house.Position.Y, null);
    /// <summary>The worker stands in the entry of the castle with a load from a mine of this level.</summary>
    internal bool HaulForTest(SkirmishActor worker, byte ore, byte level)
    {
        var castle = PlayerCastle; var entry = new Vector2I((int)castle.Position.X + (sbyte)castle.Parameters[0x53], (int)castle.Position.Y + (sbyte)castle.Parameters[0x54]); Occupancy.ClearReference(worker.Id);
        BinaryPrimitives.WriteUInt32LittleEndian(worker.Record.AsSpan(4), (uint)entry.X); BinaryPrimitives.WriteUInt32LittleEndian(worker.Record.AsSpan(8), (uint)entry.Y); Occupancy.SetCell((castle.Record[0x0d] & 3) * Map.Width * Map.Height + (entry.Y >> 5) * Map.Width + (entry.X >> 5), worker.Id);
        worker.Record[0x0e] = OriginalOreRules.OreWorker; ApplyWorkerTemplate(worker); worker.Record[0x31] = ore; worker.Haul = level; castle.Record[0x17] |= 0x40; CastleReceive(castle); return worker.Record[0x31] == 0 && worker.Haul == 0;
    }
}
