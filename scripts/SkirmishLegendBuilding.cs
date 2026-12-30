using Godot;
using System.Buffers.Binary;
namespace Northwind;

public sealed partial class Skirmish
{
    // C167: permanent reservation for neighboring AI, including pending/dead legends.
    // Player construction is deliberately governed by the existing rules.
    private bool LegendBuildRefused(int owner, int width, int height, uint x, uint y)
    {
        if (!LegendTracking || owner == Rules.PlayerSlot) return false;
        var footprint = new Rect2I((int)(x >> 5) - width / 2, (int)(y >> 5) - height / 2, width, height);
        return _legends!.Any(site => site.Square.Intersects(footprint));
    }
    // AFDB pays before probing. Preflight the whole stale command before entering it,
    // so a line cannot pay for rejected segments or build an allowed prefix first.
    private bool LegendQueuedBuildRefused(SkirmishActor builder, byte[] parameters)
    {
        if (!LegendTracking || builder.Record[3] == Rules.PlayerSlot) return false;
        uint x = BinaryPrimitives.ReadUInt16LittleEndian(builder.Record.AsSpan(0x29));
        uint y = BinaryPrimitives.ReadUInt16LittleEndian(builder.Record.AsSpan(0x2b));
        uint endX = BinaryPrimitives.ReadUInt16LittleEndian(builder.Record.AsSpan(0x2d));
        uint endY = BinaryPrimitives.ReadUInt16LittleEndian(builder.Record.AsSpan(0x2f));
        bool line = (BinaryPrimitives.ReadUInt32LittleEndian(parameters.AsSpan(0x40)) & 0x80) != 0;
        var steps = new OriginalBuilder(_arctangent) { Toggle = 1 };
        for (int n = 0; n <= Map.Width + Map.Height; n++)
        {
            if (LegendBuildRefused(builder.Record[3], parameters[3], parameters[4], x, y)) return true;
            if (!line) return false;
            var next = steps.Step(parameters, x, y, endX, endY);
            if (next.Done) return false;
            if (next.X == x && next.Y == y) return true;
            (x, y) = (next.X, next.Y);
        }
        return true; // An invalid cyclic command is cancelled instead of spending indefinitely.
    }
}
