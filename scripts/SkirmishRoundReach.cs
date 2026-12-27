using System.Buffers.Binary;
using Godot;
namespace Northwind;

/// <summary>NOT in the original (docs/remake.md, asked for by the user, 27.12), off in the port: whoever shoots reaches a circle. The original takes the greater of the two sides (8B5E, D895), which is a square,
/// so a shooter reached 1.4 times further to the corners. Up, down and to the sides nothing changes.</summary>
public static class RoundReach
{
    /// <summary>Those who strike the next cell keep the rule of the original: the cells at the corners are next to them too.</summary>
    public static bool Shoots(ReadOnlySpan<byte> template) => template[0x72] > 1;
    /// <summary>The radius in pixels around the middle of a shooter: half of his own width and his cells.</summary>
    public static float Radius(int width, int height, int cells) => Math.Max(width, height) * 16 + cells * 32;
    /// <summary>The gap between the two in place of <see cref="OriginalWorkerApproach.FootprintGap"/>, for the same count of cells. A man counts by his middle, a building by the nearest cell of it.</summary>
    public static uint Gap(ReadOnlySpan<byte> shooter, ReadOnlySpan<byte> target, ReadOnlySpan<byte> shooterTemplate, ReadOnlySpan<byte> targetTemplate)
    {
        long dx = Side(shooter, target, 4, targetTemplate[3]), dy = Side(shooter, target, 8, targetTemplate[4]);
        long gap = Root(dx * dx + dy * dy) - Math.Max(shooterTemplate[3], shooterTemplate[4]) * 16 - 16; return (uint)Math.Max(0, gap);
    }
    /// <summary>The cells of 8B5E.</summary>
    public static byte Cells(uint gap) => (byte)Math.Min(255, ((gap + 15) >> 5) + 1);
    private static long Side(ReadOnlySpan<byte> a, ReadOnlySpan<byte> b, int at, byte size)
        => Math.Max(0, Math.Abs((long)BinaryPrimitives.ReadUInt32LittleEndian(b[at..]) - BinaryPrimitives.ReadUInt32LittleEndian(a[at..])) - Math.Max(0, size * 16 - 16));
    /// <summary>The whole root, rounded up: the same on every machine, as the journal needs.</summary>
    private static long Root(long square) { long r = (long)Math.Sqrt(square); while (r * r > square) r--; while (r * r < square) r++; return r; }
}

public sealed partial class Skirmish
{
    /// <summary>The middle of a tower from the corner of its cell, as it is built.</summary>
    public static readonly Vector2 TowerMiddle = Vector2.Zero;
    [field: ImageDefault] public bool RoundShots { get; private set; }
    /// <summary>The remake asks for it in every battle, so an older save gets the circle too.</summary>
    public void SetRoundShots(bool on) { if (RoundShots == on) return; LogOrder("RoundShots", null, on ? 1 : 0); RoundShots = on; }
    /// <summary>The cell is within so many cells of the other: in the circle, or in the square of the original.</summary>
    private bool Within(Vector2I from, Vector2I to, int cells)
    {
        if (!RoundShots || cells <= 1) return Far(from, to) <= cells;
        var d = to - from; return 4 * (d.X * d.X + d.Y * d.Y) <= (2 * cells + 1) * (2 * cells + 1);
    }
}
