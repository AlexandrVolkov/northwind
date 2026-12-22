using System;
using System.IO;
using System.Text.Json;
namespace Northwind;

/// <summary>The episode file of the campaign (GAME.EPI, DEMO.EPI or DEMO2.EPI), which the original reads into DS:1CC5 (docs/campaign-episode.md): the grid of the places (columns, rows), the start place, the table of the
/// maps of the places at DS:1E2B (+166h, one byte per place, row by row). Converted by tools/campaign_episode.py into assets/imported/campaign/.</summary>
public sealed class CampaignEpisode
{
    public const string Path = "res://assets/imported/campaign/game_epi.json";
    public byte[] Raw { get; }
    public int Columns => Raw[0];
    public int Rows => Raw[1];
    public int Count => Columns * Rows;
    private CampaignEpisode(byte[] raw) { Raw = raw; }

    private static CampaignEpisode? _loaded;
    public static CampaignEpisode Load() => _loaded ??= Load("GAME.EPI");

    /// <summary>Load an independent copy by DOS filename. A demo never replaces the campaign cache.</summary>
    public static CampaignEpisode Load(string filename)
    {
        string resource = filename.ToUpperInvariant() switch
        {
            "GAME.EPI" => Path,
            "DEMO.EPI" => "res://assets/imported/campaign/demo_epi.json",
            "DEMO2.EPI" => "res://assets/imported/campaign/demo2_epi.json",
            _ => throw new ArgumentException("Unknown campaign episode", nameof(filename))
        };
        using var document = GameData.Read<JsonDocument>(resource);
        byte[] raw = Convert.FromHexString(document.RootElement.GetProperty("raw_hex").GetString()!);
        if (raw.Length < 0x166 || raw.Length > 512 || raw[0] == 0 || raw[1] == 0 ||
            raw.Length != 0x166 + raw[0] * raw[1] + raw[4])
            throw new InvalidDataException($"Invalid episode layout in {resource}");
        return new CampaignEpisode(raw);
    }

    public static CampaignEpisode FromBytes(byte[] raw) => new(raw);

    /// <summary>The number of the map of the place (the table at +166h), 0 when the place is outside the grid.</summary>
    public int MapAt(int x, int y) => x < 0 || y < 0 || x >= Columns || y >= Rows ? 0 : Raw[0x166 + y * Columns + x];
    /// <summary>The place where the hero of the record starts the campaign: the last two bytes of his record at +6 + 16h · hero (20 bytes of the name, then column and row; docs/campaign-start.md).</summary>
    public (int X, int Y) HeroPlace(int hero) => (Raw[6 + 0x16 * hero + 0x14], Raw[6 + 0x16 * hero + 0x15]);
    /// <summary>The first place (row by row) of the map, or null.</summary>
    public (int X, int Y)? PlaceOf(int map)
    {
        for (int y = 0; y < Rows; y++) for (int x = 0; x < Columns; x++) if (MapAt(x, y) == map) return (x, y);
        return null;
    }
    /// <summary>Copies the file as the original has it in memory (DS:1CC5..).</summary>
    public void CopyTo(byte[] ds) => Raw.CopyTo(ds, 0x1cc5);
}
