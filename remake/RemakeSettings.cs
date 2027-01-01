using Godot;
namespace Northwind.Remake;

/// <summary>What the player chose in the window «Настройки» (docs/remake.md), kept in user://remake.cfg.</summary>
public static class RemakeSettings
{
    private const string File = "user://remake.cfg";
    /// <summary>The sizes of the panel in per cent.</summary>
    public static readonly int[] Sizes = [80, 90, 100, 110, 120];
    public static int Size { get; private set; } = 100;
    public static bool ColorBlind { get; private set; }
    /// <summary>The pictures between the updates of the world and the even scroll (<see cref="Motion"/>).</summary>
    public static bool Smooth { get; private set; } = true;
    /// <summary>The enlarged pictures (<see cref="HdPictures"/>); false: the pixels of 1999.</summary>
    public static bool Hd { get; private set; } = true;
    /// <summary>The border of the reach of the chosen shooters and towers.</summary>
    public static bool Reach { get; private set; } = true;
    /// <summary>What the settlements do while the leader is away (0: as in the original).</summary>
    public static AbsenceOrder Absence { get; private set; }
    /// <summary>The buildings improve by themselves while the stores are full (<see cref="Skirmish.NextAutoGrade"/>).</summary>
    public static bool AutoGrade { get; private set; } = true;
    public static void ImproveAlone(bool on) { AutoGrade = on; Save(); }
    public static void Leave(AbsenceOrder order) { Absence = order; Save(); }
    /// <summary>The helpers the player can switch off (the page «Помощь»).</summary>
    public static readonly (string Id, string Text, bool Usual)[] Helps =
    [
        ("work", "Рабочие сами возвращаются к делу", true), ("ranks", "Знаки опыта на портретах", true), ("kills", "Число убитых на портретах", true), ("rebuild", "Контуры погибших зданий", true), ("tips", "Подсказка у указателя: удар и защита", true), ("gates", "Тревога закрывает все ворота", false), ("careful", "Осторожный герой: отходит сам при трети здоровья", false),
        ("strip", "Полоса зданий: что готовится и кто без дела", true), ("shades", "Контуры бойцов за домами и в лесу", true), ("land", "Земля отшельников и предупреждение", true), ("adviser", "Советник: почему поселение не растёт", true), ("summary", "Сводка после загрузки", true), ("items", "Что делает вещь, в окне вещей", true),
        ("chests", "Сундуки на миникарте", true), ("things", "Вещи на миникарте", true), ("hermits", "Отшельники на миникарте", true), ("exits", "Выходы с карты на миникарте", true), ("marches", "Походы на миникарте", true),   // G190
        ("border", "Граница своего поселения", true), ("crews", "Число рабочих у шахт и лесопилок", true), ("traces", "Следы боя на земле", true), ("peeking", "ИИ видит только то, что видели его люди", true), ("slowdown", "Нападение и новая волна сбрасывают скорость на ×1", false),
    ];
    private static readonly Dictionary<string, bool> Chosen = Helps.ToDictionary(h => h.Id, h => h.Usual);
    public static bool On(string id) => Chosen[id];
    public static void Turn(string id, bool on) { Chosen[id] = on; Save(); }
    private static readonly int[] Loud = [100, 100, 100];
    /// <summary>The loudness in per cent (the page «Звук»).</summary>
    public static int Loudness(Volume.Kind kind) => Loud[(int)kind];
    public static void SetLoudness(Volume.Kind kind, int share) { Loud[(int)kind] = Math.Clamp(share, 0, 100); Save(); }
    /// <summary>False: nothing is written (the checks).</summary>
    public static bool Keep { get; set; } = true;

    // The usual colours are green, yellow and red; the other set (blue, yellow, vermilion) does not lean on red against green.
    public static Color Good => new(ColorBlind ? "56b4e9" : "79cf46");
    public static Color Warn => new(ColorBlind ? "f0e442" : "e2b23a");
    public static Color Bad => new(ColorBlind ? "e8640a" : "dd4a30");

    public static void Set(int? size = null, bool? colorBlind = null, bool? smooth = null, bool? hd = null, bool? reach = null)
    {
        Size = Sizes.Contains(size ?? Size) ? size ?? Size : 100; ColorBlind = colorBlind ?? ColorBlind; Smooth = smooth ?? Smooth; Hd = hd ?? Hd; Reach = reach ?? Reach; Save();
    }
    public static void Save()
    {
        if (!Keep) return;
        var file = new ConfigFile(); file.SetValue("look", "size", Size); file.SetValue("look", "color_blind", ColorBlind); file.SetValue("look", "smooth", Smooth); file.SetValue("look", "hd", Hd); file.SetValue("look", "reach", Reach);
        file.SetValue("help", "absence", (int)Absence); file.SetValue("help", "auto_grade", AutoGrade); foreach (var help in Helps) file.SetValue("help", help.Id, On(help.Id)); foreach (var (kind, _, _) in Volume.Kinds) file.SetValue("sound", kind.ToString(), Loudness(kind));
        foreach (var act in KeySettings.All) if (KeySettings.Of(act.Id) != act.Usual) file.SetValue("keys", act.Id, KeySettings.Of(act.Id).ToString());
        file.Save(File);
    }
    public static void Load()
    {
        var file = new ConfigFile(); if (file.Load(File) != Error.Ok) return;
        int size = file.GetValue("look", "size", 100).AsInt32(); Size = Sizes.Contains(size) ? size : 100; ColorBlind = file.GetValue("look", "color_blind", false).AsBool(); Smooth = file.GetValue("look", "smooth", true).AsBool(); Hd = file.GetValue("look", "hd", true).AsBool(); Reach = file.GetValue("look", "reach", true).AsBool();
        AutoGrade = file.GetValue("help", "auto_grade", true).AsBool(); Absence = (AbsenceOrder)Math.Clamp(file.GetValue("help", "absence", 0).AsInt32(), 0, 2); foreach (var (kind, _, _) in Volume.Kinds) Loud[(int)kind] = Math.Clamp(file.GetValue("sound", kind.ToString(), 100).AsInt32(), 0, 100); foreach (var help in Helps) Chosen[help.Id] = file.GetValue("help", help.Id, help.Usual).AsBool();
        KeySettings.Read(file.HasSection("keys") ? file.GetSectionKeys("keys").ToDictionary(k => k, k => file.GetValue("keys", k).AsString()) : []);
    }
}

/// <summary>The keys of the remake. The digits, F5, F9…F11 and Escape are fixed; so is the grid of letters of the buildings, which goes by the place of the button.</summary>
public static class KeySettings
{
    /// <summary>An order of units has the letter of its button as the id and stands at a cell of the card; the others work everywhere.</summary>
    public sealed record Act(string Id, string Text, Key Usual, int Cell = -1) { public bool Order => Cell >= 0; }
    public static readonly Act[] All =
    [
        new("hero", "Главный герой", Key.F1), new("army", "Всё войско", Key.F2), new("worker", "Рабочий без дела", Key.F3), new("castle", "К замку", Key.Backspace), new("event", "К последнему событию", Key.Space),
        new("alarm", "Тревога: рабочих к замку", Key.F6), new("houses", "Уровни зданий", Key.Y), new("neighbours", "Соседи", Key.Home), new("workers", "Рабочие", Key.Pageup), new("gates", "Все ворота", Key.End), new("tribute", "Собрать дань", Key.Insert), new("swap", "Захватывать / ломать", Key.O), new("keys", "Памятка клавиш (держать)", Key.Quoteleft), new("kinds", "Типы бойцов в отряде", Key.Tab), new("pause", "Пауза", Key.Pause), new("faster", "Быстрее", Key.Equal), new("slower", "Медленнее", Key.Minus), new("map", "Карта похода", Key.N), new("journal", "Журнал", Key.J), new("graphics", "Графика: новая / 1999", Key.F12), new("saves", "Сохранения", Key.F8), new("settings", "Настройки", Key.F7),   // G190, G191
        new("M", "Идти", Key.M, 0), new("S", "Стоять", Key.S, 1), new("H", "Держать позицию", Key.H, 2), new("P", "Патруль", Key.P, 3), new("A", "Атаковать", Key.A, 4), new("C", "Захватить", Key.C, 5),
        new("G", "Рубить лес", Key.G, 5), new("V", "Работать в шахте", Key.V, 6), new("K", "Отнести груз", Key.K, 7), new("L", "Идти вместе", Key.L, 7), new("F", "Построиться", Key.F, 6), new("T", "Отступить", Key.T, 9), new("B", "Построить", Key.B, 10), new("I", "Вещи", Key.I, 11), new("U", "В поход", Key.U, 14), new("R", "Отвести раненых", Key.R, 8), new("E", "Выбрать опытных", Key.E, 12), new("W", "Выбрать раненых", Key.W, 13),
    ];
    private static readonly Dictionary<string, Key> Chosen = All.ToDictionary(a => a.Id, a => a.Usual);

    public static Key Of(string id) => Chosen.TryGetValue(id, out var key) ? key : Key.None;
    /// <summary>What a key does everywhere; null for a letter of an order.</summary>
    public static string? Everywhere(Key key) => All.FirstOrDefault(a => !a.Order && Chosen[a.Id] == key)?.Id;
    /// <summary>The key belonged to an action before the player moved it: the port must not get it, its F3 loads a save.</summary>
    public static bool Moved(Key key) => All.Any(a => !a.Order && a.Usual == key);
    /// <summary>The letter of an order on the card.</summary>
    public static string Letter(string id) => Chosen.TryGetValue(id, out var key) ? key.ToString() : id;
    public static string Name(Key key) => key switch { Key.Space => "Пробел", Key.Equal => "+", Key.Minus => "−", Key.Period => ".", Key.Comma => ",", Key.Slash => "/", Key.Semicolon => ";", Key.Quoteleft => "`", Key.Bracketleft => "[", Key.Bracketright => "]", _ => OS.GetKeycodeString(key) };
    public static string Name(string id) => Name(Of(id));

    public static bool ByNames => All.All(a => Chosen[a.Id] == a.Usual);
    public static bool ByGrid => All.All(a => Chosen[a.Id] == Grid(a));
    private static Key Grid(Act act) => act.Order ? (Key)RemakeCommands.Grid[act.Cell] : act.Usual;
    /// <summary>A ready set: the letters by the names of the orders, or by their places on the card.</summary>
    public static void Use(bool grid) { foreach (var act in All) Chosen[act.Id] = grid ? Grid(act) : act.Usual; RemakeSettings.Save(); }

    private static readonly Key[] Free = [Key.F1, Key.F2, Key.F3, Key.F6, Key.F7, Key.F8, Key.F12, Key.Space, Key.Tab, Key.Backspace, Key.Pause, Key.Equal, Key.Minus, Key.Period, Key.Comma, Key.Slash, Key.Semicolon, Key.Quoteleft, Key.Bracketleft, Key.Bracketright,
        Key.Insert, Key.Delete, Key.Home, Key.End, Key.Pageup, Key.Pagedown];
    /// <summary>The worker's orders and the soldiers' never stand on one card, so they may share a letter.</summary>
    private static bool Apart(Act a, Act b) => a.Order && b.Order && (Soldiers.Contains(a.Id) && Workers.Contains(b.Id) || Soldiers.Contains(b.Id) && Workers.Contains(a.Id));
    private static readonly string[] Soldiers = ["C", "L", "F", "T"], Workers = ["G", "V", "K"];
    /// <summary>Gives the key to the action; the one that had it gets the old key. The answer says why it cannot be done.</summary>
    public static string? Bind(string id, Key key)
    {
        var act = All.First(a => a.Id == id); bool letter = key is >= Key.A and <= Key.Z;
        if (act.Order ? !letter : !letter && !Free.Contains(key)) return act.Order ? "Приказу подходит только буква" : "Эта клавиша занята игрой";
        if (!act.Order && letter && RemakeCommands.Grid.Contains(key.ToString())) return "Буквы QWERT, ASDFG и ZXCVB нужны постройкам";
        if (All.FirstOrDefault(a => a.Order != act.Order && Chosen[a.Id] == key) is { } other) return $"Клавиша занята: {other.Text}";
        var old = Chosen[id]; if (old == key) return null;
        foreach (var holder in All.Where(a => a.Id != id && Chosen[a.Id] == key && !Apart(a, act)).ToList()) Chosen[holder.Id] = old;
        Chosen[id] = key; RemakeSettings.Save(); return null;
    }
    public static void Read(Dictionary<string, string> kept)
    {
        foreach (var act in All) Chosen[act.Id] = act.Usual;
        foreach (var act in All) if (kept.TryGetValue(act.Id, out var name) && Enum.TryParse<Key>(name, out var key) && (key is >= Key.A and <= Key.Z || !act.Order && Free.Contains(key))) Chosen[act.Id] = key;
        if (!kept.ContainsKey("K") && All.Any(a => a.Id != "K" && Chosen[a.Id] == Key.K)) Chosen["K"] = Key.C;   // K was free until 27.12, the load was on C
        // A file written by hand may give one key to two actions: then the usual set is safer.
        if (All.Any(a => All.Any(b => a.Id != b.Id && Chosen[a.Id] == Chosen[b.Id] && !Apart(a, b)))) foreach (var act in All) Chosen[act.Id] = act.Usual;
    }
}
