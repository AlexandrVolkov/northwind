using System.IO;
using static System.Buffers.Binary.BinaryPrimitives;
using static Northwind.OriginalPixelDispatch;

namespace Northwind;

/// <summary>LE:1 169BF. Flat LE data addresses, prebuilt Huffman tables and frame geometry.</summary>
public sealed class OriginalSmackerBlocks(byte[] memory)
{
    private uint stream, bits;
    /// <summary>183BA. Compute the rectangle and the eight geometry words in the movie context.</summary>
    public void PrepareGeometry(uint context)
    {
        unchecked
        {
            uint width = Read(context + 4), height = Read(context + 8);
            uint x = Read(0x9a84), y = Read(0x9a88), pitch = Read(0x9a90);
            if (x == uint.MaxValue) x = (pitch - width) >> 1;
            if (y == uint.MaxValue) y = (Read(0x9a94) - height) >> 1;
            Write(context + 0x3f1, x);
            Write(context + 0x3f5, y);
            Write(context + 0x3f9, width);
            Write(context + 0x3fd, height);
            Write(context + 0x401, Read(0x9a8c) + pitch*y + x);
            Write(context + 0x405, pitch);
            Write(context + 0x409, 3*pitch - 4);
            Write(context + 0x40d, 4*pitch - width);
            Write(context + 0x411, 3*pitch);
            Write(context + 0x415, width >> 2);
            Write(context + 0x419, width >> 2);
            Write(context + 0x41d, height >> 2);
        }
    }

    /// <summary>1847A. Restore the geometry and row counters before each frame.</summary>
    public void RestoreGeometry(uint context) =>
        memory.AsSpan(checked((int)context + 0x401), 32).CopyTo(memory.AsSpan(0x9b49, 32));

    private uint Read(uint address) => ReadUInt32LittleEndian(memory.AsSpan(checked((int)address)));
    private void Write(uint address, uint value) =>
        WriteUInt32LittleEndian(memory.AsSpan(checked((int)address)), value);

    /// <summary>Populate the 64 original LE:3 run lengths used at LE:1 1794C.</summary>
    public void InitializeRunLengths()
    {
        for (uint i = 0; i < 64; i++)
            Write(0x9980 + 4*i, i < 59 ? i + 1 : 128u << (int)(i - 59));
    }

    public void Prepare(uint context, uint input)
    {
        Write(0x9b32, context);
        uint header = context + 0xd010;
        WriteUInt16LittleEndian(memory.AsSpan(0x9b3f), (ushort)Read(header));
        for (uint tree = 0; tree < 4; tree++)
        {
            uint history = 0x9ace + 16*tree;
            uint initial = Read(header + 4);
            Write(history, initial);
            for (uint offset = 4; offset <= 12; offset += 4)
            {
                uint address = Read(header + 4 + offset);
                Write(history + offset, address);
                Write(address, initial);
            }
            header += 16;
            Write(0x9abe + 4*tree, context + 16 + 0x4000*tree);
        }
        Write(0x9b0e, 0x176be);
        Write(0x9b12, 0x1774f);
        Write(0x9b16, 0x177c8);
        Write(0x9b1a, 0x17810);
        bits = Read(input);
        stream = input + 4;
        memory[0x9b3e] = 33;
        Write(0x9f69, 0x1795f);
        Write(0x9f6d, 0x17a9f);
        Write(0x9f71, 0x1789c);
    }

    // 1789C, 1795F and 17A9F use the same bit reader with different lookup widths.
    private uint Symbol(uint tree)
    {
        int width = tree == 3 ? 10 : 12;
        int left = memory[0x9b3e];
        if (left <= width)
        {
            bits |= Read(stream) << (left - 1);
            stream += 2;
            left += 16;
        }
        uint code = Read(Read(0x9abe + 4*tree) + 4*(bits & ((1u << width) - 1)));
        bits >>= (byte)code;
        left -= (byte)code;
        uint node = Read(0x9b32) + (code >> 8);
        uint value = Read(node);
        while ((ushort)value == (ushort)Read(0x9b3f))
        {
            if (--left == 0)
            {
                bits = Read(stream);
                stream += 4;
                left = 32;
            }
            node += (bits & 1) == 0 ? 4 : (value >> 13) & 0xffff8;
            bits >>= 1;
            value = Read(node);
        }
        memory[0x9b3e] = (byte)left;
        uint history = 0x9ad2 + 16*tree;
        uint first = Read(history);
        if (Read(first) != value)
        {
            uint second = Read(history + 4);
            uint previous = Read(first);
            Write(first, value);
            uint older = Read(second);
            Write(second, previous);
            Write(Read(history + 8), older);
        }
        return value;
    }

    private uint Direct() => (Symbol(2) & 0xffff0000) | (Symbol(2) >> 16);
    private uint Masked() => (Symbol(1) & 0xffff0000) | (Symbol(0) >> 16);

    // 177C8 skips existing pixels, 17810 fills runs with the high byte of the type.
    private bool Run(ref uint dest, uint budget, bool fill, byte color)
    {
        uint columns = Read(0x9b5d);
        while (budget != 0)
        {
            uint left = Read(0x9b61);
            uint count = Math.Min(left, budget);
            if (count == 0) throw new InvalidDataException("Empty block row.");
            if (fill)
            {
                uint stride = Read(0x9b4d);
                for (uint row = 0; row < 4; row++)
                    memory.AsSpan(checked((int)(dest + row*stride)), checked((int)count*4)).Fill(color);
                dest += 3*stride - Read(0x9b59);
            }
            dest += count*4;
            Write(0x9b61, left-count);
            if (count == left)
            {
                uint rows = Read(0x9b65) - 1;
                Write(0x9b65, rows);
                if (rows == 0) return true;
                dest += Read(0x9b55);
                Write(0x9b61, columns);
            }
            budget -= count;
            if (fill) Write(0x9b1e, budget);
        }
        return false;
    }

    /// <summary>Decode one frame through the shared return at 16A86.</summary>
    public uint Decode(uint context, uint input)
    {
        Prepare(context, input);
        uint dest = Read(0x9b49);
        while (true)
        {
            uint type = Symbol(3) >> 16;
            uint budget = Read(0x9980 + (type & 0xfc));
            Write(0x9b1e, budget);
            uint handler = Read(0x9b0e + 4*(type & 3));
            if (budget == 0) throw new InvalidDataException("Empty block run.");
            if (handler is 0x177c8 or 0x17810)
            {
                if (Run(ref dest, budget, handler == 0x17810, (byte)(type >> 8))) return 0x16a86;
                continue;
            }
            uint stride = Read(0x9b4d), columns = Read(0x9b5d);
            if (Read(0x9b51) != 3*stride-4 || Read(0x9b55) != 4*(stride-columns))
                throw new InvalidDataException("Unexpected block row geometry.");
            var step = OriginalPixelLoops.Write(memory, stride, columns,
                new RowStep(0, dest, budget, Read(0x9b61), Read(0x9b65)),
                handler == 0x1774f, handler == 0x1774f ? Direct : Masked);
            dest = step.Edi;
            Write(0x9b1e, step.Budget);
            Write(0x9b61, step.RowLeft);
            Write(0x9b65, step.LinesLeft);
            if (step.Destination == 1) return 0x16a86;
        }
    }
}
