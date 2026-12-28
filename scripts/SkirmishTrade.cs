namespace Northwind;

/// <summary>The trade in the castle (№ 71; NOT the original's, chosen by the user, 27.12; <see cref="SkirmishRules.Trades"/>, off in the port): goods for goods at the prices the user has named, 28.12.</summary>
public sealed partial class Skirmish
{
    /// <summary>What comes for one exchange.</summary>
    public const int TradeLoad = 100;
    /// <summary>The goods by the places of <see cref="ResourceQuad"/>: 0 metal, 1 wood, 2 gold. One wood costs one metal or one gold, one gold costs one metal or two of wood, one metal costs two of wood or one gold.</summary>
    public static readonly (int Take, int Give, int Price)[] Bargains = [(1, 0, 100), (1, 2, 100), (2, 0, 100), (2, 1, 200), (0, 1, 200), (0, 2, 100)];
    /// <summary>The castle of the player stands on this map.</summary>
    public bool MarketOpen => Rules.Trades && !Paused && Outcome == "" && PlayerCastle is { Alive: true, Team: 0, ConstructionRemaining: <= 0 };
    private static uint Goods(ResourceQuad of, int kind) => kind switch { 0 => of.First, 1 => of.Second, _ => of.Third };
    private static ResourceQuad WithGoods(ResourceQuad of, int kind, long change) => kind switch { 0 => of with { First = (uint)(of.First + change) }, 1 => of with { Second = (uint)(of.Second + change) }, _ => of with { Third = (uint)(of.Third + change) } };
    /// <summary>How many loads of the bargain the stores allow.</summary>
    public int BarterLoads(int bargain) => !MarketOpen || bargain < 0 || bargain >= Bargains.Length ? 0 : (int)Math.Min(1000, Goods(Resources, Bargains[bargain].Give) / Bargains[bargain].Price);
    /// <summary>As many of the asked loads as the stores allow. The number of loads traded. The journal keeps the goods and the price, so that new prices do not change what was played.</summary>
    public int Barter(int bargain, int loads)
    {
        if (bargain < 0 || bargain >= Bargains.Length) return 0; var (take, give, price) = Bargains[bargain]; return Exchange(take, give, price, loads);
    }
    private int Exchange(int take, int give, int price, int loads)
    {
        LogOrder("Barter", null, take, give, price, loads); if (!MarketOpen || price <= 0) return 0; int n = (int)Math.Min(Math.Min(loads, 1000), Goods(Resources, give) / price); if (n <= 0) return 0;
        var had = Resources; var now = WithGoods(WithGoods(had, give, -(long)n * price), take, (long)n * TradeLoad); SetWallet(0, now); Book(LedgerKind.Trade, Rules.PlayerSlot, had, now); return n;
    }
    /// <summary>The trade of the journals before 28.12: 100 of ore or wood for 50 gold, back for 200.</summary>
    private void OldTrade(bool wood, bool buy, int loads)
    {
        LogOrder("Trade", null, wood ? 1 : 0, buy ? 1 : 0, loads); if (!MarketOpen) return; int n = (int)Math.Min(Math.Min(loads, 1000), buy ? Resources.Third / 200 : Goods(Resources, wood ? 1 : 0) / 100); if (n <= 0) return;
        var had = Resources; var now = WithGoods(WithGoods(had, wood ? 1 : 0, (long)n * 100 * (buy ? 1 : -1)), 2, (long)n * (buy ? -200 : 50)); SetWallet(0, now); Book(LedgerKind.Trade, Rules.PlayerSlot, had, now);
    }
}
