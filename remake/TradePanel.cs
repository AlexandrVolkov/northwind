using Godot;
namespace Northwind.Remake;

/// <summary>«Торговля» (№ 71): the button under the stores beside the tribute and the list of the four exchanges below it. The time goes on, a click elsewhere on the map closes nothing.</summary>
public partial class RemakePanel
{
    private static readonly (bool Wood, bool Buy)[] Bargains = [(false, false), (true, false), (false, true), (true, true)];
    public bool TradeOpen { get; set; }
    public Rect2 TradeRect => new(Wide - 446, 56, 170, 34);
    /// <summary>The window of the houses stands in the same place: the later one opened is seen.</summary>
    private bool TradeShown => TradeOpen && !HousesShown;
    private Rect2 TradeBox => new(Wide - 680, 96, 404, 204);
    public Rect2 TradeRow(int k) => new(TradeBox.Position + new Vector2(10, 10 + k * 40), new Vector2(384, 36));
    private bool HasTrade => overlay.MapActive && !overlay.WindowOpen && game.Battle is { HasPlayer: true, Rules.Trades: true, PlayerCastle.Alive: true };
    private bool TradeAt(Vector2 p) => HasTrade && (TradeRect.HasPoint(p) || TradeShown && TradeBox.HasPoint(p));
    /// <summary>True: the click was for the trade. With Shift ten loads at once.</summary>
    private bool PressTrade(Vector2 p, bool many)
    {
        if (!TradeAt(p)) return false; if (TradeRect.HasPoint(p)) { TradeOpen = !TradeShown; if (TradeOpen) HousesOpen = false; return true; }
        for (int k = 0; k < Bargains.Length; k++) if (TradeRow(k).HasPoint(p)) { Bargain(Bargains[k].Wood, Bargains[k].Buy, many ? 10 : 1); break; }
        return true;
    }
    public bool Bargain(bool wood, bool buy, int loads)
    {
        int n = game.Battle.Trade(wood, buy, loads); if (n == 0) { overlay.Tell(!game.Battle.MarketOpen ? "Торговать можно, пока стоит ваш замок" : buy ? $"Нужно {Skirmish.TradeBuy} золота" : $"Нужно {Skirmish.TradeLoad} {(wood ? "дерева" : "металла")}"); return false; }
        game.InterfaceSound(SkirmishMain.OrderSound); string goods = wood ? "дерево" : "металл"; overlay.Tell(buy ? $"Куплено: {goods} +{n * Skirmish.TradeLoad}, золото −{n * Skirmish.TradeBuy}" : $"Продано: {goods} −{n * Skirmish.TradeLoad}, золото +{n * Skirmish.TradeSell}"); return true;
    }
    private void DrawTrade()
    {
        if (!HasTrade) { if (!overlay.WindowOpen) TradeOpen = false; return; }
        var r = TradeRect; Box(r, new Color("160a05e0"), TradeShown || r.HasPoint(Mouse) ? Gold : Bronze, 2); const string head = "Торговля"; Write(head, new(r.GetCenter().X - TextWidth(_bold, head, 18) / 2, r.Position.Y + 6), 18, Gold, true); if (!TradeShown) return;
        Box(TradeBox, new Color("160a05f4"), Bronze, 2);
        for (int k = 0; k < Bargains.Length; k++)
        {
            var (wood, buy) = Bargains[k]; var row = TradeRow(k); bool can = game.Battle.TradeLoads(wood, buy) > 0; Box(row, Well, can && row.HasPoint(Mouse) ? Gold : Edge, 1.5f); string goods = wood ? "дерева" : "металла"; var ink = can ? Ink : Dim;
            Write($"{(buy ? "Купить" : "Продать")} {Skirmish.TradeLoad} {goods}", row.Position + new Vector2(12, 7), 19, ink); Write($"золото {(buy ? "−" : "+")}{(buy ? Skirmish.TradeBuy : Skirmish.TradeSell)}", new(row.End.X - 12, row.Position.Y + 7), 19, can ? Gold : Dim, true, true);
        }
        Write("Shift: сразу 10 раз", TradeBox.Position + new Vector2(22, 173), 17, Dim);
    }
}
