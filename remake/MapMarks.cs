using Godot;
namespace Northwind.Remake;

/// <summary>What the player has seen and may want to find again, on the small map: chests, things on the ground, hermits, the ways to the neighbouring maps. Every kind can be hidden (the page «Помощь»).</summary>
public sealed class MapMarks(SkirmishMain game)
{
    public enum Kind { Chest, Thing, Hermit, Exit, March }   // G190
    public sealed record Mark(Kind Kind, Vector2I Cell, int Direction = -1);
    public static string Help(Kind kind) => kind switch { Kind.Chest => "chests", Kind.Thing => "things", Kind.Hermit => "hermits", Kind.March => "marches", _ => "exits" };   // G190
    private Skirmish? _battle; private long _next; private List<Mark> _marks = [];
    public IReadOnlyList<Mark> Marks { get { Look(); return _marks; } }

    /// <summary>The chests and the jars of the hermits; a trap among them looks here like the others, as it does on the ground.</summary>
    private static Kind? KindOf(SkirmishActor a) => Skirmish.IsGroundItem(a) || Skirmish.IsManuscript(a) ? Kind.Thing : Skirmish.IsHermit(a) ? Kind.Hermit : a.Source.TemplateFile == "ARMY__03.DAT" && a.Source.TemplateIndex is 1 or 9 or 10 or 11 or 29 or 30 or 33 ? Kind.Chest : null;
    private void Look()
    {
        var b = game.Battle; if (_battle == b && b.UpdatesRun < _next) return; _battle = b; _next = b.UpdatesRun + 9; int me = b.Rules.PlayerSlot;
        _marks = [.. b.Actors.Where(a => a.Alive && !a.Removed && !Skirmish.IsHidden(a) && game.Explored(a.Cell) && !b.HiddenFrom(a, me)).Select(a => KindOf(a) is { } kind ? new Mark(kind, a.Cell) : null).OfType<Mark>(), .. Exits(), .. b.ActiveMarchMarks().Select(m => new Mark(Kind.March, m.Cell, m.Going ? 1 : 0))];   // G190
        _marks.RemoveAll(m => !RemakeSettings.On(Help(m.Kind)));
    }
    /// <summary>For every side with a neighbour: the middle of the longest open stretch of the edge the player has seen.</summary>
    private IEnumerable<Mark> Exits()
    {
        if (game.CurrentPlace() is not { } here) yield break; var b = game.Battle; int w = b.Map.Width, h = b.Map.Height; var episode = CampaignEpisode.Load();
        foreach (var (direction, _) in Trek.Sides)
        {
            var (dx, dy) = OriginalCampaignExit.Steps[direction]; int map = episode.MapAt(here.X + dx, here.Y + dy); if (map == 0 || !MapAssets.Exists(map)) continue;
            int length = dx != 0 ? h : w, best = 0, end = 0, run = 0; Vector2I At(int k) => dx != 0 ? new(dx > 0 ? w - 1 : 0, k) : new(k, dy > 0 ? h - 1 : 0);
            for (int k = 0; k < length; k++) { var c = At(k); run = game.Explored(c) && b.CanStand(b.Hero, c) ? run + 1 : 0; if (run > best) { best = run; end = k; } }
            if (best > 0) yield return new(Kind.Exit, At(end - best / 2), direction);
        }
    }
}
