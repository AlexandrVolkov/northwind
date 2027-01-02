using System.Buffers.Binary;
using Godot;
namespace Northwind;

/// <summary>Bridge from the verified ore kernels (OriginalOreRules) to the experimental skirmish.</summary>
public sealed partial class Skirmish
{
    /// <summary>Participant statistics +1A08 (gold) and +1A0C (metal) fed by 11EB0/11ECB.</summary>
    public uint ProducedGold { get; private set; }
    public uint ProducedMetal { get; private set; }
    /// <summary>Low byte of the global update counter read as [19EA] by B47F/CC7B.</summary>
    private byte _globalTick;
    private byte[] WorkerVariant(int index) => Convert.FromHexString(_templates.Armies["ARMY__02.DAT"].Templates[index].RawRecordHex);
    public static string OreName(byte cargo) => cargo switch { 1 => "золото", 2 => "металл", _ => $"тип {cargo}" };

    /// <summary>5402..5411, 4CC2..4CD1: DAT[40] &amp; F00h = 400h (only ARMY__02:6).</summary>
    public static bool IsMine(SkirmishActor obj) => (BinaryPrimitives.ReadUInt32LittleEndian(obj.Parameters.AsSpan(0x40)) & 0xf00) == 0x400;
    /// <summary>53D3 does not look at the owner. The script of a foreign mine lets the worker come (593..5B2 looks at the visitor's class only), 86D5..86E0 forgets the mine (+32 = 0) on the way, B497 gives ore only to the owner's workers: he waits and stays idle.</summary>
    private bool MineForOrder(uint id, out SkirmishActor mine) => (mine = Find(id)!) != null && IsMine(mine) && !IsHidden(mine) && (mine.Team == 0 || !Rules.OldOwners);
    /// <summary>Player order: WRK action 4 (86B6) with the mine in OBE[1C].</summary>
    public bool WorkMine(IEnumerable<uint> ids, uint mineId)
    {
        LogOrder("WorkMine", ids, (int)mineId);
        if (Paused || Outcome != "" || !MineForOrder(mineId, out var mine)) return false;
        int count = 0;
        // 53D3 (mode 8 «Обслуживать шахту», the slot 4 of the empty worker): +1C = the mine, +14 = (+14 & 7) | 60h; 8227 takes the request (the state 4 = 86B6, +15 = +30 = 0) and 86B6 saves the mine in +32 itself.
        // The slot 4 of the carriers has the mode 0 (CarryLoad): a click on a mine is no order for them.
        foreach (var worker in ids.Select(Find).OfType<SkirmishActor>().Where(a => a.Team == 0 && a.Worker && a.Alive && EmptyWorkerScript(a)))
        {
            worker.LastJob = mine.Team == 0 ? new WorkerJob(WorkerJobKind.Mine, default, mine.Id) : null; worker.IdleSince = -1;
            OrderWorker(worker, new(9, 0x60, 0x53d3), default, mine.Id); count++;
        }
        if (count > 0) Log($"В шахту: {count} раб. Руда ({OreName(mine.Record[0x23])}) пойдёт в замок.");
        return count > 0;
    }

    private SkirmishActor? EntryVisitor(SkirmishActor building)
        => Find(OriginalWorkerDelivery.WaitingWorker(Occupancy.Width, Occupancy.Height, Occupancy.Cells, building.Record[0x0d],
            (uint)building.Position.X, (uint)building.Position.Y, building.Parameters));

    /// <summary>NOT in the original (asked for by the user, 28.12), off in the port: the mines of everybody hold twenty times more ore. An order of the journal: on a map begun before it what is left in every mine grows too.</summary>
    [field: ImageDefault] public bool RichMines { get; private set; }
    public const uint RichOre = 20;
    private uint OreShare => RichMines ? RichOre : 1;
    public void TakeRichMines()
    {
        if (RichMines) return; LogOrder("RichMines", null); RichMines = true;
        foreach (var mine in Actors.Where(a => a.Alive && IsMine(a) && a.Record.Length >= 0x28)) BinaryPrimitives.WriteUInt32LittleEndian(mine.Record.AsSpan(0x24), BinaryPrimitives.ReadUInt32LittleEndian(mine.Record.AsSpan(0x24)) * RichOre);
    }

    /// <summary>FS:65 = B47F (<see cref="OriginalOreRules.Extract"/>) from the state 0 handler of the mine's script (ARMY__02 k 13): the ore of the worker at the entry.</summary>
    internal void MineExtract(SkirmishActor mine)
    {
        {
            var visitor = EntryVisitor(mine);
            uint before = BinaryPrimitives.ReadUInt32LittleEndian(mine.Record.AsSpan(0x24));
            var result = OriginalOreRules.Extract(mine.Record, mine.Parameters[0x78], _globalTick, visitor != null ? visitor.Record : Span<byte>.Empty,
                (record, cargo) =>
                {
                    bool horde = !Rules.OldHordeOre && ArmyFileName(record[0]) == "ARMY__01.DAT";   // the templates of the visitor's army; before the version 32 the horde's worker got nothing
                    bool granted = horde
                        ? OriginalOreRules.Grant(record, visitor!.Parameters, ArmyTemplate(record[0], OriginalOreRules.HordeOreWorker), ArmyTemplate(record[0], OriginalOreRules.HordeTimberWorker), cargo, _terrainCatalog.NextRandomByte, true)
                        : OriginalOreRules.Grant(record, visitor!.Parameters, WorkerVariant(OriginalOreRules.OreWorker), WorkerVariant(OriginalOreRules.TimberWorker), cargo, _terrainCatalog.NextRandomByte);
                    if (granted) { ApplyWorkerTemplate(visitor); visitor.Haul = Rules.Grades ? (byte)mine.Power : (byte)0; }
                    return granted;
                },
                (cargo, radius) =>
                {
                    if (OriginalOreRules.Deplete(Map.Cells, (byte)Map.Width, (byte)Map.Height, (uint)mine.Position.X, (uint)mine.Position.Y,
                        cargo, radius, _terrainCatalog) >= 0) TerrainRevision++;
                }, 2048 * OreShare);
            if (result == OreExtraction.Granted && before >= 100 && BinaryPrimitives.ReadUInt32LittleEndian(mine.Record.AsSpan(0x24)) == 0 && mine.Team == 0)
                Log("Шахта истощена: руда закончилась.");
        }
    }

    /// <summary>The statistics dword of a participant: the player's in <see cref="ProducedGold"/> (+1A08) / <see cref="ProducedMetal"/> (+1A0C), the others' in the AI block.</summary>
    internal void AddStatistics(int owner, int offset, uint value)
    {
        if (owner == Rules.PlayerSlot) { if (offset == 0x1a08) ProducedGold += value; else if (offset == 0x1a0c) ProducedMetal += value; return; }
        if (owner >= 0 && owner < _aiBlocks.Length && _aiBlocks[owner] is { } block)
            System.Buffers.Binary.BinaryPrimitives.WriteUInt32LittleEndian(block.AsSpan(offset), System.Buffers.Binary.BinaryPrimitives.ReadUInt32LittleEndian(block.AsSpan(offset)) + value);
    }

    /// <summary>CC7B through the castle script (FS:121, <see cref="CastleScriptWorld"/>): the castle takes the cargo of the worker in its entry.</summary>
    internal void CastleReceive(SkirmishActor castle)
    {
        var carrier = EntryVisitor(castle);
        // 1243A goods other than ore use item slots that are not ported; such a visitor is left for the next update.
        if (carrier != null && carrier.Record.Length > 0x31 && carrier.Record[0x31] > 2) return;
        // The castle credits the metal and the gold of its owner (participant +18/+20) and the statistics +1A0C / +1A08 by 100 (11ECB, 11EB0); the enemy's statistics live in its AI block.
        var wallet = Wallet(castle.Team);
        var stats = castle.Team != 0 && castle.Record[3] < _aiBlocks.Length ? _aiBlocks[castle.Record[3]] : null;
        var credit = castle.Team == 0 ? new OreCredit(Metal, Gold, ProducedMetal, ProducedGold)
            : new OreCredit(wallet.First, wallet.Third, stats is null ? 0 : System.Buffers.Binary.BinaryPrimitives.ReadUInt32LittleEndian(stats.AsSpan(0x1a0c)), stats is null ? 0 : System.Buffers.Binary.BinaryPrimitives.ReadUInt32LittleEndian(stats.AsSpan(0x1a08)));
        byte cargoBefore = carrier?.Record.Length > 0x31 ? carrier.Record[0x31] : (byte)0;
        if (OriginalOreRules.CastleReceive(castle.Record, _globalTick, carrier != null ? carrier.Record : Span<byte>.Empty,
                carrier != null ? carrier.Parameters : ReadOnlySpan<byte>.Empty, ref credit) && cargoBefore != 0)
        {
            uint more = (uint)GradeShare(carrier!.Haul); carrier.Haul = 0; if (cargoBefore == 1) credit = credit with { Gold = credit.Gold + more, GoldStatistics = credit.GoldStatistics + more }; else credit = credit with { Metal = credit.Metal + more, MetalStatistics = credit.MetalStatistics + more };
            if (castle.Team == 0) Log($"В замок доставлено {100 + more}: {OreName(cargoBefore)}.");
        }
        if (Booked != null && (credit.Metal != wallet.First || credit.Gold != wallet.Third)) Book(LedgerKind.Mined, castle.Record[3], wallet, wallet with { First = credit.Metal, Third = credit.Gold });
        if (castle.Team == 0) { Metal = credit.Metal; Gold = credit.Gold; ProducedMetal = credit.MetalStatistics; ProducedGold = credit.GoldStatistics; }
        else
        {
            SetWallet(castle.Team, wallet with { First = credit.Metal, Third = credit.Gold });
            if (stats is not null) { System.Buffers.Binary.BinaryPrimitives.WriteUInt32LittleEndian(stats.AsSpan(0x1a0c), credit.MetalStatistics); System.Buffers.Binary.BinaryPrimitives.WriteUInt32LittleEndian(stats.AsSpan(0x1a08), credit.GoldStatistics); }
        }
    }

    private sealed class MiningWorld(Skirmish battle, SkirmishActor worker, IUnitActionWorld brain) : IOreCarrierWorld
    {
        public ReadOnlySpan<byte> Record(uint reference) => battle.Find(reference) is { } actor ? actor.Record : default;
        public OreApproach Approach()
        {
            uint reference = BinaryPrimitives.ReadUInt32LittleEndian(worker.Record.AsSpan(0x1c));
            var target = battle.Find(reference) ?? (battle.Rules.OldPlayerMaps || reference == 0 ? null : battle.ActorOf(reference));   // 8A7F asks only the script of the target (the kind of the visitor): a mine that fell in this very pass still lets him in, the tail 4360 takes the reference away
            if (target == null || battle.Rules.OldOwners && target.Team != worker.Team) { worker.Record[0x17] &= 0xbf; return OreApproach.Failed; }
            bool accepts = target.Source.TemplateName switch
            {
                "Шахта" => OriginalOreRules.MineAccepts(worker.Parameters),
                "Замок" => OriginalOreRules.CastleAccepts(target.Record, worker.Record, worker.Parameters),
                _ => false,
            };
            var result = OriginalWorkerApproach.Step(worker.Record, target.Record, worker.Parameters, target.Parameters,
                (uint)(battle.Map.Width * 32), (uint)(battle.Map.Height * 32), accepts);
            // 8C98 has taken the request away (+2D &= 0Fh, done by the step above) and leaves the state: a turn (1) goes on to its end, a walk (2) stops in the next cell.
            if (result.MoveRequested)   // 8CA1: the request of the walk (+2D high nibble 2, the point +22/+23); the state 4 stays and 7FA7 searches the route itself
            { if ((worker.Record[0x2d] & 15) == 2) worker.Route.Clear(); worker.Record[0x2d] = (byte)((worker.Record[0x2d] & 0x0f) | 0x20); }
            return result.Status switch
            {
                WorkerApproachStatus.Pending => OreApproach.Pending,
                WorkerApproachStatus.Completed => OreApproach.Completed,
                _ => OreApproach.Failed,
            };
        }
        public uint FindReceiver() => OriginalWorkerDelivery.FindReceiver((uint)worker.Position.X, (uint)worker.Position.Y,
            (battle.Rules.OldOwners ? battle.Actors.Where(a => a.Team == worker.Team) : battle.Actors.Where(a => a.Record[3] == worker.Record[3]).OrderBy(battle.PoolOrder)).Select(ReceiverCandidate), 0x508, 0xf08);   // C43E..C458: the chain of the owner; of two at the same distance the later one
        // 8B0F, the ported F8B0F (A38A: a random direction 9E41, the probe 7A36, request 20h of the walk, the blocker is told to move by +17 bit 20h); the state +14 = 4 stays.
        public void StepAside() => OriginalUnitActions.F8B0F(brain, new ActionRegs { Esi = worker.Id }, worker.Record);
    }
}
