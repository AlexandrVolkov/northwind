using Godot;
namespace Northwind.Remake;

/// <summary>The badge under the stores: the people are discontent, or the wages will not be paid. The original says nothing before half of the stores and a part of the army are gone (docs/mutiny.md).</summary>
public partial class RemakePanel
{
    public Rect2 UnrestRect => new(Wide - 268, 58, 256, 34);
    /// <summary>The words on the badge, the reason and the advice; null when all is well.</summary>
    public (string Title, string Why, string Advice, bool Bad)? Unrest()
    {
        var b = game.Battle; if (!b.HasPlayer) return null; var (discontent, lonely) = b.PlayerDiscontent; var (updates, _, gold) = b.NextTax; if ((b.Cheats & SkirmishCheats.NoMutiny) != 0) return null;
        bool unpaid = updates > 0 && gold < 0 && b.Gold + gold < 0; int share = Math.Min(100, discontent / 100); bool few = b.WagesNow / 16 <= 30;   // 21E99: the mutiny of the unpaid takes more than thirty men
        if (discontent > 10000) return ("Люди готовы к мятежу", lonely ? "Войско сильное, а соседей у вас нет." : "Причина прежде всего в невыплатах жалованья.", "Исследование успокаивает на 6 %, объявленная вам война на 25 %.", true);
        if (unpaid) return ($"Не хватает на жалованье: {-(b.Gold + gold)}", few ? "Золото кончится. Пока бойцов не больше 30, мятежа не будет." : "Каждая невыплата добавляет 20 % недовольства.", "Нужны золото, фермы или меньше войска.", !few);
        if (lonely) return ($"Недовольство растёт: {share} %", "Войско сильное, а соседей у вас нет.", "Познакомьтесь с соседом: разведайте карту.", share >= 50);
        return discontent >= 1000 ? ($"Недовольство: {share} %", "Больше оно не растёт, но само не проходит.", "Каждое исследование снижает его на 6 %.", share >= 50) : null;
    }
    /// <summary>The third line of the hint: the feast (docs/remake.md, «Праздник»).</summary>
    private string FeastLine()
    {
        var b = game.Battle; if (!b.Feasts) return "";
        return b.FeastWait > 0 ? $"Следующий праздник через {Math.Ceiling(b.FeastWait / 60):0} мин" : $"Щелчок: праздник за {b.FeastPrice} золота, недовольство −{Skirmish.FeastRelief / 100} %";
    }
    private void DrawUnrest()
    {
        if (!overlay.MapActive || Unrest() is not { } now) return; var r = UnrestRect; var color = now.Bad ? RemakeSettings.Bad : RemakeSettings.Warn; bool flash = now.Bad && Time.GetTicksMsec() / 450 % 2 == 0;
        Box(r, new Color("160a05e0"), flash ? color.Lightened(.3f) : color, 2); var c = ToScreen(r.Position + new Vector2(19, 17)); float u = Unit;
        DrawColoredPolygon([c + new Vector2(0, -11) * u, c + new Vector2(12, 10) * u, c + new Vector2(-12, 10) * u], color); Write("!", r.Position + new Vector2(16, 5), 19, Dark, true);
        Write(now.Title, r.Position + new Vector2(40, 6), Fit(_bold, now.Title, 18, r.Size.X - 50), Ink, true);
        if (!r.HasPoint(Mouse)) return; float width = Math.Max(TextWidth(_font, now.Why, 18), TextWidth(_font, now.Advice, 18)) + 28; var hint = new Rect2(Wide - 12 - width, r.End.Y + 6, width, 60);
        string feast = FeastLine(); if (feast != "") width = Math.Max(width, TextWidth(_font, feast, 18) + 28); hint = new Rect2(Wide - 12 - width, r.End.Y + 6, width, feast == "" ? 60 : 84);
        Box(hint, new Color("160a05f0"), Bronze, 2); Write(now.Why, hint.Position + new Vector2(14, 6), 18, Ink); Write(now.Advice, hint.Position + new Vector2(14, 30), 18, Gold);
        if (feast != "") Write(feast, hint.Position + new Vector2(14, 54), 18, game.Battle.FeastWait > 0 || game.Battle.Gold < game.Battle.FeastPrice ? Dim : Ink);
    }
}
