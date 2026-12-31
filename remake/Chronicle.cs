using System.Text.RegularExpressions;
using Godot;
namespace Northwind.Remake;

/// <summary>The journal of the campaign (the window «Журнал»): what the peoples said to the player and he to them, what happened, what he was asked for. It is read from the queues of the messages and the
/// masks of war of the battle and changes nothing there. The save of the game keeps it (<see cref="RemakeState"/>).</summary>
public sealed partial class Chronicle(SkirmishMain game)
{
    /// <summary><paramref name="Who"/>: the people that speaks or is spoken to (<paramref name="Mine"/>), −1: an event. X, Y: the place in pixels, −1: none.</summary>
    public sealed record Entry(int Map, int Seconds, string Text, int Who = -1, string Name = "", bool Mine = false, int Type = -1, float X = -1, float Y = -1, bool Exact = false);
    private const int Longest = 400, Beasts = 7;
    /// <summary>The words of the hermits that send the player for something or tell him the way.</summary>
    private static readonly int[] Errands = [33, 34, 41, 42, 46, 50, 59, 62, 65, 66, 69, 70, 73, 82, 83, 86, 100, 103, 106, 109, 118, 122, 128, 134, 135, 138, 144, 148, 150, 151, 152];
    private static Dictionary<int, string[]>? _texts;
    private Skirmish? _battle; private long _seen = -1; private (byte Type, byte Other, uint Time)[,] _queue = new (byte, byte, uint)[0, 0]; private uint[] _wars = []; private readonly HashSet<(int, int)> _allies = [];

    public List<Entry> Entries { get; private set; } = [];
    public IEnumerable<Entry> Talks => Entries.Where(e => e.Who >= 0);
    public IEnumerable<Entry> Events => Entries.Where(e => e.Who < 0);
    public IEnumerable<Entry> Tasks => Entries.Where(e => !e.Mine && Errands.Contains(e.Type));
    public void Restore(List<Entry>? kept) { Entries = kept ?? []; _battle = null; }

    private int Me => game.Battle.Rules.PlayerSlot;
    public string NameOf(int people)
    {
        System.Text.Encoding.RegisterProvider(System.Text.CodePagesEncodingProvider.Instance); var raw = game.Battle.ParticipantRecord(people).Slice(0xa4, 20).ToArray(); int end = Array.IndexOf(raw, (byte)0xff);
        string name = System.Text.Encoding.GetEncoding(866).GetString(raw, 0, end < 0 ? raw.Length : end).Trim('\0', '\u00a0', ' '); return name.Length > 0 ? name : $"Народ {people}";
    }
    /// <summary>Either side has met the other: two meetings close together set only one of the relations, as in the original (EDD5 refuses the second message of the kind). The nameless participant 7 are the beasts, known to everybody from the start, but no people (on map 5 he is Кевин).</summary>
    // C167: local legends are not a diplomatic people, even in a save with old national contacts.
    public bool Knows(int people) => !game.Battle.IsLegendNation(people) && people != Me && !(people == Beasts && NameOf(people) == $"Народ {Beasts}") && people < game.Battle.Diplomacy.Count && (game.Battle.Diplomacy.Relations[Me, people] | game.Battle.Diplomacy.Relations[people, Me]) != 0;
    public IEnumerable<int> Peoples => Enumerable.Range(0, Math.Min(game.Battle.ParticipantCount, game.Battle.Diplomacy.Count)).Where(Knows);
    /// <summary>What the player and the people are to each other: 0 war, 1 peace, 2 alliance, 3 the player pays, 4 the people pays.</summary>
    public (int Kind, string Text) Relation(int people)
    {
        var d = game.Battle.Diplomacy; if (d.AtWar(Me, people)) return (0, "Война");
        return d.Relations[Me, people] switch { 3 => (2, "Союз"), 4 => (3, "Вы платите дань"), 5 => (4, "Платит вам дань"), _ => (1, "Мир") };
    }
    /// <summary>The known peoples this one fights.</summary>
    public List<int> Foes(int people) => [.. Peoples.Where(p => p != people && game.Battle.Diplomacy.AtWar(people, p))];
    public List<int> Allies(int people) => [.. Peoples.Where(p => p != people && game.Battle.Diplomacy.Relations[people, p] == 3)];
    /// <summary>The message still waits for an answer.</summary>
    public bool Waits(Entry entry) { if (entry.Mine || entry.Who < 0 || entry.Map != MapAssets.Current || entry.Who >= game.Battle.Diplomacy.Count) return false; for (int s = 0; s < 8; s++) if (game.Battle.Diplomacy.Queue[entry.Who, s] is var m && m.Type == entry.Type && m.Other == Me) return true; return false; }

    private static string[] Variants(int type)
    {
        _texts ??= GameData.Read<OriginalDiplomacyData>("res://data/original_diplomacy.json").Types.ToDictionary(t => t.Type, t =>
        {   // the first byte is the number of the wordings, NBSP ends each
            if (t.Text.Length < 2) return []; return t.Text[1..].Split('\u00a0').Take(t.Text[0]).Select(Tidy).Where(v => v != "").ToArray();
        });
        return _texts.GetValueOrDefault(type) ?? [];
    }
    private static string Tidy(string text) => Spaces().Replace(Marks().Replace(text, ""), " ").Trim();
    [GeneratedRegex("~.")] private static partial Regex Marks();
    [GeneratedRegex(@"[\s\u00a0]+")] private static partial Regex Spaces();
    private static string With(string text, string name) => text.Replace("%n1", name);

    private void Add(Entry entry) { Entries.Add(entry); if (Entries.Count > Longest) Entries.RemoveAt(0); }
    private Entry New(string text) => new(MapAssets.Current, (int)game.Battle.Elapsed, text);
    /// <summary>An event with its place (<see cref="Alerts"/>).</summary>
    public void Note(string text, Vector2 at) => Add(New(text) with { X = at.X, Y = at.Y });

    public void Tick()
    {
        var b = game.Battle; var d = b.Diplomacy; if (_battle == b && _seen == b.UpdatesRun) return; bool first = _battle != b; _seen = b.UpdatesRun; int me = Me, count = Math.Min(d.Count, b.ParticipantCount);
        var queue = new (byte Type, byte Other, uint Time)[count, 8]; for (int p = 0; p < count; p++) for (int s = 0; s < 8; s++) queue[p, s] = d.Queue[p, s] is { Type: not 0xff } m ? (m.Type, m.Other, m.Time) : ((byte)0xff, (byte)0, 0u);
        if (!first && _queue.GetLength(0) == count) for (int p = 0; p < count; p++) for (int s = 0; s < 8; s++) if (queue[p, s] != _queue[p, s] && queue[p, s].Type != 0xff) Hear(p, queue[p, s].Type, queue[p, s].Other);
        _queue = queue;
        // Who fights whom, among those the player knows.
        for (int p = 0; p < count; p++) for (int q = p + 1; q < count; q++)
        {
            bool war = d.AtWar(p, q), was = !first && p < _wars.Length && (_wars[p] & 1u << q) != 0, ally = d.Relations[p, q] == 3 && d.Relations[q, p] == 3, tied = _allies.Contains((p, q)); if (ally) _allies.Add((p, q)); else _allies.Remove((p, q));
            if (first || p == me || q == me || !Knows(p) || !Knows(q)) continue;
            if (war != was) Add(New(war ? $"{NameOf(p)} и {NameOf(q)} начали войну" : $"{NameOf(p)} и {NameOf(q)} больше не воюют")); if (ally && !tied) Add(New($"{NameOf(p)} и {NameOf(q)} заключили союз"));
        }
        _wars = [.. Enumerable.Range(0, count).Select(p => d.Hostile[p])]; if (first) { if (!Entries.Exists(e => e.Map == MapAssets.Current)) Add(New($"Карта {MapAssets.Current}")); _battle = b; }
        Reword();
    }
    private void Hear(int owner, int type, int other)
    {
        int me = Me; if (type is 9 or 147 || owner != me && other != me) return;   // the pay day and the warning before a war are no news
        if (type == 3) { int met = owner == me ? other : owner; if (met != me && !Entries.Exists(e => e.Type == 3 && e.Map == MapAssets.Current && e.Text.EndsWith(": " + NameOf(met)))) Add(New($"Встречен народ: {NameOf(met)}") with { Type = 3 }); return; }
        if (Variants(type) is not [var text, ..]) return;
        if (owner == me && other == me) Add(New(With(text, NameOf(me))) with { Type = type });
        else if (owner == me) Add(New(With(text, NameOf(other))) with { Who = other, Name = NameOf(other), Mine = true, Type = type });
        else Add(New(With(text, NameOf(me))) with { Who = owner, Name = NameOf(owner), Type = type });
    }
    /// <summary>A message has up to four wordings, the window of the port chooses one: the journal takes the one that is on the screen.</summary>
    private void Reword()
    {
        if (game.Messages is not { } window || !Entries.TakeLast(8).Any(e => e is { Who: >= 0, Mine: false, Exact: false } && Variants(e.Type).Length > 1)) return;
        var shown = window.Widgets().Where(w => (w[0] & 0x7f) == 9).Select(w => { w[0x16] = 0xff; return Tidy(System.Text.Encoding.GetEncoding(866).GetString(window.TextOf(w))); }).ToHashSet(); if (shown.Count == 0) return;
        for (int k = Math.Max(0, Entries.Count - 8); k < Entries.Count; k++)
            if (Entries[k] is { Who: >= 0, Mine: false, Exact: false } e && Variants(e.Type).Select(v => With(v, NameOf(Me))).FirstOrDefault(shown.Contains) is { } said) Entries[k] = e with { Text = said, Exact = true };
    }
}
