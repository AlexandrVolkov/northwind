namespace Northwind.Remake;

/// <summary>The page «Читы» of the settings (docs/remake.md): the cheats of the game that is being played. A new game begins without them, a loaded one has those of its save, on the way to another map they go along. <see cref="RemakeOverlay"/> hands them to the running battle.</summary>
public static class CheatSettings
{
    private static readonly (SkirmishCheats One, string Text)[] Names =
    [
        (SkirmishCheats.FastUnits, "Мгновенный наём"), (SkirmishCheats.FastBuildings, "Мгновенная стройка"), (SkirmishCheats.FreeUnits, "Бесплатные юниты"), (SkirmishCheats.EndlessStores, "Ресурсы и люди без конца"),
        (SkirmishCheats.OneBlow, "Убивать с одного удара"), (SkirmishCheats.OpenMap, "Открыть карту"), (SkirmishCheats.NoMutiny, "Без мятежа"),
    ];
    public static SkirmishCheats Chosen { get; private set; }

    public static IEnumerable<(string Text, bool On, Action Do)> Rows() => Names.Select(n => (n.Text, (Chosen & n.One) != 0, (Action)(() => Set(Chosen ^ n.One))));
    public static void Set(SkirmishCheats chosen) => Chosen = chosen;
}
