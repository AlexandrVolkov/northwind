using System.Buffers.Binary;
using Godot;
namespace Northwind;

public sealed partial class Skirmish
{
    public uint FreePeople { get; private set; }
    /// <summary>Test and observation hook: free people the farms would supply later.</summary>
    public void GrantPeople(uint count) { LogOrder("GrantPeople", null, (int)count); FreePeople += count; }
    public PopulationTotals Population { get; private set; }
    public TemplateEntry FarmTemplate => _templates.Armies["ARMY__02.DAT"].Templates[9];
    /// <summary>NOT the original (docs/remake.md, asked for by the user, 28.12): the people of the player grow up to 10000 whatever his farms and his land, at the pace of his farms (a person in 1024 steps without any). An order of the journal.</summary>
    [field: ImageDefault] public bool Crowds { get; private set; }
    public const uint CrowdLimit = 10000;
    public void TakeCrowds() { if (Crowds) return; LogOrder("Crowds", null); Crowds = true; }
    /// <summary>How many people the player may have, the load and the free ones together.</summary>
    public uint PeopleLimit => Crowds ? CrowdLimit : Population.Limit;
    public double? PopulationGrowthSeconds => unchecked(FreePeople + Population.Used) < PeopleLimit
        ? (uint.MaxValue - WorldTime + 1) % OriginalPopulationRules.GrowthPeriod(Population.FarmSupport) / (2.0 * Rules.TicksPerSecond) : null;
    private void InitializePopulation(ScenarioData scenario)
    {
        RecountPopulation();
    }
    private void RecountPopulation() => Population = PopulationOf((byte)Rules.PlayerSlot);
    /// <summary>Population totals of one settlement (the player's, or the enemy's for its AI).</summary>
    private PopulationTotals PopulationOf(byte owner)
    {
        var objects = new List<PopulationObject>();
        void Add(byte[] record, byte[] template, bool alive)
        {
            if (record[3] != owner) return;
            objects.Add(new(alive ? record[0x19] : (byte)0, template[0x46], BinaryPrimitives.ReadUInt32LittleEndian(template.AsSpan(0x40)),
                BinaryPrimitives.ReadUInt32LittleEndian(template.AsSpan(0x88)), BinaryPrimitives.ReadUInt32LittleEndian(template.AsSpan(0x78)),
                BinaryPrimitives.ReadUInt32LittleEndian(record.AsSpan(4)), BinaryPrimitives.ReadUInt32LittleEndian(record.AsSpan(8))));
        }
        if (FastTick)   // G196: avoid allocating a Dictionary of all Actors every recount
        {
            foreach (var (id, obj) in _sourceMovementObjects)
                if (obj.Record[3] == owner && FindLiveActor(id) == null) Add(obj.Record, obj.Template, true);
        }
        else
        {
            var visible = Actors.ToDictionary(a => a.Id);
            foreach (var (id, obj) in _sourceMovementObjects)
                if (!visible.ContainsKey(id)) Add(obj.Record, obj.Template, true);
        }
        for (int i = 0; i < Actors.Count; i++) { var actor = Actors[i]; Add(actor.Record, actor.Parameters, actor.Alive); }
        return OriginalPopulationRules.Recount(Occupancy.Width, Occupancy.Height, objects);
    }
    private int _populationStep;
    /// <summary>D3E5 of the world step <paramref name="step"/> (0 or 1; it runs in every world step, two per object update, Skirmish.Tick): the recount D453 when [19E9] &amp; 1Fh is zero (every 32 steps), then the growth D40C by the step counter [1CA9] (9BF9 raises it after each step), for every participant.</summary>
    private void PopulationStep(int step)
    {
        _populationStep = step;
        {
            bool recount = (Tick19E9(_populationStep) & 31) == 0;
            if (recount) { RecountPopulation(); StoreCensus(); }
            FreePeople = OriginalPopulationRules.Grow(WorldTime, FreePeople, Population.Used, Population.FarmSupport, PeopleLimit);
            TickEnemyPopulation();   // the same D3E5 for every AI participant in the same world step (19.12; before: once per update by a counter of its own, adapter)
            ExpireMessages(step);   // D401: EEBB
            Discontent();   // D406: 1188F
        }
        _populationStep = 0;
    }
    public ConstructionPlacement ProbeFarm(Vector2I cell) => ProbeEconomyBuilding(cell, FarmTemplate);
    public SkirmishActor? BuildFarm(Vector2I cell)
    {
        LogOrder("BuildFarm", null, cell.X, cell.Y);
        if (Paused || Outcome != "" || !PlayerCastle.Alive) return null;
        if (ProbeFarm(cell).Status != ConstructionPlacementStatus.Clear) { Log("Для фермы нужна свободная площадка рядом с замком."); return null; }
        if (!Spend(FarmTemplate)) return null;
        var farm = NewEconomyActor(9, cell, false);
        farm.ConstructionDuration = farm.ConstructionRemaining = farm.Template.InitialCondition * Math.Max(1, (int)farm.Parameters[0x57]) / (double)Rules.TicksPerSecond;
        OriginalBuildingLifecycle.MarkConstruction(farm.Record); Actors.Add(farm);
        Occupancy.WriteFootprint(farm.Parameters[3], farm.Parameters[4], farm.Record[0x0d], (uint)farm.Position.X, (uint)farm.Position.Y, farm.Id); BuildingLaid(farm);
        Log("Ферма строится. Следите за поддержкой поселения и свободными людьми."); return farm;
    }
}
