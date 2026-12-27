using System.Buffers.Binary;
using Godot;
namespace Northwind;

public sealed class ProductionData
{
    public Dictionary<int, byte> RecruitmentIntervals { get; set; } = [];
    public Dictionary<string, ProductionTable> Tables { get; set; } = [];
    /// <summary>The key of the producer's WRK table in data/original_production.json: the castle 221, the barracks 336, the stable 130C, the factory F54 (ARMY__02.WRK).</summary>
    public static string TableKey(string producer) => producer switch { "Казарма" => "barracks", "Конюшня" => "stable", "Завод" => "factory", _ => "castle" };
    /// <summary>Interval of a template in the producer's WRK table, else the supported recruits.</summary>
    public byte Interval(string producer, byte template)
    {
        if (Tables.TryGetValue(TableKey(producer), out var table) && table.Entries.FirstOrDefault(e => e.Template == template) is { } entry) return entry.Interval;
        return RecruitmentIntervals[template];
    }
}
public sealed class ProductionTable { public List<ProductionEntry> Entries { get; set; } = []; }
public sealed class ProductionEntry { public byte Template { get; set; } public byte Interval { get; set; } }

public sealed partial class Skirmish
{
    private ProductionData _production = null!;
    public SkirmishActor? PlayerBarracks => Actors.FirstOrDefault(a => a.Alive && a.Team == 0 && a.Source.TemplateName == "Казарма");
    /// <summary>A finished building of the player that hires units from its production row: the barracks, the stable, the factory.</summary>
    public static bool IsPlayerProducer(SkirmishActor actor) => actor.Alive && actor.Team == 0 && actor.Structure && actor.ConstructionRemaining <= 0 && actor.Source.TemplateName is "Казарма" or "Конюшня" or "Завод";
    /// <summary>The tree of the player allows the template (building or unit) — A673/223B4 over his TRE copy.</summary>
    public bool Available(int template) => OriginalTechRules.Available(TreeOf(Rules.PlayerSlot), (byte)template);
    /// <summary>Queue a unit of the building's production row (the barracks: militia, archer, arsonist, knight; the stable: rider; the factory: catapult, ballista).</summary>
    public bool QueueUnit(SkirmishActor producer, int template) => IsPlayerProducer(producer) && Available(template) && QueueRecruit(producer, (byte)template);
    public static bool IsBarracks(SkirmishActor actor) => actor.Alive && actor.Team == 0 && actor.Source.TemplateName == "Казарма";
    public bool BarracksReady => PlayerBarracks is { ConstructionRemaining: <= 0 };
    public int RecruitmentCount => CountQueue(PlayerCastle);
    public int BarracksRecruitmentCount => PlayerBarracks is { } b ? CountQueue(b) : 0;
    public int BarracksRecruitmentCountFor(SkirmishActor barracks) => IsBarracks(barracks) ? CountQueue(barracks) : 0;
    public bool RecruitmentPaid => RecruitmentCount > 0 && PlayerCastle.Record[0x15] != 0;
    public bool RecruitmentBlocked { get; private set; }
    public uint LastRecruitId { get; private set; }
    public byte ProductionSpeedShift => 0;
    public TemplateEntry? RecruitmentTemplate => QueuedTemplate(PlayerCastle);
    public string RecruitmentText => ProductionText(PlayerCastle);
    public string BarracksRecruitmentText => PlayerBarracks is { } b ? ProductionText(b) : "Постройте казарму";
    public string BarracksRecruitmentTextFor(SkirmishActor barracks) => IsBarracks(barracks) ? ProductionText(barracks) : "Постройте казарму";
    private readonly HashSet<uint> _blockedBarracks = [];
    public bool BarracksRecruitmentBlocked(SkirmishActor barracks) => _blockedBarracks.Contains(barracks.Id);
    private static int CountQueue(SkirmishActor producer)
    { if (producer.Record.Length < 0x27) return 0; int count = 0; foreach (byte slot in producer.Record.AsSpan(0x22, 5)) if (slot != 0xff) count++; return count; }   // a short record (ARMY__01 buildings) holds no queue
    /// <summary>The order in work: the slot +22 alone (A87C, A8A6). A producer that falls gets +22 = FFh and +27 = FFh (ARMY__02.WRK 199, 2D1, 1295) and keeps the slots behind.</summary>
    private TemplateEntry? QueuedTemplate(SkirmishActor producer) => CountQueue(producer) == 0 || producer.Record[0x22] == 0xff ? null : _templates.Armies[producer.Source.TemplateFile].Templates[producer.Record[0x22]];
    private string ProductionText(SkirmishActor producer)
    {
        if (QueuedTemplate(producer) is not { } template) return "Очередь найма пуста";
        string names = string.Join(" → ", producer.Record.AsSpan(0x22, 5).ToArray().Where(t => t != 0xff)
            .Select(t => _templates.Armies["ARMY__02.DAT"].Templates[t].Name));
        string state = producer.Record[0x15] == 0 ? (CanAfford(template) ? "Ожидает начала подготовки" : MissingResources(template))
            : (producer == PlayerCastle ? RecruitmentBlocked : BarracksRecruitmentBlocked(producer)) ? "Готов. Освободите выход здания."
            : $"Подготовка: {producer.Record[0x27]}/{template.InitialCondition}";
        return $"Найм {CountQueue(producer)}/5: {names}\n{state}";
    }
    public ProductionExit RecruitExit(TemplateEntry template) => RecruitExit(PlayerCastle, template);
    public ProductionExit RecruitExit(SkirmishActor producer, TemplateEntry template) => OriginalProductionRules.Exit(producer.Record, producer.Parameters, Convert.FromHexString(template.RawRecordHex));
    private void InitializeProduction() => _production = GameData.Read<ProductionData>("res://data/original_production.json");
    public bool QueueWorker() => QueueRecruit(PlayerCastle, 10);
    public bool QueueMilitia() => QueueRecruit(PlayerCastle, 0); // legacy laboratory API; gameplay uses barracks
    public bool QueueBarracksMilitia() => PlayerBarracks is { ConstructionRemaining: <= 0 } b && QueueRecruit(b, 0);
    public bool QueueBarracksMilitia(SkirmishActor barracks) => IsBarracks(barracks) && QueueRecruit(barracks, 0);
    /// <summary>The click on a unit of the list «Выбор» (62EF..6341): the template goes into the first free slot of the queue; nothing is paid and nothing starts before «Построить» (<see cref="StartProduction"/>).</summary>
    public bool OrderUnit(SkirmishActor producer, int template) => ScriptProducer(producer) && InTable(producer, (byte)template) && Available(template) && QueueRecruit(producer, (byte)template, false);
    /// <summary>With <paramref name="press"/> the order also presses «Построить» (one call instead of two: the checks, the campaign bot and the buttons of the F1 panel); the list of the game orders without it.</summary>
    private bool QueueRecruit(SkirmishActor producer, byte template, bool press = true)
    {
        LogOrder(press ? "Queue" : "Order", [producer.Id], template);
        if (Paused || Outcome != "" || !producer.Alive || producer.ConstructionRemaining > 0) return false;
        if (!Enqueue(producer, template)) { Log(QueueLimit(producer) is > 5 and var most ? $"Очередь здания заполнена: заказов {most}." : "Очередь здания заполнена: пять заказов."); return false; }
        if (press) PressProduce(producer);
        Log(_templates.Armies["ARMY__02.DAT"].Templates[template].Name + " " + Gender(_templates.Armies["ARMY__02.DAT"].Templates[template].Name, ("добавлен", "добавлена", "добавлены")) + " в очередь. Оплата — при начале подготовки."); return true;
    }
    /// <summary>The player's castle, barracks, stable and factory produce through their WRK script: the state 4 calls FS:49 = A879 (<see cref="OriginalProductionStep"/>; ARMY__02.WRK 251, 32A, 1300, F74); the AI keeps <see cref="TickProduction"/>.</summary>
    internal static bool ScriptProducer(SkirmishActor actor) => actor.Team == 0 && actor.Structure && actor.Source.TemplateName is "Замок" or "Казарма" or "Конюшня" or "Завод" && actor.Record.Length >= 0x29;
    /// <summary>The button «Построить» (slot 4, mode 0; 61C3 → 622F → 623D): +14 = (+14 &amp; 7) | 40h | 4 &lt;&lt; 3; the script ends the current action and starts the production.</summary>
    public bool StartProduction(SkirmishActor producer)
    {
        LogOrder("Produce", [producer.Id]);
        if (Paused || Outcome != "" || !producer.Alive || producer.ConstructionRemaining > 0 || !ScriptProducer(producer)) return false;
        producer.Record[0x14] = OriginalBuildingLifecycle.QueueDirectCommand(producer.Record[0x14], 4); return true;
    }
    /// <summary>The button «Отмена» (slot 0, mode 0) of a producing building: +14 = the next action 0 | 40h; A879 gives the paid order back (AA65), ends the state 4 and keeps the queue (+22..+26), so «Построить» shows again.</summary>
    public bool StopProduction(SkirmishActor producer)
    {
        LogOrder("Halt", [producer.Id]);
        if (Paused || Outcome != "" || !producer.Alive || !(ScriptProducer(producer) && (producer.Record[0x14] & 7) == 4 || producer.Team == 0 && Mending(producer))) return false;
        StopLines(producer, true);
        producer.Record[0x14] = OriginalBuildingLifecycle.QueueDirectCommand(producer.Record[0x14], 0); return true;
    }
    /// <summary>The script mends the building: the state 1 with +0F = 1 (while it is raised +0F is 0). «Отмена» ends it (C80D).</summary>
    public bool Mending(SkirmishActor building) => building.Structure && ScriptOrders(building) && (building.Record[0x14] & 7) == 1 && building.Record[0x0f] == 1;
    /// <summary>A producer led by its WRK script: the player's (<see cref="ScriptProducer"/>) or an AI's (<see cref="AiScriptProducer"/>).</summary>
    internal bool ScriptLed(SkirmishActor actor) => ScriptProducer(actor) || AiScriptProducer(actor);
    /// <summary>The template is a line of the producer's WRK table (the legacy QueueMilitia puts the militia, which the castle's table lacks, into the castle's queue: the adapter TickProduction makes it).
    /// An AI producer's template must also be one the skirmish can field (<see cref="EnemyFields"/>).</summary>
    internal bool InTable(SkirmishActor producer, byte template) => producer.Team != 0
        ? Ctx(producer.Record[3]).Makes.TryGetValue((byte)producer.Source.TemplateIndex, out var makes) && makes.Contains(template) && EnemyFields(producer, template)
        : _production.Tables[ProductionData.TableKey(producer.Source.TemplateName)].Entries.Any(e => e.Template == template);
    /// <summary>The templates of the player's producer in the order of the lines of its WRK table (the list «Выбор», AH = 6).</summary>
    public IEnumerable<byte> ProductionTemplates(SkirmishActor producer) => _production.Tables[ProductionData.TableKey(producer.Source.TemplateName)].Entries.Select(e => e.Template);
    /// <summary>6562, the first picture of the queue on the panel: while the building does not work on the order (+0F ≠ 1) a click empties the five slots without a refund.</summary>
    public bool ClearWaitingQueue(SkirmishActor producer) => ScriptProducer(producer) && producer.Record[0x0f] != 1 && producer.Record[0x15] == 0 && CountQueue(producer) > 0 && CancelRecruitment(producer);
    /// <summary>The script leads the queue: a script producer whose queued templates are all lines of its table (a legacy castle militia in the queue leaves the whole queue to the adapter).</summary>
    private bool ScriptQueue(SkirmishActor producer)
    {
        if (!ScriptLed(producer) || producer.Record[0x22] == 0xff) return false;
        foreach (byte t in producer.Record.AsSpan(0x22, 5)) if (t != 0xff && !InTable(producer, t)) return false;
        return true;
    }
    /// <summary>Adapter: the original's queue (62EF..635C) only appends; the production starts with «Построить» (slot 4). <see cref="QueueRecruit"/> presses it with the order for the callers without the panel (the checks, the campaign bot, the F1 panel); the list of the game does not.</summary>
    private void PressProduce(SkirmishActor producer)
    {
        if (ScriptQueue(producer) && (producer.Record[0x14] & 7) != 4 && (producer.Record[0x14] & 0x40) == 0) producer.Record[0x14] = OriginalBuildingLifecycle.QueueDirectCommand(producer.Record[0x14], 4);
    }
    /// <summary>The table of the WRK line that calls FS:49 (ARMY__02.WRK 221 for the castle, 336 for the barracks, 130C for the stable, F54 for the factory): 7 header bytes, then (template, frame u16, interval), FFh; A879 reads the templates and the intervals.</summary>
    internal byte[] ProductionTable(SkirmishActor producer)
    {
        (byte Template, byte Interval)[] entries = producer.Team != 0
            ? Ctx(producer.Record[3]).Makes[(byte)producer.Source.TemplateIndex].Select(t => (t, EnemyInterval(producer, t))).ToArray()   // data/original_producers.json, the table AH = 6 of the AI's army
            : _production.Tables[ProductionData.TableKey(producer.Source.TemplateName)].Entries.Select(e => (e.Template, e.Interval)).ToArray();
        var table = new byte[7 + 4 * entries.Length + 1];
        for (int i = 0; i < entries.Length; i++) { table[7 + 4 * i] = entries[i].Template; table[10 + 4 * i] = entries[i].Interval; }
        table[^1] = 0xff; return table;
    }
    public bool CancelRecruitment() => CancelRecruitment(PlayerCastle);
    public bool CancelBarracksRecruitment() => PlayerBarracks is { } b && CancelRecruitment(b);
    public bool CancelBarracksRecruitment(SkirmishActor barracks) => IsBarracks(barracks) && CancelRecruitment(barracks);
    internal bool CancelRecruitment(SkirmishActor producer, bool log = true, bool lines = true)
    {
        if (log) LogOrder("Cancel", [producer.Id]);
        if (Paused || Outcome != "" || !producer.Alive || QueuedTemplate(producer) is not { } template) return false;
        if (lines) StopLines(producer, false);
        if (producer.Record[0x15] != 0)
            { var back = OriginalProductionRules.Refund(Resources, PaidPrice(producer, template), producer.Record[0x27], template.InitialCondition); Book(LedgerKind.Army, producer.Record[3], Resources, back); SetResources(back); }
        producer.Record.AsSpan(0x22, 5).Fill(0xff); producer.Record[0x15] = producer.Record[0x27] = 0;
        producer.Record[0x0f] = 0x24; producer.Record[0x14] &= 0xf8;
        SetBlocked(producer, false); Log("Очередь найма очищена. Люди текущего заказа возвращены; материалы — по исходной формуле прогресса."); return true;
    }
    /// <summary>NOT the original's (the remake alone gives this order): takes one order out of the queue and leaves the others, where «Отмена» of the original gives back the first and 6562 empties the whole queue.
    /// The order in work is paid back like there (AA65), and the building goes on with the next one.</summary>
    public bool CancelOrderAt(SkirmishActor producer, int place)
    {
        LogOrder("CancelOne", [producer.Id], place);
        if (Paused || Outcome != "" || !producer.Alive || !ScriptProducer(producer) || place < 0) return false; if (place > 4) return CancelBehind(producer, place);
        if (producer.Record[0x22 + place] == 0xff) return false;
        if (CountQueue(producer) == 1 && producer.Waiting == null) return CancelRecruitment(producer, false, false);
        if (place == 0)
        {
            var template = QueuedTemplate(producer)!; if (producer.Record[0x15] != 0) { var back = OriginalProductionRules.Refund(Resources, PaidPrice(producer, template), producer.Record[0x27], template.InitialCondition); Book(LedgerKind.Army, producer.Record[3], Resources, back); SetResources(back); }
            OriginalProductionRules.Complete(producer.Record); producer.Record[0x27] = producer.Record[0x28] = 0; SetBlocked(producer, false); Refill(producer); return true;
        }
        producer.Record.AsSpan(0x23 + place, 4 - place).CopyTo(producer.Record.AsSpan(0x22 + place)); producer.Record[0x26] = 0xff; Refill(producer); return true;
    }
    private void SetBlocked(SkirmishActor producer, bool blocked)
    { if (producer.Team != 0) return; if (producer == PlayerCastle) RecruitmentBlocked = blocked; else if (blocked) _blockedBarracks.Add(producer.Id); else _blockedBarracks.Remove(producer.Id); }
    /// <summary>ADAPTER: the queue of a producer whose script does not lead it (<see cref="ScriptQueue"/>).</summary>
    private void TickProductionOf(SkirmishActor producer)
    {
        if (!producer.Alive || !(producer.Team == 0 ? IsPlayerProducer(producer) || producer == PlayerCastle : IsEnemyProducer(producer)) || ScriptQueue(producer)) return;
        TickProduction(producer);
    }
    /// <summary>Adapter: the skirmish fields an AI's template only when it has rules for it (a worker; a fighter with damage).
    /// The others are dropped from the AI's queue by <see cref="TickProduction"/> before they are paid (the original makes every line of the table).</summary>
    private bool EnemyFields(SkirmishActor producer, byte index)
    {
        string file = producer.Source.TemplateFile; var templates = _templates.Armies[file].Templates;
        if (index >= templates.Length) return false;
        var template = templates[index];
        var unitRules = file == "ARMY__02.DAT" ? (Rules.Units.TryGetValue(template.Name, out var known) ? known : null) : SpecOf(file, template, Convert.FromHexString(template.RawRecordHex));
        if (file == "ARMY__02.DAT" ? template.TemplateIndex == 10 : unitRules is { Worker: true }) return true;
        return unitRules != null && unitRules.Damage != 0;
    }
    private ResourceQuad Wallet(int team) => team == 0 ? Resources : AiResources(SlotOfTeam(team));
    internal void SetWallet(int team, ResourceQuad value) { if (team == 0) SetResources(value); else SetAiResources(SlotOfTeam(team), value); }
    private void TickProduction(SkirmishActor producer)
    {
        if (!producer.Alive || producer.ConstructionRemaining > 0 || QueuedTemplate(producer) is not { } template) return;
        var record = producer.Record;
        if ((record[0x14] & 7) == 3 || (record[0x14] & 0xf8) == 0x58) return;   // the build of the castle (22F82: 58h, the state 3 → FS:51 = AFDB): +22 is the building's template, not a line of the queue (A879 steps only in the state 4)
        if (producer.Team != 0 && !EnemyFields(producer, record[0x22])) { OriginalProductionRules.Complete(record); return; }   // no rules, or a ranged unit without a seed record: dropped (adapter)
        if (record[0x15] == 0)
        {
            var payment = OriginalConstructionRules.TryDebitUpfront(Wallet(producer.Team), Price(template));
            if (!payment.Accepted) return;
            Book(LedgerKind.Army, record[3], Wallet(producer.Team), payment.Balances); SetWallet(producer.Team, payment.Balances); OriginalProductionRules.StartPaid(record); SetBlocked(producer, false); return;
        }
        byte interval = producer.Team == 0 && producer.Source.TemplateName is "Замок" or "Казарма" or "Конюшня" or "Завод" ? _production.Interval(producer.Source.TemplateName, record[0x22]) : EnemyInterval(producer, record[0x22]);
        if (!OriginalProductionRules.Tick(record, interval, ProductionSpeedShift, template.InitialCondition)) return;
        if (ReleaseRecruit(producer, template) == null) { SetBlocked(producer, true); if (producer.Team == 0) ClearExit(producer, template); return; }   // an AI producer waits at its taken exit
        OriginalProductionRules.Complete(record); SetBlocked(producer, false); PressProduce(producer);
    }
    private Vector2I? NearbyExitCell(SkirmishActor recruit, Vector2I exit, byte layer)
    {
        for (int radius = 1; radius <= 3; radius++)
            for (int y = -radius; y <= radius; y++)
                for (int x = -radius; x <= radius; x++)
                {
                    var cell = exit + new Vector2I(x, y);
                    if (Math.Max(Math.Abs(x), Math.Abs(y)) == radius && Inside(cell) && CanStand(recruit, cell)) return cell;
                }
        return null;
    }
    /// <summary>The release of a recruit at the exit of the producer (the skirmish's A758 with the place check AC63); null when the exit is taken. <paramref name="count"/>: the statistics AA07 (A879 of the script counts itself).</summary>
    private SkirmishActor? ReleaseRecruit(SkirmishActor producer, TemplateEntry template, bool count = true)
    {
        var exit = RecruitExit(producer, template); var cell = new Vector2I((int)(exit.X >> 5), (int)(exit.Y >> 5));
        if (!Inside(cell)) return null;
        string file = producer.Source.TemplateFile;
        bool worker = file == "ARMY__02.DAT" ? template.TemplateIndex == 10 : SpecOf(file, template, Convert.FromHexString(template.RawRecordHex)).Worker;
        var recruit = NewEconomyActor(template.TemplateIndex, cell, worker, !worker, producer.Team, file);
        recruit.Record[0x0d] = exit.Layer;
        BinaryPrimitives.WriteUInt32LittleEndian(recruit.Record.AsSpan(4), exit.X);
        BinaryPrimitives.WriteUInt32LittleEndian(recruit.Record.AsSpan(8), exit.Y);
        if (count && !CanStand(recruit, cell))   // A879 (count = false) has checked the exit with AC63 already (ExitPlace)
        {
            // TickProduction (the legacy castle militia of the player): the exit is taken, the recruit waits while ClearExit moves the unit in the way; with FlowAdapters (the improved flows)
            // it takes the nearest free cell within 3 of the exit (NearbyExitCell). A879 has checked the exit with AC63 (ExitPlace) and comes not here.
            if (!FlowAdapters || NearbyExitCell(recruit, cell, exit.Layer) is not { } free) return null;
            cell = free; exit = exit with { X = (uint)(free.X * 32 + 16), Y = (uint)(free.Y * 32 + 16) };
            BinaryPrimitives.WriteUInt32LittleEndian(recruit.Record.AsSpan(4), exit.X);
            BinaryPrimitives.WriteUInt32LittleEndian(recruit.Record.AsSpan(8), exit.Y);
        }
        recruit.Source.RawX = exit.X; recruit.Source.RawY = exit.Y; recruit.Source.RawLayer = exit.Layer;
        if (worker) { OriginalWorkerDelivery.InitializeEmpty(recruit.Record, recruit.Parameters, _terrainCatalog.NextRandomByte()); if (recruit.Record[0] == 1 && !Rules.OldAiMaps) recruit.Record[0x0f] = 0x1f; }   // ARMY__01.WRK A92
        Face(recruit, producer.Parameters[0x70]);
        recruit.Record[0x17] |= 0x20; if (BranchOf(recruit) != null && UpgradeLevel(recruit.Record[3], UpgradeKind.Training) > 0) recruit.Record[0x16] = Math.Max(recruit.Record[0x16], TrainedExperience);
        if (count) CountProduced(recruit);
        recruit.Route.Attach(_routes, recruit.Record); Actors.Add(recruit); BookOf(LedgerKind.Made, recruit);
        Occupancy.WriteFootprint(recruit.Parameters[3], recruit.Parameters[4], exit.Layer, exit.X, exit.Y, recruit.Id);
        if (producer.Team != 0) return recruit;   // the recruit of the AI stays at the exit: its squad orders move it (A879 does nothing more; the former EnemyRecruitLeaves walk to the home is gone)
        RecruitStepsAway(recruit, producer);
        LastRecruitId = recruit.Id; RecountPopulation(); Log(template.Name + " " + Gender(template.Name, ("готов", "готова", "готовы")) + " у выхода из " + producer.Source.TemplateName + "."); return recruit;
    }

    /// <summary>FS:49 = A879 of the player's castle and barracks (<see cref="OriginalProductionStep.Step"/>) over the skirmish. Adapters: the participant is the wallet of the team (+18..+24, written back),
    /// AC63 is the ported placement check (<see cref="PlaceCheck"/>), A758 is <see cref="ReleaseRecruit"/> (the port's own creation: it may still refuse where its occupancy or reservations disagree), 43E5 is done by it.</summary>
    private sealed class ProductionWorld(Skirmish battle, SkirmishActor producer) : IProductionWorld
    {
        private byte[]? _part;
        private ResourceQuad _wallet;
        public byte[] Participant(byte owner)
        {
            if (_part != null) return _part;
            _part = new byte[0xf5]; _wallet = battle.Wallet(producer.Team);
            BinaryPrimitives.WriteUInt32LittleEndian(_part.AsSpan(0x18), _wallet.First); BinaryPrimitives.WriteUInt32LittleEndian(_part.AsSpan(0x1c), _wallet.Second);
            BinaryPrimitives.WriteUInt32LittleEndian(_part.AsSpan(0x20), _wallet.Third); BinaryPrimitives.WriteUInt32LittleEndian(_part.AsSpan(0x24), _wallet.Fourth);
            return _part;
        }
        public void Commit()
        {
            if (_part == null) return;
            var now = new ResourceQuad(BinaryPrimitives.ReadUInt32LittleEndian(_part.AsSpan(0x18)), BinaryPrimitives.ReadUInt32LittleEndian(_part.AsSpan(0x1c)), BinaryPrimitives.ReadUInt32LittleEndian(_part.AsSpan(0x20)), BinaryPrimitives.ReadUInt32LittleEndian(_part.AsSpan(0x24)));
            if (now != _wallet) { if (!battle.UnpaidOrder(producer)) battle.Book(LedgerKind.Army, producer.Record[3], _wallet, now); battle.SetWallet(producer.Team, now); }
        }
        public byte[] Template(byte army, byte index)
        {
            if (army == producer.Record[0] && index == producer.Record[0x0e]) return producer.Parameters;
            var templates = battle._templates.Armies[battle.ArmyFileName(army)].Templates;
            return index < templates.Length ? Convert.FromHexString(templates[index].RawRecordHex) : new byte[0xab];
        }
        public byte[] Stats(byte owner) => owner < battle._aiBlocks.Length && battle._aiBlocks[owner] is { } block ? block : new byte[0x1a35];
        /// <summary>AC63 (<see cref="OriginalCreationPlacement.Probe"/>) for the unit's template at the exit on the plane layer &amp; 3: free → 0; an object on the plane → 2 with that object (A879 sets its +17 bit 20h,
        /// which the brain's idle step 8B37 answers by stepping aside, 8B0F); the terrain bears it not → 1. For the player the skirmish's ClearExit still moves an idle unit off a taken exit (adapter,
        /// for the units outside the brain: the player's workers); an AI producer just waits (since 14.12, as A879).</summary>
        public int PlaceCheck(byte template, byte army, byte layer, uint x, uint y, out byte[]? obstacle)
        {
            int place = battle.ExitPlace(Template(army, template), layer, x, y, out obstacle);
            if (place == 0 || producer.Team != 0) return place;
            var entry = battle._templates.Armies[battle.ArmyFileName(army)].Templates[template];
            battle.SetBlocked(producer, true);
            battle.ClearExit(producer, entry);
            return place;
        }
        public byte[]? Create(byte army, byte owner, byte template, byte layer, uint x, uint y)
        {
            var entry = battle._templates.Armies[battle.ArmyFileName(army)].Templates[template];
            var recruit = battle.ReleaseRecruit(producer, entry, false);
            battle.SetBlocked(producer, recruit == null);
            if (recruit == null && producer.Team == 0) battle.ClearExit(producer, entry);   // an AI producer waits at its taken exit (the former EnemyClearExit is gone)
            return recruit?.Record;
        }
        public void Register(byte[] created) { }
        public void Event(byte al, byte ah) { var tree = battle.TreeOf(producer.Record[3]); if (tree.Length > 0) OriginalTechRules.Complete(tree, ah, al); }
    }
    /// <summary>AC63 (<see cref="OriginalCreationPlacement.Probe"/>) for a unit's template at the point on the plane layer &amp; 3 (at most 2), as A879 asks it at the producer's exit and 9064, 10AD2 for a phantom:
    /// 0 free; 2 an object on the plane (<paramref name="obstacle"/>, CF); 1 the terrain does not bear it.</summary>
    internal int ExitPlace(byte[] template, byte layer, uint x, uint y, out byte[]? obstacle)
    {
        obstacle = null;
        var probe = OriginalCreationPlacement.Probe((byte)Map.Width, (byte)Map.Height, Map.Cells, _properties, Occupancy.Cells, Math.Min((byte)(layer & 3), (byte)2),
            template, x, y, reference => { var o = ResolveMovementObject(reference); return (o.Record, o.Template); });
        if (probe.Status == BuilderProbe.Clear) return 0;   // a walker stands on the cell of its next step already (43B7), so AC63 finds it: 2
        if (probe.Status != BuilderProbe.Blocked) return 1;
        obstacle = ResolveMovementObject(probe.Blocker).Record; return 2;
    }
    /// <summary>The cheat «Бесплатные бойцы».</summary>
    private bool UnpaidOrder(SkirmishActor producer) => producer.Team == 0 && Cheat(SkirmishCheats.FreeUnits);
    /// <summary>What a cancelled order has cost.</summary>
    private ResourceQuad PaidPrice(SkirmishActor producer, TemplateEntry template) => Rules.FreeOrdersReturnNothing && UnpaidOrder(producer) ? default : Price(template);
    /// <summary>What the stores lack for a unit; "": enough, or the units are free.</summary>
    public string MissingForUnit(TemplateEntry unit) => Cheat(SkirmishCheats.FreeUnits) ? "" : MissingResources(unit);
    /// <summary>The word that goes with the name of a unit or a building: «готов», «готова», «готовы».</summary>
    public static string Gender(string name, (string He, string She, string They) word) => name.Split(' ')[0] switch { "Ворота" => word.They, var first when first.EndsWith('а') || first.EndsWith('я') => word.She, _ => word.He };
    internal bool ProduceByScript(SkirmishActor producer, byte bl)
    {
        // A head that is not in the table (empty queue, or the legacy castle militia of the adapter) is not a case of the original's interface: TickProduction makes it (adapter).
        if (!Rules.OldPlayerMaps && (bl & 0x40) != 0 && AiScriptProducer(producer) && !InTable(producer, producer.Record[0x22]))   // the settlement has put an order to build (+22 = a bridge) over the order of a unit: the scan A882 runs past the table, the action is cancelled (docs/player-maps.md)
        {
            var cancelled = new ProductionWorld(this, producer); bool over = OriginalProductionStep.Step(cancelled, producer.Record, [0, 0, 0, 0, 0, 0, 0, producer.Record[0x22]], bl);
            cancelled.Commit(); return over;
        }
        if (!ScriptQueue(producer)) return false;   // ZF = 0: the state 4 waits while TickProduction leads the queue (its end, AA48 in Complete, leaves the state 4)
        var purse = Resources; bool free = UnpaidOrder(producer); if (free) SetResources(new(EndlessGoods, EndlessGoods, EndlessGoods, EndlessPeople));
        var world = new ProductionWorld(this, producer);
        bool zf = OriginalProductionStep.Step(world, producer.Record, ProductionTable(producer), bl);
        for (int n = MillSteps(producer.Record[3]); n > 0 && !zf && producer.Record[0x15] != 0 && producer.Record[0x22] != 0xff; n--) zf = OriginalProductionStep.Step(world, producer.Record, ProductionTable(producer), bl);
        world.Commit(); if (free) SetResources(purse); return zf;
    }
}
