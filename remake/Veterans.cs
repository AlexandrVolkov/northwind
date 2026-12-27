using Godot;
namespace Northwind.Remake;

/// <summary>The named veterans (№ 78): a man of the player with the highest marks of experience gets a name. The panel shows it, the journal tells of his deeds and of his end. The world knows nothing of it: the names lie with the statistics in the save (<see cref="Statistics.Kept.Names"/>).</summary>
public static class Veterans
{
    public static readonly string[] Names =
    [
        "Добрыня", "Ратибор", "Горислав", "Всеслав", "Борислав", "Мстислав", "Ярополк", "Будимир", "Святобор", "Велимир", "Тихомир", "Радогост", "Любомир", "Некрас", "Ждан", "Богдан", "Путята", "Твердислав", "Лютобор", "Судислав",
        "Вышата", "Гостомысл", "Яромир", "Златан", "Милонег", "Невзор", "Остромир", "Переслав", "Рогволд", "Ставр", "Творимир", "Храбр", "Чеслав", "Волк", "Третьяк", "Кудеяр", "Микула", "Позвизд", "Сбыслав", "Бажен",
    ];
    /// <summary>The numbers of the killed the journal tells of.</summary>
    public static readonly int[] Deeds = [10, 25, 50, 100, 200];
    public static bool Worthy(SkirmishActor a) => a is { Team: 0, Alive: true, Structure: false, Scenery: false, Worker: false, Hero: false, Turncoat: false } && a.Source.TemplateFile is "ARMY__01.DAT" or "ARMY__02.DAT" && a.Index02 is not (16 or 26) && RemakeCommands.Rank(a) == 3;
    /// <summary>The first name nobody has borne in this campaign; when all are taken, once more with a number.</summary>
    public static string Next(ICollection<string> borne)
    {
        for (int round = 1; ; round++) foreach (string name in Names) if ((round == 1 ? name : $"{name} {(round == 2 ? "Младший" : $"{round}-й")}") is var full && !borne.Contains(full)) return full;
    }
}
