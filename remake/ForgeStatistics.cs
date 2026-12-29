using Godot;
namespace Northwind.Remake;

/// <summary>C166: the journal view of each people's current forge levels.</summary>
public partial class RemakePanel
{
    private bool ForgeStatisticsView;
    internal bool ForgeStatisticsShown => ForgeStatisticsView;

    /// <summary>Draws the switch and, when selected, the forge levels for <paramref name="who"/>. Negative slots mean the player.</summary>
    private bool DrawForgeStatistics(int who)
    {
        Choice(CountForgeRect, ForgeStatisticsView ? "Сводка" : "Ковка", ForgeStatisticsView);
        if (!ForgeStatisticsView) return false;

        float x = ReturnBox.Position.X + 24, y = ReturnBox.Position.Y + 104;
        string people = who < 0 ? "Вы" : overlay.Journal.NameOf(who);
        string title = $"Уровни народа на этой карте — {people}";
        Write(title, new(x, y), Fit(_bold, title, 23, ReturnBox.Size.X - 48), Gold, true);

        var kinds = Enumerable.Range(0, Skirmish.UpgradeKinds).Select(k => (UpgradeKind)k).ToArray();
        float gap = 28, column = (ReturnBox.Size.X - 48 - gap) / 2, top = y + 48, rowHeight = 47;
        for (int k = 0; k < kinds.Length; k++)
        {
            var kind = kinds[k]; int level = game.Battle.UpgradeLevel(who < 0 ? game.Battle.Rules.PlayerSlot : who, kind);
            float left = x + (k / 7) * (column + gap), lineY = top + (k % 7) * rowHeight;
            string label = $"Ковка — {Skirmish.UpgradeName(kind)}";
            float room = column - 50;
            Write(label, new(left, lineY), Fit(_font, label, 18, room), Ink);
            string value = level == 0 ? "–" : RemakeCommands.Roman(level);
            Write(value, new(left + column, lineY), 19, level == 0 ? Dim : Gold, true, true);
        }
        return true;
    }
}
