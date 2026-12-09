using System.Buffers.Binary;
using Godot;
namespace Northwind;

public sealed partial class Skirmish
{
    public uint FreePeople { get; private set; }
    /// <summary>Test and observation hook: free people the farms would supply later.</summary>
    public void GrantPeople(uint count) { LogOrder("GrantPeople", null, (int)count); FreePeople += count; }
    public PopulationTotals Population { get; private set; }
    private uint _populationTick;
    private ObjectRecord _militiaSeed = null!;
    private readonly Dictionary<int, ObjectRecord> _soldierSeeds = [];
    public TemplateEntry FarmTemplate => _templates.Armies["ARMY__02.DAT"].Templates[9];
    public double? PopulationGrowthSeconds => unchecked(FreePeople + Population.Used) < Population.Limit
        ? (OriginalPopulationRules.GrowthPeriod(Population.FarmSupport) - _populationTick % OriginalPopulationRules.GrowthPeriod(Population.FarmSupport)) / (2.0 * Rules.TicksPerSecond) : null;
    private void InitializePopulation(ScenarioData scenario)
    {
        // Adapter: the recruit record template. Maps 3, 6 and 10 of the campaign have no militia object: any object of the army ARMY__02, then any object, is the fallback.
        var all = scenario.Slots.SelectMany(s => s.Objects).ToList();
        _militiaSeed = all.FirstOrDefault(o => o.TemplateFile == "ARMY__02.DAT" && o.TemplateIndex == 0) ?? all.FirstOrDefault(o => o.TemplateFile == "ARMY__02.DAT") ?? all.First();
        // A recruit copies a scenario object of its own template (militia, archer…); the militia record is the fallback.
        foreach (var o in scenario.Slots.SelectMany(s => s.Objects).Where(o => o.TemplateFile == "ARMY__02.DAT"))
            _soldierSeeds.TryAdd(o.TemplateIndex, o);
        RecountPopulation();
    }
    private void RecountPopulation() => Population = PopulationOf((byte)Rules.PlayerSlot);
    /// <summary>Population totals of one settlement (the player's, or the enemy's for its AI).</summary>
    private PopulationTotals PopulationOf(byte owner)
    {
        var objects = new List<PopulationObject>();
        var visible = Actors.ToDictionary(a => a.Id);
        void Add(byte[] record, byte[] template, bool alive)
        {
            if (record[3] != owner) return;
            objects.Add(new(alive ? record[0x19] : (byte)0, template[0x46], BinaryPrimitives.ReadUInt32LittleEndian(template.AsSpan(0x40)),
                BinaryPrimitives.ReadUInt32LittleEndian(template.AsSpan(0x88)), BinaryPrimitives.ReadUInt32LittleEndian(template.AsSpan(0x78)),
                BinaryPrimitives.ReadUInt32LittleEndian(record.AsSpan(4)), BinaryPrimitives.ReadUInt32LittleEndian(record.AsSpan(8))));
        }
        foreach (var (id, obj) in _sourceMovementObjects)
            if (!visible.ContainsKey(id)) Add(obj.Record, obj.Template, true);
        foreach (var actor in Actors) Add(actor.Record, actor.Parameters, actor.Alive);
        return OriginalPopulationRules.Recount(Occupancy.Width, Occupancy.Height, objects);
    }
    private int _populationStep; private uint _enemyPopulationTick;
    /// <summary>D3E5 runs in every world step (two per object update): the recount D453 when [19E9] &amp; 1Fh is zero (every 32 steps), then the growth D40C by the step counter [1CA9] (9BF9 raises it after each step), for every participant.</summary>
    private void TickPopulation()
    {
        for (_populationStep = 0; _populationStep < 2; _populationStep++)
        {
            _populationTick = unchecked(_populationTick + 1);   // the phase of the port: the first growth comes a whole period in (the start value of [1CA9] is not established: with 0 the first step would add a person at once)
            if ((Tick19E9(_populationStep) & 31) == 0) RecountPopulation();
            FreePeople = OriginalPopulationRules.Grow(_populationTick, FreePeople, Population.Used, Population.FarmSupport, Population.Limit);
        }
        _populationStep = 0;
        _enemyPopulationTick = unchecked(_enemyPopulationTick + 1); TickEnemyPopulation();   // ADAPTER: the AI settlements still grow once per update (the original: per world step, like the player's; with it the red AI no longer marches within the 50 minutes of skirmish-ai — see docs 8.12)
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
        Occupancy.WriteFootprint(farm.Parameters[3], farm.Parameters[4], farm.Record[0x0d], (uint)farm.Position.X, (uint)farm.Position.Y, farm.Id);
        Log("Ферма строится. Следите за поддержкой поселения и свободными людьми."); return farm;
    }
}
