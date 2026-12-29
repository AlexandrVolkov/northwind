namespace Northwind;

/// <summary>NOT the original (docs/remake.md, «Праздник», asked for by the user, 29.12; off in the port): the player spends gold on a feast, and a part of the discontent of his people goes at once. Once in
/// <see cref="FeastRest"/> seconds. An order of the journal, so it works in the maps begun before it.</summary>
public sealed partial class Skirmish
{
    [field: ImageDefault] public bool Feasts { get; private set; }
    public void TakeFeasts() { if (Feasts) return; LogOrder("Feasts", null); Feasts = true; }
    /// <summary>How much of the discontent a feast takes (a third of the threshold of 10000), the gold for each free man (at least <see cref="FeastLeast"/>) and the seconds before the next one. Chosen by Claude, they wait for the user.</summary>
    public const uint FeastRelief = 3000, FeastGoldPerMan = 2, FeastLeast = 200;
    public const double FeastRest = 300;
    [ImageDefault] private double _feastAt;
    public uint FeastPrice => Math.Max(FeastLeast, FreePeople * FeastGoldPerMan);
    /// <summary>Seconds until the next feast may be held (0: now).</summary>
    public double FeastWait => _feastAt == 0 ? 0 : Math.Max(0, _feastAt + FeastRest - Elapsed);
    public bool Feast()
    {
        LogOrder("Feast", null);
        int p = Rules.PlayerSlot; if (!Feasts || Paused || Outcome != "" || !HasPlayer || FeastWait > 0 || Gold < FeastPrice || p < 0 || p >= _aiBlocks.Length || _aiBlocks[p] is not { } block) return false;
        uint price = FeastPrice; var had = Resources; SetResources(had with { Third = had.Third - price });
        W32(block, 0x73, (uint)Math.Max(0, (int)U32(block, 0x73) - (int)FeastRelief)); _feastAt = Math.Max(Elapsed, 0.001);
        Booked?.Invoke(new(LedgerKind.Trade, p, 0, 0, -price)); return true;
    }
}
