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

    /// <summary>Player order: WRK action 4 (86B6) with the mine in OBE[1C].</summary>
    public bool WorkMine(IEnumerable<uint> ids, uint mineId)
    {
        LogOrder("WorkMine", ids, (int)mineId);
        if (Paused || Outcome != "" || Find(mineId) is not { Team: 0 } mine || mine.Source.TemplateName != "Шахта") return false;
        int count = 0;
        foreach (var worker in ids.Select(Find).OfType<SkirmishActor>().Where(a => a.Team == 0 && a.Worker && a.Record[0x31] is 0 or 1 or 2))
        {
            worker.LastJob = new WorkerJob(WorkerJobKind.Mine, default, mine.Id); worker.IdleSince = -1;
            worker.GatherTree = null; worker.PreferredMill = 0; worker.HarvestPrepared = false; worker.Goal = null; worker.Target = 0;
            worker.Route.Clear(); worker.ReplanTimer = 0;
            // 53D3 (mode 8 «Обслуживать шахту», slot 4 of the worker: [19C0] = 40h | 4 << 3 = 60h): +1C = the mine, +14 = (+14 & 7) | 60h; 8227 takes the request
            // (the state 4 = 86B6, +15 = 0, +30 = 0) and 86B6 saves the mine in +32 itself. MineJob only marks the order of the port (the interface, the flow adapters).
            BinaryPrimitives.WriteUInt32LittleEndian(worker.Record.AsSpan(0x1c), mine.Id);
            worker.Record[0x14] = (byte)((worker.Record[0x14] & 7) | 0x60); worker.MineJob = true; count++;
        }
        if (count > 0) Log($"В шахту: {count} раб. Руда ({OreName(mine.Record[0x23])}) пойдёт в замок.");
        return count > 0;
    }

    private SkirmishActor? EntryVisitor(SkirmishActor building)
        => Find(OriginalWorkerDelivery.WaitingWorker(Occupancy.Width, Occupancy.Height, Occupancy.Cells, building.Record[0x0d],
            (uint)building.Position.X, (uint)building.Position.Y, building.Parameters));

    /// <summary>FS:65 = B47F (<see cref="OriginalOreRules.Extract"/>) from the state 0 handler of the mine's script (ARMY__02 k 13): the ore of the worker at the entry.</summary>
    internal void MineExtract(SkirmishActor mine)
    {
        {
            var visitor = EntryVisitor(mine);
            uint before = BinaryPrimitives.ReadUInt32LittleEndian(mine.Record.AsSpan(0x24));
            var result = OriginalOreRules.Extract(mine.Record, mine.Parameters[0x78], _globalTick, visitor != null ? visitor.Record : Span<byte>.Empty,
                (record, cargo) =>
                {
                    bool granted = OriginalOreRules.Grant(record, visitor!.Parameters, WorkerVariant(OriginalOreRules.OreWorker),
                        WorkerVariant(OriginalOreRules.TimberWorker), cargo, _terrainCatalog.NextRandomByte);
                    if (granted) ApplyWorkerTemplate(visitor);
                    return granted;
                },
                (cargo, radius) =>
                {
                    if (OriginalOreRules.Deplete(Map.Cells, (byte)Map.Width, (byte)Map.Height, (uint)mine.Position.X, (uint)mine.Position.Y,
                        cargo, radius, _terrainCatalog) >= 0) TerrainRevision++;
                });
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
                carrier != null ? carrier.Parameters : ReadOnlySpan<byte>.Empty, ref credit) && cargoBefore != 0 && castle.Team == 0)
            Log($"В замок доставлено 100: {OreName(cargoBefore)}.");
        if (castle.Team == 0) { Metal = credit.Metal; Gold = credit.Gold; ProducedMetal = credit.MetalStatistics; ProducedGold = credit.GoldStatistics; }
        else
        {
            SetWallet(castle.Team, wallet with { First = credit.Metal, Third = credit.Gold });
            if (stats is not null) { System.Buffers.Binary.BinaryPrimitives.WriteUInt32LittleEndian(stats.AsSpan(0x1a0c), credit.MetalStatistics); System.Buffers.Binary.BinaryPrimitives.WriteUInt32LittleEndian(stats.AsSpan(0x1a08), credit.GoldStatistics); }
        }
    }

    private void TickOreWorker(SkirmishActor worker)
    {
        // ARMY__02.WRK A37..A43: a living ore carrier without cargo first becomes the empty worker.
        if (worker.Source.TemplateIndex == OriginalOreRules.OreWorker && worker.Record[0x31] == 0)
        {
            OriginalOreRules.ReturnEmpty(worker.Record, WorkerVariant(OriginalOreRules.EmptyWorker), _terrainCatalog.NextRandomByte());
            ApplyWorkerTemplate(worker);
        }
        if (!worker.MineJob)
        {
            worker.JobText = worker.Record[0x31] is 1 or 2 ? $"Несёт руду ({OreName(worker.Record[0x31])}) · ПКМ по шахте" : "Без задания";
            MoveTick(worker); return;
        }
        OriginalOreRules.CarrierStep(worker.Record, false, new MiningWorld(this, worker));
        uint target = BinaryPrimitives.ReadUInt32LittleEndian(worker.Record.AsSpan(0x1c));
        if ((worker.Record[0x15] & 15) == 1 && target == 0) { worker.MineJob = false; worker.JobText = "Шахта недоступна · укажите другую"; }
        else worker.JobText = (worker.Record[0x15] & 15, worker.Record[0x31]) switch
        {
            (3, _) => "Ждёт и повторит попытку",
            (2, not 0) => $"Несёт {OreName(worker.Record[0x31])} в замок",
            (_, not 0) => "Ищет замок для сдачи руды",
            _ => (worker.Record[0x30] & 15) == 3 ? "Ждёт мешок у входа шахты" : "Идёт в шахту",
        };
        MoveTick(worker);
    }

    private sealed class MiningWorld(Skirmish battle, SkirmishActor worker, IUnitActionWorld? brain = null) : IOreCarrierWorld
    {
        public ReadOnlySpan<byte> Record(uint reference) => battle.Find(reference) is { } actor ? actor.Record : default;
        public OreApproach Approach()
        {
            var target = battle.Find(BinaryPrimitives.ReadUInt32LittleEndian(worker.Record.AsSpan(0x1c)));
            if (target == null || target.Team != worker.Team) { worker.Record[0x17] &= 0xbf; return OreApproach.Failed; }
            bool accepts = target.Source.TemplateName switch
            {
                "Шахта" => OriginalOreRules.MineAccepts(worker.Parameters),
                "Замок" => OriginalOreRules.CastleAccepts(target.Record, worker.Record, worker.Parameters),
                _ => false,
            };
            var result = OriginalWorkerApproach.Step(worker.Record, target.Record, worker.Parameters, target.Parameters,
                (uint)(battle.Map.Width * 32), (uint)(battle.Map.Height * 32), accepts);
            // 8C98 has taken the request away (+2D &= 0Fh, done by the step above) and leaves the state: a turn (1) goes on to its end, a walk (2) stops in the next cell. Until 23.12 the whole byte was cleared here for every worker:
            // the turn toward the mine was asked for again, and the sack came an update later than in the original.
            if (result.StopRequested && !battle.BrainLed(worker)) { worker.Route.Clear(); if (!worker.Stepping && !InStep(worker)) worker.Record[0x2d] = 0; }
            if (result.MoveRequested)
            {
                if (battle.BrainLed(worker))   // 8CA1 under the brain: the request of the walk (+2D high nibble 2, the point +22/+23); the state 4 stays and 7FA7 searches the route itself
                { if ((worker.Record[0x2d] & 15) == 2) worker.Route.Clear(); worker.Record[0x2d] = (byte)((worker.Record[0x2d] & 0x0f) | 0x20); }
                else
                {
                    battle.Plan(worker, new Vector2I(worker.Record[0x22], worker.Record[0x23]));
                    if (worker.Route.Count == 0 && !InStep(worker)) worker.Record[0x2d] = 0;   // a step under way is walked to its end: his cell is the granted one
                }
            }
            return result.Status switch
            {
                WorkerApproachStatus.Pending => OreApproach.Pending,
                WorkerApproachStatus.Completed => OreApproach.Completed,
                _ => OreApproach.Failed,
            };
        }
        public uint FindReceiver() => OriginalWorkerDelivery.FindReceiver((uint)worker.Position.X, (uint)worker.Position.Y,
            battle.Actors.Where(a => a.Team == worker.Team).Select(ReceiverCandidate), 0x508, 0xf08);
        // 8B0F: under the brain it is the ported F8B0F (A38A: a random direction 9E41, the probe 7A36, request 20h of the walk, the blocker is told to move by +17 bit 20h); the state +14 = 4 stays.
        // ADAPTER (debt, 8.12): outside the brain (the port's ore job of the worker) it is still a bridge: step to the first free neighbouring cell so the entry is released.
        public void StepAside()
        {
            if (brain != null) { OriginalUnitActions.F8B0F(brain, new ActionRegs { Esi = worker.Id }, worker.Record); return; }
            worker.Route.Clear();
            foreach (var d in new[] { Vector2I.Left, Vector2I.Right, Vector2I.Down, Vector2I.Up, new(-1, 1), new(1, 1), new(-1, -1), new(1, -1) })
                if (battle.CanStand(worker, worker.Cell + d) && battle.Plan(worker, worker.Cell + d)) return;
        }
    }
}
