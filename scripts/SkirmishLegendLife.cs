using System.Text.Json;
namespace Northwind;

/// <summary>NOT the original (docs/legends.md, «Жизнь легенд», 01.01.2027, Alexandr: «местные легенды не просто стоят на месте, они передвигаются по своему квадрату периодически»,
/// «должны воскресать через 10 минут игрового времени постоянно», «писать сколько ресурсов мы получили»). One journal order, "LegendLife", taken with the legends: a legend with nobody to fight
/// walks now and then to another free cell of its square; a fallen one rises at its home ten minutes of the game later, and so on for ever; whoever lays it low takes its spoils
/// (data/remake_legends.json "spoils"). The walk is chosen by a hash of the clock, not by the world's random stream, so that the native draws stay where they were.</summary>
public sealed partial class Skirmish
{
    public const double LegendRiseSeconds = 600;
    public const double LegendRestSeconds = 20, LegendRestSpread = 20;
    /// <summary>The longest a walk of the square may take: a legend that did not get there in it stops where it is.</summary>
    public const double LegendWalkSeconds = 15;
    [ImageDefault] private bool _legendLife;
    [ImageDefault] private int _spoilsMetal, _spoilsWood, _spoilsGold;
    public bool LegendsAlive => _legendLife;
    public (int Metal, int Wood, int Gold) LegendSpoils => (_spoilsMetal, _spoilsWood, _spoilsGold);
    private long LegendTicksOf(double seconds) => (long)Math.Ceiling(seconds * Rules.TicksPerSecond);
    public void TakeLegendLife()
    {
        if (!Legends || _legendLife || _legends == null) return;
        using var document = GameData.Read<JsonDocument>("res://data/remake_legends.json");
        var spoils = document.RootElement.GetProperty("spoils");
        int metal = spoils.GetProperty("metal").GetInt32(), wood = spoils.GetProperty("wood").GetInt32(), gold = spoils.GetProperty("gold").GetInt32();
        if (metal < 0 || wood < 0 || gold < 0) throw new InvalidDataException("legend spoils below zero");
        LogOrder("LegendLife", null);
        _legendLife = true; _spoilsMetal = metal; _spoilsWood = wood; _spoilsGold = gold;
        foreach (var site in _legends) { if (site.Fallen) site.FellTick = _legendTicks; site.NextWander = _legendTicks + LegendRest(site); }
    }
    private long LegendRest(LocalLegend site) => LegendTicksOf(LegendRestSeconds) + (long)(Mix(StableKey(site.Key), (int)_legendTicks ^ 0x5bd1) % (uint)Math.Max(1, LegendTicksOf(LegendRestSpread)));
    private static int StableKey(string key) { int h = 17; foreach (char c in key) h = unchecked(h * 31 + c); return h; }
    /// <summary>Spoils to the participant whose blow laid the legend low (the player or a ruler of the computer).</summary>
    private void TakeLegendSpoils(LocalLegend site)
    {
        site.FellTick = _legendTicks; site.SpoilsMetal = site.SpoilsWood = site.SpoilsGold = 0; site.SpoilsOwner = -1;
        if (ActorOf(site.LastAttacker) is not { } killer || killer.Record[3] == LegendOwner || killer.Record[3] >= Diplomacy.Count || IsFaunaSlot(killer.Record[3])) return;
        int slot = killer.Record[3]; var had = slot == Rules.PlayerSlot ? Resources : AiResources(slot);
        var purse = new ResourceQuad(unchecked(had.First + (uint)_spoilsMetal), unchecked(had.Second + (uint)_spoilsWood), unchecked(had.Third + (uint)_spoilsGold), had.Fourth);
        if (slot == Rules.PlayerSlot) SetResources(purse); else SetAiResources(slot, purse);
        Booked?.Invoke(new(LedgerKind.Found, slot, _spoilsMetal, _spoilsWood, _spoilsGold));
        site.SpoilsMetal = _spoilsMetal; site.SpoilsWood = _spoilsWood; site.SpoilsGold = _spoilsGold; site.SpoilsOwner = slot;
    }
    /// <summary>The fallen legends whose ten minutes are over are born again at home (<see cref="PlaceLegends"/>), whole and calm.</summary>
    private void RaiseLegends()
    {
        if (!_legendLife || _legends == null) return;
        foreach (var site in _legends)
            if (site.Fallen && _legendTicks - site.FellTick >= LegendTicksOf(LegendRiseSeconds))
            {
                site.Actor = null; site.Fallen = false; site.WasHit = false; site.LastHitTick = 0; site.LastAttacker = 0; site.Returning = false; site.HealOnReturn = false; site.Wound = 0;
                site.NextWander = _legendTicks + LegendRest(site); site.Rises++;
            }
    }
    /// <summary>A calm legend walks to another free cell of its square when its rest is over.</summary>
    private void LegendWander(LocalLegend site, SkirmishActor actor)
    {
        if (!_legendLife || _legendTicks < site.NextWander || actor.Stepping || actor.Goal != null || actor.Route.Count != 0) return;
        site.NextWander = _legendTicks + LegendRest(site);
        var cells = LegendHomeCells(site).Where(c => c != actor.Cell && Apart(c, actor.Cell) >= 2).ToList();
        if (cells.Count == 0) return;
        int first = (int)(Mix(StableKey(site.Key), (int)_legendTicks) % (uint)cells.Count);
        for (int i = 0; i < Math.Min(cells.Count, 8); i++)
            if (OrderMove(actor, cells[(first + i * 7) % cells.Count], 0)) { site.Wanders++; site.WalkEnds = _legendTicks + LegendTicksOf(LegendWalkSeconds); return; }
    }
    internal void RaiseLegendNowForTest(LocalLegend site) => site.FellTick = _legendTicks - LegendTicksOf(LegendRiseSeconds);
    internal void WanderNowForTest(LocalLegend site) => site.NextWander = _legendTicks;
}
public sealed partial class Skirmish
{
    internal bool WildLeavesLegendForTest(SkirmishActor wild, SkirmishActor legend) => LegendSearchIgnores(wild, legend) && (LegendTacticalMask(wild.Record[3], wild, 0xffu) & 1u << LegendOwner) == 0;
    internal bool LegendTakesForTest(SkirmishActor legend, SkirmishActor other) => LegendCandidate(legend, other);
}
