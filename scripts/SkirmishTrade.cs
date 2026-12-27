namespace Northwind;

/// <summary>The trade in the castle (№ 71; NOT the original's, chosen by the user, 27.12; <see cref="SkirmishRules.Trades"/>, off in the port): ore or wood for gold and back at a bad rate, for a map whose ore has run out.
/// The rates are of the remake: a load sold and bought back brings a quarter of its price.</summary>
public sealed partial class Skirmish
{
    public const int TradeLoad = 100, TradeSell = 50, TradeBuy = 200;
    /// <summary>The castle of the player stands on this map.</summary>
    public bool MarketOpen => Rules.Trades && !Paused && Outcome == "" && PlayerCastle is { Alive: true, Team: 0, ConstructionRemaining: <= 0 };
    /// <summary>How many loads the stores allow.</summary>
    public int TradeLoads(bool wood, bool buy) => !MarketOpen ? 0 : (int)Math.Min(1000, buy ? Resources.Third / TradeBuy : (wood ? Resources.Second : Resources.First) / TradeLoad);
    /// <summary>Loads of wood or ore go for gold (<paramref name="buy"/>: come for gold), as many of the asked ones as the stores allow. The number of loads traded.</summary>
    public int Trade(bool wood, bool buy, int loads)
    {
        LogOrder("Trade", null, wood ? 1 : 0, buy ? 1 : 0, loads); int n = Math.Min(loads, TradeLoads(wood, buy)); if (n <= 0) return 0;
        var had = Resources; long goods = (long)n * TradeLoad * (buy ? 1 : -1), gold = (long)n * (buy ? -TradeBuy : TradeSell);
        var now = had with { First = (uint)(had.First + (wood ? 0 : goods)), Second = (uint)(had.Second + (wood ? goods : 0)), Third = (uint)(had.Third + gold) };
        SetWallet(0, now); Book(LedgerKind.Trade, Rules.PlayerSlot, had, now); return n;
    }
}
