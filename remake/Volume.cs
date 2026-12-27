using Godot;
namespace Northwind.Remake;

/// <summary>The loudness of the battle, of the world and of the signals apart (№ 69).</summary>
public static class Volume
{
    public enum Kind { Battle, World, Signals }
    public static readonly (Kind Kind, string Title, string What)[] Kinds = [(Kind.Battle, "Бой", "удары, стрелы, камни, крики"), (Kind.World, "Мир", "ветер, вода, лес, мельницы, звери"), (Kind.Signals, "Сигналы", "приказы, кнопки, сообщения")];
    public static readonly int[] Steps = [0, 25, 50, 75, 100];
    /// <summary>The voices of the buildings and the workers in the banks of the settlements (the calls of FS:129, docs/sound-events.md).</summary>
    private static readonly int[] Settled = [4, 9, 10, 11, 12, 13, 14], Horde = [0, 5, 6, 7];
    public static Kind Of(string bank, int id, bool placed) => bank switch
    {
        "WORK.FX" => placed ? Kind.World : Kind.Signals, "MAP_1.FX" or "ARMY__05.FX" => Kind.World,
        "ARMY__02.FX" when Settled.Contains(id) => Kind.World, "ARMY__01.FX" when Horde.Contains(id) => Kind.World, _ => Kind.Battle,
    };
    public static float Share(string bank, int id, bool placed) => RemakeSettings.Loudness(Of(bank, id, placed)) / 100f;
}
