using Godot;
namespace Northwind.Remake;

/// <summary>What a thing of the leader does (№ 67), told in the window of the things of the original. What a thing is for in the story is left to the player: such ones are only said to do nothing by themselves (docs/campaign-items.md).</summary>
public partial class RemakePanel
{
    public static string[] ItemText(int code, byte[] entry, double updates)
    {
        int left = entry[0x0e] == 0 ? 9 : entry[0x0e]; string Passes() { double seconds = BitConverter.ToUInt32(entry, 0x15) / updates; return $"Пройдёт само через {(seconds < 90 ? $"{seconds:0} с" : $"{seconds / 60:0} мин")}."; }
        return code switch
        {
            4 or >= 24 and <= 30 => ["Щелчок открывает и показывает, что написано.", "Все найденные рукописи лежат вместе."],
            5 or 7 or 8 or 9 or 10 or 11 or 13 or 20 or 21 or 22 or 23 => ["Сам по себе не действует.", "Храните: такие вещи ещё пригодятся."],
            6 or 12 => ["Один не действует.", "Этому камню нужна пара."],
            14 => ["Сам по себе не действует.", "Храните: такие вещи ещё пригодятся."],
            15 => ["Время от времени часть ваших бойцов разбегается.", Passes()],
            17 => ["Время от времени стирает опыт всех ваших бойцов.", Passes()],
            18 => ["Время от времени уносит 100 золота.", Passes()],
            16 => ["Щелчок, затем место: открывает там карту, 15 на 15 клеток.", $"Осталось раз: {left}."],
            19 => ["Щелчок, затем цель: рядом с ней поднимется облако болезни.", "Хватит на один раз."],
            >= 31 and <= 33 => ["Оружие против одного особого врага.", "На всех остальных не действует и не тратится."],
            35 => ["Щелчок, затем свободное место: там встанет фантом и будет биться за вас.", $"Осталось раз: {left}."],
            _ => [],
        };
    }
    private void DrawItemWords()
    {
        if (ItemHelp() is not var (name, lines)) return;
        var rows = game.Hud.InventoryRows().Select(r => r.Rect).ToList();
        if (rows.Count > 0) { var all = rows.Aggregate((a, b) => a.Merge(b)); var frame = new Rect2(game.HudOrigin + all.Position * game.HudScale, all.Size * game.HudScale).Grow(8 * Unit); DrawRect(frame, new Color("160a05f6")); DrawRect(frame, Bronze, false, 3 * Unit); }
        float width = Math.Max(TextWidth(_bold, name, 23), lines.Select(l => TextWidth(_font, l, 20)).DefaultIfEmpty(0).Max()) + 36; var r = new Rect2(Wide / 2 - width / 2, 782, width, 38 + 24 * lines.Length);
        Box(r, new Color("160a05f6"), Bronze, 2); Write(name, r.Position + new Vector2(18, 4), 23, Gold, true); for (int k = 0; k < lines.Length; k++) Write(lines[k], r.Position + new Vector2(18, 33 + k * 24), 20, k == 0 ? Ink : Dim);
    }
    /// <summary>What stands under the open window of the things: the thing under the pointer, what the chosen one waits for, or how to use the window.</summary>
    public (string Name, string[] Lines)? ItemHelp()
    {
        if (!game.InventoryActive || game.InventoryWindow is not { } window) return null; var b = game.Battle;
        if (window.State != 0xb) return (window.State == 0xc ? "Укажите место на карте" : "Укажите цель на карте", ["Правая кнопка или Esc: отмена."]);
        if (window.Shown is { } code) return (b.ItemName(code), RemakeSettings.On("items") ? ItemText(code, b.ItemRules.Entries[code], b.Rules.TicksPerSecond) : []);
        if (Array.TrueForAll(b.Inventory, c => c == 0)) return ("Вещей у предводителя нет", [$"Щелчок, Esc или {KeySettings.Name("I")}: закрыть."]);
        return ("Вещи предводителя", ["Щелчок по вещи: применить.", $"Щелчок мимо, Esc или {KeySettings.Name("I")}: закрыть."]);
    }
}
