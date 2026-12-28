using Godot;
namespace Northwind.Remake;

/// <summary>«Торговля» (№ 71): the button under the stores beside the tribute and the list of the exchanges below it. The time goes on, a click elsewhere on the map closes nothing.</summary>
public partial class RemakePanel
{
    private static readonly string[] Of = ["металла", "дерева", "золота"], Name = ["металл", "дерево", "золото"];
    public bool TradeOpen { get; set; }
    public Rect2 TradeRect => new(Wide - 446, 56, 170, 34);
    /// <summary>The window of the houses stands in the same place: the later one opened is seen.</summary>
    private bool TradeShown => TradeOpen && !HousesShown;
    private Rect2 TradeBox => new(Wide - 680, 96, 404, 284);
    public Rect2 TradeRow(int k) => new(TradeBox.Position + new Vector2(10, 10 + k * 40), new Vector2(384, 36));
    private bool HasTrade => overlay.MapActive && !overlay.WindowOpen && game.Battle is { HasPlayer: true, Rules.Trades: true, PlayerCastle.Alive: true };
    private bool TradeAt(Vector2 p) => HasTrade && (TradeRect.HasPoint(p) || TradeShown && TradeBox.HasPoint(p));
    /// <summary>True: the click was for the trade. With Shift ten loads at once.</summary>
    private bool PressTrade(Vector2 p, bool many)
    {
        if (!TradeAt(p)) return false; if (TradeRect.HasPoint(p)) { TradeOpen = !TradeShown; if (TradeOpen) HousesOpen = false; return true; }
        for (int k = 0; k < Skirmish.Bargains.Length; k++) if (TradeRow(k).HasPoint(p)) { Bargain(k, many ? 10 : 1); break; }
        return true;
    }
    public bool Bargain(int k, int loads)
    {
        var (take, give, price) = Skirmish.Bargains[k]; int n = game.Battle.Barter(k, loads); if (n == 0) { overlay.Tell(!game.Battle.MarketOpen ? "Торговать можно, пока стоит ваш замок" : $"Нужно {price} {Of[give]}"); return false; }
        game.InterfaceSound(SkirmishMain.OrderSound); overlay.Tell($"Обмен: {Name[take]} +{n * Skirmish.TradeLoad}, {Name[give]} −{n * price}"); return true;
    }
    private void DrawTrade()
    {
        if (!HasTrade) { if (!overlay.WindowOpen) TradeOpen = false; return; }
        var r = TradeRect; Box(r, new Color("160a05e0"), TradeShown || r.HasPoint(Mouse) ? Gold : Bronze, 2); const string head = "Торговля"; Write(head, new(r.GetCenter().X - TextWidth(_bold, head, 18) / 2, r.Position.Y + 6), 18, Gold, true); if (!TradeShown) return;
        Box(TradeBox, new Color("160a05f4"), Bronze, 2);
        for (int k = 0; k < Skirmish.Bargains.Length; k++)
        {
            var (take, give, price) = Skirmish.Bargains[k]; var row = TradeRow(k); bool can = game.Battle.BarterLoads(k) > 0; Box(row, Well, can && row.HasPoint(Mouse) ? Gold : Edge, 1.5f);
            Write($"Купить {Skirmish.TradeLoad} {Of[take]}", row.Position + new Vector2(12, 7), 19, can ? Ink : Dim); Write($"за {price} {Of[give]}", new(row.End.X - 12, row.Position.Y + 7), 19, can ? Gold : Dim, true, true);
        }
        Write("Shift: сразу 10 раз", TradeBox.Position + new Vector2(22, 253), 17, Dim);
    }
}
