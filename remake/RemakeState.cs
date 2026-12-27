using System.Text.Json;
using Godot;
namespace Northwind.Remake;

/// <summary>What the remake adds to a save of the port (<see cref="SkirmishReplay"/> keeps it as a line it does not read): the journal, the groups, the rally points, the repeated orders, the marches, the chains and the statistics.</summary>
public sealed class RemakeState
{
    public sealed record Point(uint Id, int X, int Y);
    public sealed record Row(uint Id, byte[] Items);
    public sealed record March(uint Id, int X, int Y, int FromX, int FromY);
    public sealed record Step(int Kind, int X, int Y, uint Target);
    public sealed record Chain(uint[] Units, Step[] Steps, int Now, bool Loop);

    public sealed record Trek(int Direction, uint[] Units, bool Last);

    public sealed record Worker(uint Id, uint Mine, int X, int Y);
    public sealed record Stock(uint Id, byte Kind, int Count);

    public Trek? Way { get; set; }
    public List<Worker> Alarm { get; set; } = [];
    public List<Stock> Stocks { get; set; } = [];
    public List<Rebuild.Lost> Lost { get; set; } = [];
    public List<Rebuild.Lost> Plans { get; set; } = [];
    public List<LeftNotes.Note> Left { get; set; } = [];
    public List<Chronicle.Entry> Journal { get; set; } = [];
    public List<uint[]> Groups { get; set; } = [];
    public List<Point> Rally { get; set; } = [];
    public List<Row> Repeats { get; set; } = [];
    public List<March> Marches { get; set; } = [];
    public List<Chain> Chains { get; set; } = [];
    public Statistics.Kept Counts { get; set; } = new();

    public string Write() => JsonSerializer.Serialize(this);
    /// <summary>A line that cannot be read, or none (a save of the port): an empty state.</summary>
    public static RemakeState Read(string? line)
    {
        try { return line == null ? new() : JsonSerializer.Deserialize<RemakeState>(line) ?? new(); } catch (JsonException) { return new(); }
    }
}
