using Godot;
namespace Northwind.Remake;

/// <summary>The card of the turncoats: they stay, go away or strike (docs/remake.md, «Подкуп»).</summary>
public sealed partial class RemakeCommands
{
    /// <summary>The selected ones, when nobody else is selected.</summary>
    public List<SkirmishActor> Turncoats()
    {
        if (!game.Battle.Rules.Bribes || game.Selection.Count == 0) return []; var men = game.Selection.Select(game.Battle.Find).OfType<SkirmishActor>().ToList();
        return men.TrueForAll(a => a is { Turncoat: true, Alive: true }) ? men : [];
    }
    private static List<InterfaceSlot>? _orders;
    private static InterfaceSlot? Picture(int mode, int group) => (_orders ??= [.. InterfaceData.Load().Armies.First(a => a.Army == 2).Templates[0].Slots]).Find(s => s.Button != null && s.Mode == mode && s.RawGroup == group);
    private List<RemakeCommand> TurncoatCard()
    {
        bool castle = game.Battle.PlayerCastle is { Alive: true }; List<RemakeCommand> card =
        [
            new(0, "M", "Уйти в указанное место, тайно", Picture(1, 2), null, true, game.PendingOrder == 2, Act: UnitAct.Walk), new(1, "S", "Остаться и ждать", Picture(0, 1), null, true, false, Act: UnitAct.Stay),
            new(4, "A", "Атаковать: раскроются с первым ударом", Picture(2, 3), null, true, game.PendingOrder == 3, Act: UnitAct.Strike), new(8, "R", castle ? "Уйти к вашему замку и перейти открыто" : "Уйти к замку: замка нет", null, null, castle, false, Act: UnitAct.Home),
        ];
        return [.. card.Select(c => c with { Key = KeySettings.Letter(c.Key) })];
    }
    private bool Lead(UnitAct act)
    {
        var men = Turncoats().Select(a => a.Id).ToList(); if (men.Count == 0) return false;
        if (act is UnitAct.Walk or UnitAct.Strike) { PatrolArmed = false; Aim = UnitAct.None; game.ArmOrder(act == UnitAct.Walk ? 2 : 3); return true; }
        game.CancelOrder();
        if (act == UnitAct.Stay) game.Battle.Stop(men);
        else if (game.Battle.PlayerCastle is not { Alive: true } castle || game.Battle.Move(men, castle.Cell + new Vector2I(0, castle.Parameters[4] / 2 + 3)) == 0) return false;
        game.InterfaceSound(SkirmishMain.OrderSound); return true;
    }
}
