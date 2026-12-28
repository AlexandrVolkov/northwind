using Godot;
namespace Northwind.Remake;

/// <summary>«Осторожный герой»: with a third of his health left the leader withdraws by himself to his men or to the castle. Switched on beside his portrait; an order of the player given afterwards is not disputed.</summary>
public sealed class CarefulHero(SkirmishMain game, AttackMove marches)
{
    private const int Danger = 9, Again = 400;   // cells to an enemy; updates before he may go once more: about 22 s
    private Skirmish? _battle; private bool _gone; private long _since;
    public Action<string>? Tell { get; set; }
    public void Tick()
    {
        var b = game.Battle; if (_battle != b) { _battle = b; _gone = false; } if (!RemakeSettings.On("careful") || b.Paused || b.Outcome != "" || !b.Rules.Retreats || b.Hero is not { Alive: true, Removed: false } hero) return;
        if (hero.Health * 2 > hero.MaxHealth || _gone && b.UpdatesRun - _since > Again) _gone = false;
        if (_gone || hero.Health * 3 > hero.MaxHealth || hero.Withdraws != null) return;
        var foes = b.Actors.Where(f => f.Rules.Damage > 0 && marches.Threatens(b, f)).Select(f => f.Cell).ToList();
        if (!foes.Any(f => Far(f, hero.Cell) <= Danger) || Refuge(b, hero, foes) is not { } place) return;
        AttackMove.LeaveSquads(b, [hero]); if (!b.Retreat([hero.Id], place.Cell)) return; _gone = true; _since = b.UpdatesRun; game.InterfaceSound(Alerts.WithdrawSound); Tell?.Invoke($"Герой ранен и отходит {place.Where}");
    }
    private static int Far(Vector2I a, Vector2I c) => Math.Max(Math.Abs(a.X - c.X), Math.Abs(a.Y - c.Y));
    /// <summary>The castle, or five of his men together away from the enemies when they are twice as near.</summary>
    private static (Vector2I Cell, string Where)? Refuge(Skirmish b, SkirmishActor hero, List<Vector2I> foes)
    {
        (Vector2I Cell, string Where)? home = b.PlayerCastle is { Alive: true, Team: 0 } castle ? (castle.Cell + new Vector2I(0, castle.Parameters[4] / 2 + 3), "к замку") : null;
        var men = b.Actors.Where(a => a is { Team: 0, Alive: true, Structure: false, Worker: false, Hero: false }).ToList();
        var squad = men.Where(a => foes.All(f => Far(f, a.Cell) > Danger) && men.Count(m => Far(m.Cell, a.Cell) <= 4) >= 5).OrderBy(a => Far(a.Cell, hero.Cell)).ThenBy(a => a.Id).FirstOrDefault();
        return squad != null && (home == null || Far(squad.Cell, hero.Cell) * 2 <= Far(home.Value.Cell, hero.Cell)) ? (squad.Cell, "к своим") : home;
    }
}
