namespace Northwind;

public sealed partial class Skirmish
{
    // C167: local identity and hostility at UI boundaries, never a national war.
    public bool IsLocalLegend(SkirmishActor actor) => LegendTracking && LegendSite(actor) != null;
    public bool IsLegendNation(int owner) => LegendTracking && owner == LegendOwner;
    public string? LegendStory(SkirmishActor actor) => LegendSite(actor)?.Story;
    public const string LocalLegendStatus = "Местная легенда · враждебна всем";
    public bool TryTakeLegends()
    {
        if (Legends) return true;
        if (Map.MapNumber == 1 && (LegendOwner >= Diplomacy.Count || LegendOwner == Rules.PlayerSlot
            || Actors.Any(a => a.Record[3] == LegendOwner) || ObjectPool.Length(LegendOwner) != 1)) return false;
        TakeLegends(); return true;
    }
}

public partial class SkirmishMain
{
    // C167: the original forest contour must use the wide ratio for a local legend.
    internal int ForestHealthPalette(SkirmishActor actor)
    {
        bool legend = Battle.IsLocalLegend(actor);
        int health = legend ? actor.Health : actor.Record[0x19], maximum = legend ? actor.MaxHealth : actor.Parameters[0x45];
        return health > maximum / 2 ? 0xb0 : health > maximum / 4 ? 0x31 : 0xfe;
    }
}
