using Godot;
namespace Northwind.Remake;

/// <summary>While its key is held, every action with the player's own keys stands over the game.</summary>
public partial class RemakePanel
{
    private static readonly (string Key, string Text)[] Mouse_ =
    [
        ("1–9", "Группа; дважды: показать"), ("Ctrl+1–9", "Запомнить группу"), ("Shift+1–9", "Добавить в группу"), ("Ctrl+F5–F8", "Запомнить место"), ("Shift+F5–F8", "К месту"), ("Shift+приказ", "Приказ после других"), ("Ctrl+щелчок", "Все такие же на экране"),
        ("Двойной щелчок", "Все такие же на экране"), ("Alt", "Здоровье всех"), ("Shift+заказ", "Заказать пятерых"), ("Колесо над бойцом", "Сколько держать"), ("F5 / F9", "Сохранить / загрузить"), ("F10", "Меню"), ("F11", "Во весь экран"), ("Enter", "Все бойцы на экране"), ("Ctrl+A", "Всё войско"), ("Esc", "Закрыть окно, снять приказ"),
    ];
    /// <summary>Tests: as if the key were held.</summary>
    public bool KeysShown { get; set; }
    private void DrawKeys()
    {
        if (!overlay.MapActive || overlay.WindowOpen || !(KeysShown || Input.IsPhysicalKeyPressed(KeySettings.Of("keys")))) return;
        var everywhere = KeySettings.All.Where(a => !a.Order).Select(a => (KeySettings.Name(a.Id), a.Text)); var orders = KeySettings.All.Where(a => a.Order).Select(a => (KeySettings.Name(a.Id), a.Text));
        var columns = new (string Title, List<(string Key, string Text)> Rows)[] { ("Везде", [.. everywhere]), ("Приказы выбранным", [.. orders]), ("Мышь и группы", [.. Mouse_]) };
        const float wide = 330, line = 31; float height = 70 + columns.Max(c => c.Rows.Count) * line; var box = new Rect2(Wide / 2 - wide * 1.5f - 24, 70, wide * 3 + 48, height);
        DrawRect(new Rect2(box.Position * Unit, box.Size * Unit), new Color("160a05ee")); DrawRect(new Rect2(box.Position * Unit, box.Size * Unit), Bronze, false, 2 * Unit);   // not in the moving part of the layout: the box is as high as it needs
        for (int c = 0; c < columns.Length; c++)
        {
            var at = box.Position + new Vector2(24 + c * wide, 14); Line(columns[c].Title, at, 23, Gold, true); at.Y += 40;
            foreach (var (key, text) in columns[c].Rows)
            {
                float room = Math.Max(54, TextWidth(_bold, key, 18) + 18); var cap = new Rect2(at * Unit, new Vector2(room, 26) * Unit); DrawRect(cap, Well); DrawRect(cap, Edge, false, 1.5f * Unit);
                Line(key, at + new Vector2(room / 2 - TextWidth(_bold, key, 18) / 2, 1), 18, Gold, true); Line(text, at + new Vector2(room + 10, 0), Fit(_font, text, 19, wide - room - 26), Ink, false); at.Y += line;
            }
        }
        void Line(string text, Vector2 at, float size, Color color, bool bold) { var font = bold ? _bold : _font; int px = Math.Max(6, Mathf.RoundToInt(size * Unit)); DrawString(font, at * Unit + new Vector2(0, font.GetAscent(px)), text, HorizontalAlignment.Left, -1, px, color); }
    }
}
