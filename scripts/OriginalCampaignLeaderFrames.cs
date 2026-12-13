namespace Northwind;

/// <summary>HISTORY.SPR distinguishes three 16×16 leaders from nine 182×182 map overlays.</summary>
public static class OriginalCampaignLeaderFrames
{
    public const string LeaderAtlas = "res://assets/imported/campaign/history_leaders.png";
    public const string OverlayAtlas = "res://assets/imported/campaign/history_overlays.png";

    public static int? LeaderColumn(uint sprite) =>
        sprite is >= 32 and <= 34 ? (int)sprite - 32 : null;

    public static (int Column, int Row)? Overlay(uint sprite) =>
        sprite is >= 35 and <= 43 ? ((int)(sprite-35)%3, (int)(sprite-35)/3) : null;
}
