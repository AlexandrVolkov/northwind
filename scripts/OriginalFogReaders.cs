using System;

namespace Northwind;

/// <summary>Consumers of DS:18DA. A set bit means unexplored. Slot numbers are 0..15.</summary>
public static class OriginalFogReaders
{
    // 5B04: BT on memory crosses a byte boundary. Supply the adjacent byte for high slots.
    public static bool RejectObject(ReadOnlySpan<byte> fog, int width, int pixelX, int pixelY,
        byte player, sbyte health, ushort flags) =>
        health <= 0 || (fog[(pixelY >> 5) * width + (pixelX >> 5) + (player >> 3)] &
            (1 << (player & 7))) != 0 || (flags & 0x80) != 0;

    // AFA6 and 67EA use AL, unlike 5B2B.
    public static bool Hidden(byte fog, byte player) => (fog & (1 << player)) != 0;

    public static uint Pick(byte fog, byte player, uint bottom, uint middle, uint top) =>
        Hidden(fog, player) ? 0 : top != 0 ? top : middle != 0 ? middle : bottom;

    // Both FBAC and FE02 multiply the width by itself, even for rectangular maps.
    public static int TransferSize(byte width) => width * width;

    // 121C0, when the preceding 124D8 check permits the update.
    public static void ApplyMask(Span<byte> fog, byte player)
    {
        byte mask = (byte)(0xfe << player);
        for (int i = 0; i < fog.Length; i++) fog[i] &= mask;
    }

    public const int Dark = -2, Terrain = -1;
    /// <summary>A266..A2A5, A2FD..A31B: what a cell of the small map shows: <see cref="Dark"/>, the tile (<see cref="Terrain"/>: no object or one of the last participant) or the colour of a participant.</summary>
    public static int MinimapSource(byte fog, byte player, int owner, byte lastSlot) => Hidden(fog, player) ? Dark : owner < 0 || owner == lastSlot ? Terrain : owner & 15;

    /// <summary>A1D1 after the two enable flags and dirty rectangle. Plane values are
    /// resolved object indices, with zero for an empty cell. Tile IDs are words at +0
    /// of each four-byte map entry. Supply a 640-wide indexed framebuffer.</summary>
    public static void DrawMinimap(Span<byte> frame, int left, int top, int width, int height,
        int cameraX, int cameraY, byte player, byte lastSlot, ReadOnlySpan<byte> fog,
        ReadOnlySpan<ushort> tiles, ReadOnlySpan<byte> terrain, ReadOnlySpan<int> middle,
        ReadOnlySpan<int> upper, ReadOnlySpan<byte> owners, ReadOnlySpan<byte> colors)
    {
        const int stride = 640;
        int origin = top * stride + left;
        for (int y = 0, i = 0; y < height; y++)
            for (int x = 0; x < width; x++, i++)
            {
                int obj = upper[i] != 0 ? upper[i] : middle[i];
                int source = MinimapSource(fog[i], player, obj == 0 ? -1 : owners[obj], lastSlot);
                frame[origin + y * stride + x] = source switch { Dark => 0, Terrain => terrain[tiles[i]], _ => colors[source] };
            }
        int start = origin + cameraY * stride + cameraX;
        frame.Slice(start, 14).Fill(1);
        for (int row = 1; row < 13; row++)
            frame[start + row * stride] = frame[start + row * stride + 13] = 1;
        frame.Slice(start + 13 * stride, 14).Fill(1);
    }
}
