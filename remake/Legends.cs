using Godot;
namespace Northwind.Remake;

// C167: campaign policy only. The port has no overlay; Survival keeps its own encounters.
public partial class RemakeOverlay
{
    private Skirmish? _legendNoticeWorld;
    private bool _legendNoticeShown;
    public static string LegendWonNotice(string name) => $"Победа! Повержена местная легенда: {name}";
    public const string LegendBusyNotice = "Легенды сейчас не появились: их место занято.";
    /// <summary>For the checks (remake-campaign with REMAKE_LEGENDS=0): the legends stay away when false.</summary>
    internal static bool LegendsOn = true;
    internal void TickLegends()
    {
        if (!game.ReadyToPlay || !LegendsOn) return;
        var battle = game.Battle;
        if (!ReferenceEquals(_legendNoticeWorld, battle))
        {
            _legendNoticeWorld = battle; _legendNoticeShown = false;
            battle.LegendFell = (site, won) =>   // 31.12: the victory over a legend, on the screen and in the list of the alerts
            {
                var at = site.Actor?.Position ?? (Vector2)(site.Home * 32 + Vector2I.One * 16);
                if (won) { Tell(LegendWonNotice(site.Name)); Alerts.Say($"Повержена местная легенда: {site.Name}", at, false); }
                else Alerts.Say($"Местная легенда {site.Name} пала", at, false);
            };
        }
        if (battle.Legends && !battle.LegendsHeroLike && battle.Outcome == "") battle.TakeHeroLegends();   // a game begun before 31.12
        if (battle.Map.MapNumber != 1 || battle.Survival || battle.Legends || battle.Outcome != "") return;
        if (!battle.TryTakeLegends() && !_legendNoticeShown && MapActive)
        { _legendNoticeShown = true; Tell(LegendBusyNotice); }
    }
}
