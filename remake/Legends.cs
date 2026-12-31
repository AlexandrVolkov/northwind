namespace Northwind.Remake;

// C167: campaign policy only. The port has no overlay; Survival keeps its own encounters.
public partial class RemakeOverlay
{
    private Skirmish? _legendNoticeWorld;
    private bool _legendNoticeShown;
    public const string LegendBusyNotice = "Легенды сейчас не появились: их место занято.";
    /// <summary>For the checks (remake-campaign with REMAKE_LEGENDS=0): the legends stay away when false.</summary>
    internal static bool LegendsOn = true;
    internal void TickLegends()
    {
        if (!game.ReadyToPlay || !LegendsOn) return;
        var battle = game.Battle;
        if (!ReferenceEquals(_legendNoticeWorld, battle)) { _legendNoticeWorld = battle; _legendNoticeShown = false; }
        if (battle.Map.MapNumber != 1 || battle.Survival || battle.Legends || battle.Outcome != "") return;
        if (!battle.TryTakeLegends() && !_legendNoticeShown && MapActive)
        { _legendNoticeShown = true; Tell(LegendBusyNotice); }
    }
}
