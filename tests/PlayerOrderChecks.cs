using Godot;
using Northwind;

public partial class TestRunner
{
    /// <summary>The orders of the buttons (4749..4759, 485D..4864, 6243..624C) reach a man who is on his way to a far enemy: «Стоять» stops him, «Идти» sends him elsewhere, a new attack is taken from any state.</summary>
    private void PlayerOrderChecks()
    {
        using var battle = DeathBattle(1); var hero = battle.Hero; var mage = battle.SceneryObjects.First(Skirmish.IsMage);
        battle.Attack([hero.Id], mage.Id); battle.Attack([hero.Id], mage.Id); Pass(battle, 100);
        Check(hero.Stepping && hero.Target == mage.Id, "The hero goes to the far enemy he was sent against");
        battle.Stop([hero.Id]); Pass(battle, 30); var stood = hero.Cell; Pass(battle, 60);
        Check(hero.Cell == stood && !hero.Stepping && hero.Goal == null && (hero.Record[0x14] & 7) == 0, $"«Стоять» stops him on the way ({stood} -> {hero.Cell})");
        // 8CBB asks for the walk only when the cell of the target differs from +22/+23, which still hold it after «Стоять»: the same standing target is not walked to again until another point was ordered (as in the original).
        battle.Attack([hero.Id], mage.Id); Pass(battle, 60);
        Check(hero.Cell == stood && (hero.Record[0x14] & 7) == 0, "The same standing target right after «Стоять» is not taken (8CBB)");
        var to = Enumerable.Range(2, 6).SelectMany(d => new[] { new Vector2I(d, 0), new Vector2I(-d, 0), new Vector2I(0, -d) }).Select(d => hero.Cell + d).First(c => Free(battle, c));
        battle.Move([hero.Id], to); Pass(battle, 20); battle.Attack([hero.Id], mage.Id); Pass(battle, 40);
        Check(hero.Stepping && (hero.Record[0x14] & 7) == 2 && hero.Record[0x22] == mage.Cell.X, $"The attack ordered on the way of a move turns him to the enemy ({hero.Cell})");
        to = Enumerable.Range(2, 6).SelectMany(d => new[] { new Vector2I(d, 0), new Vector2I(-d, 0), new Vector2I(0, -d) }).Select(d => hero.Cell + d).First(c => Free(battle, c));
        Check(battle.Move([hero.Id], to) == 1, "The move is accepted while he steps"); Pass(battle, 160);
        Check(hero.Cell == to && !hero.Stepping && (hero.Record[0x14] & 7) == 0, $"«Идти» takes him off the attack to the place ({to}, he is at {hero.Cell})");
        var next = to + new Vector2I(0, -3); battle.Move([hero.Id], next); Pass(battle, 12); battle.Move([hero.Id], to); Pass(battle, 80);
        Check(hero.Cell == to, $"A second move replaces the first one ({hero.Cell})");
    }
}
