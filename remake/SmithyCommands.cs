using Godot;
namespace Northwind.Remake;

/// <summary>The smithy on the command card (docs/remake.md): its place on the list of the castle and the two pages of its upgrades, the weapons above the armour of the same troops.</summary>
public sealed partial class RemakeCommands
{
    private static readonly UpgradeKind[] Common =
        [UpgradeKind.ArchersAttack, UpgradeKind.FootAttack, UpgradeKind.HorseAttack, UpgradeKind.SiegeAttack, UpgradeKind.Walls, UpgradeKind.ArchersArmour, UpgradeKind.FootArmour, UpgradeKind.HorseArmour, UpgradeKind.SiegeArmour, UpgradeKind.Training];
    private static readonly UpgradeKind[] Special = [UpgradeKind.ArchersReach, UpgradeKind.FootBandage, UpgradeKind.HorseSpeed, UpgradeKind.SiegeAim];
    private int _page; private uint _pageOf;

    /// <summary>The name with the number of the level, where there are several.</summary>
    public static string LevelName(UpgradeKind kind, int level) => Skirmish.MaxLevel(kind) > 1 ? $"{Skirmish.UpgradeName(kind)} {new string('I', level)}" : Skirmish.UpgradeName(kind);

    private void AddSmithy(List<RemakeCommand> card)
    {
        var b = game.Battle; int me = b.Rules.PlayerSlot; if (!b.Rules.Smithy || Single is not { Alive: true, Team: 0, ConstructionRemaining: <= 0 } house) return;
        if (house.Id == b.PlayerCastle.Id)
        {
            int cell = card.Exists(c => c.Cell == 10) ? Enumerable.Range(0, Cells).FirstOrDefault(k => card.TrueForAll(c => c.Cell != k), -1) : 10; if (cell < 0) return; bool known = b.KnowsSmithy(me);
            card.Add(new(cell, Grid[cell].ToString(), "Кузница", null, new(b.TemplateOf(12), 12, game.BeginSmithyPlacement), known && b.CanAfford(Skirmish.SmithyPrice), game.PlacingSmithy, Smithy: true, Why: known ? "" : "Сначала постройте казарму"));
        }
        if (!house.Smithy) return;
        if (_pageOf != house.Id) { _pageOf = house.Id; _page = 0; }
        var kinds = _page == 0 ? Common : Special;
        for (int cell = 0; cell < kinds.Length; cell++)
        {
            var kind = kinds[cell]; int level = b.UpgradeLevel(me, kind); bool whole = level >= Skirmish.MaxLevel(kind), busy = b.Forging(me, kind);
            string why = whole ? "Больше улучшать нечего" : busy ? "Уже в работе" : !b.KnowsUpgrade(me, kind) ? Skirmish.BranchOf(kind) == UpgradeBranch.Horse ? "Сначала нужна конюшня" : "Сначала откройте осадные машины"
                : !b.CanForge(house, kind) ? "Очередь кузницы полна" : b.MissingResources(game.Battle.UpgradeCost(kind, level + 1).Price);
            card.Add(new(cell, Grid[cell].ToString(), LevelName(kind, Math.Min(level + 1, Skirmish.MaxLevel(kind))), null, null, why == "", busy, Upgrade: kind, Why: why));
        }
        card.Add(_page == 0 ? new(10, "Z", "Особые улучшения", null, null, true, false, Page: 1) : new(10, "Z", "Назад к оружию и броне", null, null, true, false, Page: 0));
    }
}
