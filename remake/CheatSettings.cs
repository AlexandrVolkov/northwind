using Godot;
using FileAccess = Godot.FileAccess;
namespace Northwind.Remake;

/// <summary>The page «Читы» of the settings (docs/remake.md): the chosen cheats, kept in user://cheats.txt for every battle. <see cref="RemakeOverlay"/> hands them to the running battle.</summary>
public static class CheatSettings
{
    private const string File = "user://cheats.txt";
    private static readonly (SkirmishCheats One, string Text)[] Names =
    [
        (SkirmishCheats.FastUnits, "Мгновенный наём"), (SkirmishCheats.FastBuildings, "Мгновенная стройка"), (SkirmishCheats.FreeUnits, "Бесплатные юниты"), (SkirmishCheats.EndlessStores, "Ресурсы и люди без конца"),
        (SkirmishCheats.OneBlow, "Убивать с одного удара"), (SkirmishCheats.OpenMap, "Открыть карту"), (SkirmishCheats.NoMutiny, "Без мятежа"),
    ];
    public static SkirmishCheats Chosen { get; private set; }

    public static IEnumerable<(string Text, bool On, Action Do)> Rows() => Names.Select(n => (n.Text, (Chosen & n.One) != 0, (Action)(() => Set(Chosen ^ n.One))));
    public static void Set(SkirmishCheats chosen, bool keep = true)
    {
        Chosen = chosen; if (!keep) return;
        using var file = FileAccess.Open(File, FileAccess.ModeFlags.Write); file?.StoreString(chosen.ToString());
    }
    public static void Load() { if (FileAccess.FileExists(File) && Enum.TryParse<SkirmishCheats>(FileAccess.GetFileAsString(File), out var kept)) Chosen = kept; }
}
