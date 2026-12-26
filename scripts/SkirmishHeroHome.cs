using Godot;
namespace Northwind;

/// <summary>The way of a fallen leader to a castle on another map (<see cref="SkirmishRules.HeroReturns"/>, off in the port).</summary>
public partial class SkirmishMain
{
    private void SendHeroHome()
    {
        if (Battle.HeroNeedsHome && CastleElsewhere() != null) Battle.PromiseHeroHome();
        if (!Battle.HeroGoesHome || CurrentPlace() is not { } here || CastleElsewhere() is not { } home) return;
        Travel(CampaignEpisode.Load().MapAt(home.X, home.Y), home.X, home.Y, home.Px, home.Py, here);
    }
    /// <summary>The nearest place of the campaign the leader has left with a standing castle of his, and the point under its wall.</summary>
    private (int X, int Y, uint Px, uint Py)? CastleElsewhere()
    {
        if (CurrentPlace() is not { } here) return null; var episode = CampaignEpisode.Load();
        foreach (var place in _left.Keys.OrderBy(p => Math.Max(Math.Abs(p.X - here.X), Math.Abs(p.Y - here.Y))).ThenBy(p => Math.Abs(p.X - here.X) + Math.Abs(p.Y - here.Y)).ThenBy(p => p).ToList())
        {
            int map = episode.MapAt(place.X, place.Y); if (map == 0 || !MapAssets.Exists(map)) continue;
            if (_left[place].World is not { } world)
            {   // known only from a loaded save
                int current = MapAssets.Current; MapAssets.Current = map;
                try { world = RestoreSkirmish(SkirmishSave.Unpack(_left[place].Save.Saved)); } finally { MapAssets.Current = current; }
                _left[place] = _left[place] with { World = world };
            }
            if (world.HeroCastle() is not { } castle) continue;
            return (place.X, place.Y, (uint)castle.Position.X, (uint)Math.Min(castle.Position.Y + 112, world.Map.Height * 32 - 80));
        }
        return null;
    }
}
