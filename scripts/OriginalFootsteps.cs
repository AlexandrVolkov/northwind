using System;
using static System.Buffers.Binary.BinaryPrimitives;

namespace Northwind;

public interface IFootstepWorld
{
    void Sound35(uint id);
    (bool Zf, byte Al) Service11(uint eax);
}

/// <summary>Army 0 WRK footsteps. The caller owns pool allocation, terrain queries and rendering.</summary>
public static class OriginalFootsteps
{
    public readonly record struct Frame(ushort Sprite, int X, int Y, int SourceX, int SourceY, int Width, int Height);

    public static void Run(IFootstepWorld world, byte[] effect, byte[] creator, bool update)
    {
        int ah = update ? 1 : 0;
        switch (effect[0])
        {
            case 1: OriginalObjectScripts.Fx54a(world, effect, ah, creator); break;
            case 16: OriginalObjectScripts.Fx54aKind16(world, effect, ah, creator); break;
            case 23: OriginalObjectScripts.FxKind17(world, effect, ah, creator); break;
            default: throw new ArgumentException("Expected an active footprint effect", nameof(effect));
        }
    }

    /// <summary>1D3A4 (1D403..1D428) without the camera: the top-left corner of the frame on the map, x − width / 2 and y − height / 2 − the lift +11h; null for a record that 1D301 does not
    /// put into the sorted list (not a footprint of army 0, or a type whose 7-byte DAT mode has the bits 5).</summary>
    public static (int X, int Y, int Width, int Height)? Anchor(ReadOnlySpan<byte> effect, OriginalEffectTypes types)
    {
        if (effect[0] is not (1 or 16 or 23) || effect[1] != 0) return null;
        var type = types.Of(0, effect[0]);
        if ((type.Mode & 5) != 0) return null;
        return ((int)ReadUInt32LittleEndian(effect[7..]) - type.Width / 2, (int)ReadUInt32LittleEndian(effect[12..]) - type.Height / 2 - effect[17], type.Width, type.Height);
    }

    // 1D301, 1D3A4 and 1E325. Output coordinates include the 16px viewport border.
    public static Frame? Project(ReadOnlySpan<byte> effect, OriginalEffectTypes types,
        uint cameraX, uint cameraY, byte layer)
    {
        if (effect[0] is not (1 or 16 or 23) || effect[1] != 0 || (effect[5]&3) != layer) return null;
        var type = types.Of(0, effect[0]);
        if ((type.Mode&5) != 0) return null;
        int x = unchecked((int)(ReadUInt32LittleEndian(effect[7..])-cameraX)) - type.Width/2;
        int y = unchecked((int)(ReadUInt32LittleEndian(effect[12..])-cameraY)) - type.Height/2 - effect[17];
        if (x >= 448 || y >= 448 || x <= -type.Width || y <= -type.Height) return null;
        int left = Math.Max(0, x), top = Math.Max(0, y);
        return new(ReadUInt16LittleEndian(effect[3..]), 16+left, 16+top, left-x, top-y,
            Math.Min(448, x+type.Width)-left, Math.Min(448, y+type.Height)-top);
    }
}
