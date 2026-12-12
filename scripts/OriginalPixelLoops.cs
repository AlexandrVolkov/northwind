using System.Buffers.Binary;
using static Northwind.OriginalPixelDispatch;

namespace Northwind;

/// <summary>LE:1 176BE and 1774F. Each block is four rows of four indexed pixels.
/// Supply a decoded word from 9F6D for masked blocks or four words from 9F69 for direct blocks.</summary>
public static class OriginalPixelLoops
{
    public static RowStep Write(Span<byte> frame, uint stride, uint columns, RowStep start,
        bool direct, Func<uint> source)
    {
        if (columns == 0 || columns > stride/4 || stride > int.MaxValue/4)
            throw new ArgumentOutOfRangeException(nameof(columns));
        if (start.RowLeft == 0 || start.RowLeft > columns || start.LinesLeft == 0 || start.Budget == 0)
            throw new ArgumentOutOfRangeException(nameof(start));

        var step = start;
        do
        {
            int pos = checked((int)step.Edi);
            int pitch = (int)stride;
            var block = frame.Slice(pos, 3*pitch+4);
            if (direct)
            {
                for (int line = 0; line < 4; line++)
                    BinaryPrimitives.WriteUInt32LittleEndian(block[(line*pitch)..], source());
            }
            else
            {
                var pixels = ExpandQuad(source());
                BinaryPrimitives.WriteUInt32LittleEndian(block, pixels.First);
                BinaryPrimitives.WriteUInt32LittleEndian(block[pitch..], pixels.Second);
                BinaryPrimitives.WriteUInt32LittleEndian(block[(2*pitch)..], pixels.Third);
                BinaryPrimitives.WriteUInt32LittleEndian(block[(3*pitch)..], pixels.Fourth);
            }
            step = AdvanceRow(step.Edi + 3*stride, step.Budget, step.RowLeft, step.LinesLeft,
                3*stride-4, 4*stride-4*columns, columns);
        } while (step.Destination == 0);
        return step;
    }
}
