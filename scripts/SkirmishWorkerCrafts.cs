namespace Northwind;

/// <summary>What the castle teaches the workers (01.01.2027). The order is part of the saves: new kinds go to the end.</summary>
public enum WorkerCraft : byte { None, Stride, Axe }

public sealed partial class SkirmishActor
{
    /// <summary>01.01.2027: the craft the castle teaches (<see cref="Skirmish.WorkerCrafts"/>), and the seconds that have passed.</summary>
    [field: ImageDefault] internal WorkerCraft CraftTopic { get; set; }
    [field: ImageDefault] public double CraftDone { get; internal set; }
}

/// <summary>NOT the original, never on in the port (docs/remake.md, «Ремёсла рабочих», 01.01.2027, Alexandr: «сделать апгрейд в замке рабочим на увеличение скорости ходьбы +50% и на ускорение
/// вырубки леса на 100%»). The player's castle teaches his workers two crafts, like a house its skills: «Лёгкий шаг» (the speeds DAT[58..5F] of every worker of his half as much again) and
/// «Острые топоры» (a swing at a tree counts twice, so a load of wood, DAT[78] swings in 85A9, takes half of them). The gold is paid at once, the lesson takes <see cref="CraftSeconds"/>,
/// a click on it breaks it off and gives the gold back. An order of the journal, so that a mission begun before it gets it too.</summary>
public sealed partial class Skirmish
{
    public const uint CraftGold = 400;
    public const int CraftSeconds = 60;
    private const int CraftOwners = 32;
    /// <summary>The worker's <see cref="SkirmishActor.Tuned"/> bit of «Лёгкий шаг» (the smithy's are 1 and 2, and never a worker's).</summary>
    private const byte StrideTune = 4;
    [field: ImageDefault] public bool WorkerCrafts { get; private set; }
    [ImageDefault] private byte[]? _crafts;
    public void TakeWorkerCrafts() { if (WorkerCrafts) return; LogOrder("WorkerCrafts", null); WorkerCrafts = true; }
    public static string CraftName(WorkerCraft craft) => craft == WorkerCraft.Stride ? "Лёгкий шаг" : "Острые топоры";
    public static string CraftText(WorkerCraft craft) => craft == WorkerCraft.Stride ? "Рабочие ходят на 50 % быстрее" : "Рабочие рубят лес вдвое быстрее";
    public static readonly WorkerCraft[] Crafts = [WorkerCraft.Stride, WorkerCraft.Axe];
    /// <summary>The castle of either people (ARMY__02 template 2, ARMY__01 templates 2 and 18): where the workers are hired.</summary>
    public static bool IsCastle(SkirmishActor house) => (house.Source.TemplateFile, house.Source.TemplateIndex) is ("ARMY__02.DAT", 2) or ("ARMY__01.DAT", 2 or 18);
    public bool HasCraft(int owner, WorkerCraft craft) => WorkerCrafts && _crafts != null && craft != WorkerCraft.None && owner is >= 0 and < CraftOwners && _crafts[owner * 2 + (int)craft - 1] != 0;
    public bool CraftLearning(int owner, WorkerCraft craft) => Actors.Any(a => a.Alive && a.Record[3] == owner && a.CraftTopic == craft);
    public bool StartCraft(SkirmishActor castle, WorkerCraft craft)
    {
        LogOrder("Craft", [castle.Id], (int)craft);
        if (Paused || Outcome != "" || !WorkerCrafts || craft is not (WorkerCraft.Stride or WorkerCraft.Axe) || castle.Team != 0 || castle is not { Standing: true, ConstructionRemaining: <= 0 } || !IsCastle(castle)
            || castle.CraftTopic != WorkerCraft.None || HasCraft(castle.Record[3], craft) || CraftLearning(castle.Record[3], craft)) return false;
        var price = new ResourceQuad(0, 0, CraftGold, 0); var payment = OriginalConstructionRules.TryDebitUpfront(Resources, price);
        if (!payment.Accepted) { Log(MissingResources(price)); return false; }
        Book(LedgerKind.Research, castle.Record[3], Resources, payment.Balances); SetResources(payment.Balances);
        castle.CraftTopic = craft; castle.CraftDone = 0; Log($"Замок учит рабочих: {CraftName(craft)}."); return true;
    }
    public bool CancelCraft(SkirmishActor castle)
    {
        LogOrder("CraftCancel", [castle.Id]); if (Paused || Outcome != "" || castle.Team != 0 || castle.CraftTopic == WorkerCraft.None) return false;
        var back = Resources with { Third = Resources.Third + CraftGold }; Book(LedgerKind.Research, castle.Record[3], Resources, back); SetResources(back); castle.CraftTopic = WorkerCraft.None; castle.CraftDone = 0; return true;
    }
    /// <summary>The lessons of the castles go on (one that has fallen or been taken teaches no longer), and the workers walk by what their people knows.</summary>
    private void StepCrafts(double dt)
    {
        if (!WorkerCrafts) return;
        for (int i = 0; i < Actors.Count; i++)
        {
            var a = Actors[i];
            if (a.CraftTopic != WorkerCraft.None)
            {
                if (!a.Alive || a.Team != 0 || !IsCastle(a)) { a.CraftTopic = WorkerCraft.None; a.CraftDone = 0; continue; }
                a.CraftDone += dt * (Rules.Grades ? WorkSpeed(a) : 1); if (a.CraftDone < CraftSeconds && !Cheat(SkirmishCheats.FastUnits)) continue;
                var craft = a.CraftTopic; a.CraftTopic = WorkerCraft.None; a.CraftDone = 0; (_crafts ??= new byte[CraftOwners * 2])[a.Record[3] * 2 + (int)craft - 1] = 1;
                Log($"Замок: рабочие научились — {CraftName(craft)}."); continue;
            }
            if (!a.Alive || a.Structure || !a.Worker) continue;
            bool fast = HasCraft(a.Record[3], WorkerCraft.Stride);
            if (fast != ((a.Tuned & StrideTune) != 0)) StrideWorker(a, fast);
        }
    }
    private static void StrideWorker(SkirmishActor worker, bool fast)
    {
        var made = Convert.FromHexString(worker.Template.RawRecordHex);
        if (fast) for (int k = 0x58; k < 0x60; k++) if (made[k] > 0) made[k] = (byte)Math.Min(0xff, made[k] + (made[k] + 1) / 2);
        worker.Parameters = made; worker.Tuned = (byte)(fast ? worker.Tuned | StrideTune : worker.Tuned & ~StrideTune);
    }
    /// <summary>«Острые топоры»: the swing at a tree (<see cref="ChopHit"/>, no object struck) counts one more of the DAT[78] of a load, as far as the load is not done.</summary>
    private void SharpAxe(SkirmishActor worker)
    {
        if (!HasCraft(worker.Record[3], WorkerCraft.Axe) || worker.Record.Length <= 0x34 || (worker.Record[0x34] & 0x1f) == 0 || !Harvestable(new(worker.Record[0x32], worker.Record[0x33]))) return;
        worker.Record[0x34]--;
    }
    internal void TeachCraftForTest(int owner, WorkerCraft craft) => (_crafts ??= new byte[CraftOwners * 2])[owner * 2 + (int)craft - 1] = 1;
}
