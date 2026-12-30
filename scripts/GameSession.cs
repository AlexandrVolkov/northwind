namespace Northwind;

/// <summary>State carried between the menu screens and the mission (until the campaign and save system are ported).</summary>
public static class GameSession
{
    /// <summary>Hero chosen on the save screen; the original accepts only the names stored in the EXE (Олег, Игорь, Эйрик).</summary>
    public static string HeroName { get; set; } = "Олег";
    public static int Slot { get; set; }
    /// <summary>[90CB]: the GAME.EPI record of the player's hero (0 Олег, 1 Игорь, 2 Эйрик), copied from [1972] when the campaign starts (18863).</summary>
    public static int HeroRecord { get; set; }
    /// <summary>[A06E]: the history has been shown (19D27); 19D06 does not show it again.</summary>
    public static bool HistoryShown { get; set; }
    /// <summary>[1EC6] with which the mission left for the menu: 2 is the defeat (44C0), 3 the victory (11148); 19C6E shows them before the main menu.</summary>
    public static byte Ending { get; set; }
    /// <summary>The totals of the player's summary record ([B1C0] + 22h, 22h bytes, OriginalCampaignTotals) for the texts of the victory screen (1CCCD); null when unknown.</summary>
    public static byte[]? VictoryTotals { get; set; }
    /// <summary>The test mode chosen for the new game (not the original, asked for by the user 20.12, docs/test-mode.md): <see cref="SkirmishRules.TestMode"/>, every map open.</summary>
    public static bool TestMode { get; set; }
    /// <summary>NOT the original: the new game is the survival of the remake (<see cref="Skirmish.Survival"/>).</summary>
    public static bool Survival { get; set; }
    /// <summary>The map the test game starts on (the leader is brought there from the first map through the record of the transfer).</summary>
    public static int StartMap { get; set; } = 1;
    /// <summary>The mission scene starts a new game (the files of the campaign and the autosave of the slot are cleared).</summary>
    public static bool NewGame { get; set; }
    /// <summary>A save the mission scene loads at its start (chosen on the chest of the slots).</summary>
    public static string? LoadPath { get; set; }
}
