using static System.Buffers.Binary.BinaryPrimitives;

namespace Northwind;

/// <summary>Services used by the flags, sparks and burning fragments in ARMY__01/02.WRK.
/// The current record is EDI for AD, ESI for A5/A9/35. Only expose results used by those scripts.</summary>
public static class OriginalBuildingEffectServices
{
    // FS:71 = 68BD, template displacement in the DAT table of the object.
    public static uint TemplateAddress(ReadOnlySpan<byte> parent, Func<byte, uint> table)
        => table(parent[0]) + 0xabu * parent[0xe];

    private static uint X(byte[] r) => ReadUInt32LittleEndian(r.AsSpan(7));
    private static uint Y(byte[] r) => ReadUInt32LittleEndian(r.AsSpan(12));

    // D77A. Both signs depend on the high byte of the SECOND product.
    public static void Scatter(byte[] r, byte radius, byte speed, Func<byte> random, Func<byte> secondary)
    {
        byte scale = (byte)(radius << 4);
        int u = random() * scale >> 8, v = secondary() * scale >> 8;
        uint dx = unchecked((uint)((v & 1) == 0 ? -2*u : 2*u));
        uint dy = unchecked((uint)((v & 2) == 0 ? -2*v : 2*v));
        OriginalArrowRules.Velocity(r, unchecked(X(r)+dx), unchecked(Y(r)+dy), speed);
    }

    // D740 -> 982B. Return the terrain even on an empty cell or a miss.
    public static byte Strike(byte[] r, ushort ax, byte width, ReadOnlySpan<uint> cells,
        ReadOnlySpan<byte> properties, Func<int, int, uint> occupant,
        Func<uint, (byte[] Record, byte[] Template)?> resolve, DamageReceiver? damageReceiver = null) // C167
    {
        var hit = OriginalCombatRules.FindStruck(X(r), Y(r), r[5], width, cells, properties, occupant, resolve);
        if (hit.Reference != 0 && resolve(hit.Reference) is { } target)
            OriginalCatapultRules.Blow(target.Record, target.Template, (byte)ax, (byte)(ax >> 8), damageReceiver); // C167
        return hit.TerrainClass;
    }

    // A47E -> 1416B. The sound bank is army[+11h], coordinates are cells.
    public static void Sound(byte[] r, uint id, Func<byte, uint> bank,
        Action<uint, uint, uint, uint, uint> play)
        => play(id, 0x100, X(r) >> 5, Y(r) >> 5, bank(r[1]));

    public static void Service(int slot, byte[] r, BuildingRegs g, uint widthPixels, uint heightPixels,
        Func<byte> random, Func<byte> secondary, Func<ushort, byte> strike)
    {
        switch (slot)
        {
            case 0xad: Scatter(r, (byte)g.Eax, (byte)g.Ebx, random, secondary); break;
            case 0xa5: g.Zf = !OriginalCatapultRules.Fly(r, widthPixels, heightPixels); break;
            case 0xa9: g.Eax = (g.Eax & 0xffffff00) | strike((ushort)g.Eax); break;
            default: throw new ArgumentOutOfRangeException(nameof(slot));
        }
    }
}
