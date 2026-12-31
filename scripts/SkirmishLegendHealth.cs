namespace Northwind;

/// <summary>C167: optional receiver of a computed, unsaturated loss. False leaves the original byte operation in charge.</summary>
public delegate bool DamageReceiver(Span<byte> record, int amount);

/// <summary>C167: the authoritative counter of a remake legend; the original record holds only its positive mirror.</summary>
public sealed class ExtendedVitals
{
    public int Maximum { get; private set; }
    public int Current { get; private set; }
    internal ExtendedVitals(int maximum)
    {
        if (maximum <= 0) throw new ArgumentOutOfRangeException(nameof(maximum));
        Maximum = Current = maximum;
    }
    internal void Set(int value) => Current = Math.Clamp(value, 0, Maximum);
    internal void Resize(int maximum) { if (maximum <= 0) throw new ArgumentOutOfRangeException(nameof(maximum)); Maximum = maximum; Current = Math.Min(Current, maximum); }
}

public sealed partial class SkirmishActor
{
    [field: ImageDefault] public ExtendedVitals? ExtendedHealth { get; internal set; }
    private void SetHealth(int value)
    {
        if (ExtendedHealth is { } wide) { wide.Set(value); Record[0x19] = (byte)Math.Min(127, wide.Current); }
        else Record[0x19] = (byte)Math.Clamp(value, 0, 127);
    }
}

public sealed partial class Skirmish
{
    [ImageDefault] private List<SkirmishActor>? _wideActors;
    [ImageSkip] private DamageReceiver? _extendedReceiver;
    [ImageDefault] private Dictionary<byte[], int>? _wideBurnHP;
    private DamageReceiver? ExtendedReceiver => _wideActors is { Count: > 0 } ? _extendedReceiver ??= ReceiveExtendedDamage : null;

    private void ExtendVitals(SkirmishActor actor, int maximum)
    {
        actor.ExtendedHealth = new ExtendedVitals(maximum); actor.Health = maximum;
        if (!(_wideActors ??= []).Contains(actor)) _wideActors.Add(actor);
    }
    private bool ReceiveExtendedDamage(Span<byte> record, int amount)
    {
        if (amount < 0) throw new ArgumentOutOfRangeException(nameof(amount));
        foreach (var actor in _wideActors ?? [])
            if (actor.ExtendedHealth != null && record.Overlaps(actor.Record.AsSpan(), out int offset) && offset == 0)
            {
                int before = actor.Health; amount = LegendArmoured(actor, amount); actor.Health = amount >= before ? 0 : before - amount;   // 31.12: the armour 2
                if (actor.Health < before) NoteLegendHit(actor, before - actor.Health);
                return true;
            }
        return false;
    }
    private bool? WideBurnHealed(byte[] effect, byte[] record)
    {
        var actor = _wideActors?.FirstOrDefault(a => ReferenceEquals(a.Record, record));
        if (actor == null) return null;
        bool known = (_wideBurnHP ??= new(ReferenceEqualityComparer.Instance)).TryGetValue(effect, out int before);
        _wideBurnHP[effect] = actor.Health;
        return known ? actor.Health > before : null; // The first step still owns its original effect[1E] state.
    }
    internal DamageReceiver? ExtendedReceiverForTest => ExtendedReceiver;
    internal void ExtendVitalsForTest(SkirmishActor actor, int maximum) => ExtendVitals(actor, maximum);
}
