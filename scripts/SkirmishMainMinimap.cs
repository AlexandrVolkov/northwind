using System;
using Godot;

namespace Northwind;

public partial class SkirmishMain
{
    /// <summary>4580 → 4658: a click on the small map at a world point. The right button first ends the armed tool (486D runs before 4580: 4E19, 4FB2, 5289 → 4938), then 46D8..46F1 gives the walk (48h) to the cell
    /// when the slot 1 has the mode 1 («Идти»), whatever stands there: no blow, no forest, no mine. The left button gives the armed «Идти» (46F7), otherwise it moves the view (A320).</summary>
    public void ClickMinimap(Vector2 point, bool right)
    {
        if (Battle.Paused) return;
        bool walk = right || PendingOrder == 2;
        if (!walk) { FocusWorld(point); return; }
        if (ManuscriptOpen || InventoryActive || Battle.Outcome != "") return;   // L3[0] = 31h, L3[12h] = 0Bh: 4580 does nothing
        if (right)
        {
            if (BuildMenuVisible) BuildMenuOpen = false;   // 53A8: the right button closes the list «Выбор»; a placing that ends here brings it back (5580)
            PendingOrder = 0; PlacingBridge = false; _bridgeStart = null;
            PlacingMill = PlacingFarm = PlacingBarracks = PlacingMine = PlacingFactory = PlacingLeader = false; RefreshUi();
        }
        if (Selection.Count == 0 || !HasButton(1, 1)) return;
        var cell = new Vector2I((int)MathF.Floor(point.X / 32), (int)MathF.Floor(point.Y / 32));
        if (!OrderMove(cell)) return;
        PendingOrder = 0; _orderMark = point; _markUntil = Battle.Elapsed + 2;
    }
}
