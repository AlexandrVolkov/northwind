using System.Text.Json;

namespace Northwind;

/// <summary>The effect tables of the armies (ARMY__00..03.DAT after the templates: 7-byte entries w, h, script offset, mode; tools/extract_effect_types.py).
/// 9727 (FS:19) starts the script [[army+0Dh] + 7·type + 2] + [army+9]: the offset below plus the base of the WRK of the army.</summary>
public sealed class OriginalEffectTypes
{
    public readonly record struct Entry(byte Width, byte Height, uint Script, byte Mode);

    private readonly Entry[][] _armies;
    private OriginalEffectTypes(Entry[][] armies) { _armies = armies; }

    public static OriginalEffectTypes Load(JsonElement root)
    {
        var armies = root.GetProperty("armies");
        var table = new Entry[4][];
        for (int a = 0; a < 4; a++)
            table[a] = [.. armies.GetProperty(a.ToString()).EnumerateArray().Select(e => new Entry(e[0].GetByte(), e[1].GetByte(), e[2].GetUInt32(), e[3].GetByte()))];
        return new OriginalEffectTypes(table);
    }

    public int Count(int army) => _armies[army].Length;

    /// <summary>The entry of the type, or an empty one beyond the table.</summary>
    public Entry Of(int army, int type) => type >= 0 && type < _armies[army].Length ? _armies[army][type] : default;

    /// <summary>The offset of the script of the type from the base of the WRK (0 when the type has none).</summary>
    public uint Script(int army, int type) => Of(army, type).Script;
}
