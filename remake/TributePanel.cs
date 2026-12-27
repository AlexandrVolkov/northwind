using Godot;
namespace Northwind.Remake;

/// <summary>The button «Собрать дань» under the stores and the words about the next collection.</summary>
public partial class RemakePanel
{
    public Rect2 TributeRect => new(Wide - 680, 56, 226, 34);
    private bool HasTribute => game.Battle is { HasPlayer: true, Rules.ExtraTribute: true, PlayerCastle.Alive: true };
    public bool TakeTribute()
    {
        var b = game.Battle; var (goods, gold) = b.TributeNow; if (b.TributeWait > 0) { overlay.Tell($"Внеплановая дань: ещё {Fighter.Count(b.TributeWait, "сбор", "сбора", "сборов")}"); return false; }
        if (!b.CollectTribute()) { overlay.Tell("Дань платить некому: нет свободных людей"); return false; }
        game.InterfaceSound(SkirmishMain.OrderSound); overlay.Tell($"Дань собрана: золото +{gold}, металл и дерево +{goods}"); return true;
    }
    private void DrawTribute()
    {
        if (!overlay.MapActive || overlay.WindowOpen) return; var b = game.Battle; var (goods, gold) = b.TributeNow;
        if (HasTribute)
        {
            var r = TributeRect; bool ready = b.CanCollectTribute, over = r.HasPoint(Mouse); string text = b.TributeWait > 0 ? $"Дань: ещё {Fighter.Count(b.TributeWait, "сбор", "сбора", "сборов")}" : "Собрать дань сейчас"; Box(r, new Color("160a05e0"), ready ? over ? Gold : Bronze : Edge, 2);
            DrawTextureRectRegion(Picture("campaign_resources"), S(new Rect2(r.Position + new Vector2(8, 9), new Vector2(30, 16))), new Rect2(0, 0, 117, 64), ready ? Colors.White : new Color(.5f, .5f, .5f)); Write(text, r.Position + new Vector2(44, 6), Fit(_bold, text, 18, r.Size.X - 52), ready ? Gold : Dim, true);
            if (over) { Words(r.End.Y + 6, ($"Золото +{gold}, металл и дерево +{goods}, без жалованья.", true), ("Обычный срок не меняется. Снова можно через 10 обычных сборов.", false)); return; }
        }
        if (!GoodsRect.HasPoint(Mouse) || b.NextTax.Updates == 0) return; int wages = b.WagesNow, men = wages / 16;
        Words(HasTribute ? TributeRect.End.Y + 6 : 56, ($"Дань от свободных людей ({b.FreePeople}): золото +{gold}, металл и дерево +{goods}", true), ($"Жалованье войску ({men}): золото −{wages}", false), ($"В следующий раз золота: {(gold < wages ? "−" : "+")}{Math.Abs(gold - wages)}", true));
        void Words(float top, params (string Text, bool Main)[] lines)
        {
            float width = lines.Max(l => TextWidth(_font, l.Text, 18)) + 28; var box = new Rect2(Wide - 680, top, width, 14 + lines.Length * 24); Box(box, new Color("160a05f4"), Bronze, 2); for (int k = 0; k < lines.Length; k++) Write(lines[k].Text, box.Position + new Vector2(14, 6 + k * 24), 18, lines[k].Main ? Ink : Dim);
        }
    }
}
