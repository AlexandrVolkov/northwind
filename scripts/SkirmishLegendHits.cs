namespace Northwind;

public sealed partial class Skirmish
{
    // C167: gameplay provenance, independent of the optional statistics listener and its ImageSkip maps.
    [ImageDefault] private Dictionary<byte[], uint>? _legendSources;
    [ImageDefault] private long _legendTicks;
    [ImageSkip] private uint _legendDamageSource;

    private bool LegendTracking => Legends && _legends != null;

    private readonly struct LegendDamageScope : IDisposable
    {
        private readonly Skirmish? _world;
        private readonly uint _previous;
        public LegendDamageScope(Skirmish world, uint source)
        { _world = world; _previous = world._legendDamageSource; world._legendDamageSource = source; }
        public void Dispose() { if (_world != null) _world._legendDamageSource = _previous; }
    }
    private LegendDamageScope LegendDamageFrom(uint source)
    {
        if (!LegendTracking) return default;
        BindLegendSources(); return new(this, source);
    }
    private LegendDamageScope LegendDamageFromParent(byte[]? parent)
    {
        if (!LegendTracking) return default;
        uint source = _legendDamageSource;
        if (parent != null && _legendSources != null && _legendSources.TryGetValue(parent, out uint known)) source = known;
        else if (parent != null && Actors.FirstOrDefault(a => ReferenceEquals(a.Record, parent)) is { } creator) source = creator.Id;
        return LegendDamageFrom(source);
    }
    private void BindLegendSources()
    {
        if (!LegendTracking) return;
        Stones.Added ??= RememberLegendSource;
        if (_fx == null) return;
        _fx.EnterSource ??= EnterLegendSource; _fx.LeaveSource ??= LeaveLegendSource;
    }
    private void RememberLegendSource(byte[] record)
    {
        if (!LegendTracking) return;
        if (_legendDamageSource != 0) (_legendSources ??= new(ReferenceEqualityComparer.Instance))[record] = _legendDamageSource;
        else _legendSources?.Remove(record); // Reusing a record cannot inherit an unrelated old creator.
    }
    private uint LegendSourceOf(byte[] record) => _legendSources?.GetValueOrDefault(record) ?? 0;
    private uint EnterLegendSource(byte[] record)
    { uint previous = _legendDamageSource; _legendDamageSource = LegendSourceOf(record); return previous; }
    private void LeaveLegendSource(uint previous) => _legendDamageSource = previous;
    private void NoteLegendHit(SkirmishActor victim, int wound = 0)
    {
        if (!LegendTracking || victim.LegendName == null || _legends?.FirstOrDefault(s => ReferenceEquals(s.Actor, victim)) is not { } site) return;
        site.WasHit = true; site.LastHitTick = _legendTicks; site.LastAttacker = _legendDamageSource; site.Wound += wound;
    }
    private void StepLegendWorld()
    {
        if (!LegendTracking) return;
        _legendTicks++; BindLegendSources();
        if (_legendSources is { Count: > 0 })
        {
            var live = new HashSet<byte[]>(Stones, ReferenceEqualityComparer.Instance);
            foreach (var gone in _legendSources.Keys.Where(r => !live.Contains(r) || r[0] == 0xff).ToArray()) _legendSources.Remove(gone);
        }
        foreach (var site in _legends!)
            if (site.Actor is { Alive: false } && !site.Fallen) MournLegend(site);
        RaiseLegends();   // 01.01.2027
        PlaceLegends();
    }
    internal long LegendTicksForTest => _legendTicks;
    internal uint LegendSourceForTest(byte[] record) => LegendSourceOf(record);
}
