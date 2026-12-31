using System.Buffers.Binary;
namespace Northwind;

/// <summary>802C–809B / 7FA7–7FC6 / 8120: per-owner packed routes and record +28 nibble cursor.</summary>
public sealed class OriginalRoutePool
{
    public const int OwnerBytes = 8192, BlockBytes = 64, BlocksPerOwner = 128;
    /// <summary>NOT the original (G193, docs/remake.md): number of 64-byte route blocks added each time the shared extension area fills up (512 blocks = 32 KiB per growth step).</summary>
    public const int RouteGrowBlocks = 512;
    public const uint NoRoute = uint.MaxValue;
    private byte[] _bytes;
    /// <summary>NOT the original (G193): when true, any owner whose 128 blocks are full allocates from a dynamically growing shared extension area past the initial owner areas. False in the port and pre-G193 images.</summary>
    [ImageDefault] private bool _grow;
    [ImageDefault] private int _extraStart, _extraHint;
    public bool Grow { get => _grow; set => _grow = value; }
    public ReadOnlySpan<byte> Bytes => _bytes;
    /// <summary>The pool itself for the ported route step 7FA7, which only reads it (the cursor of the record moves, not the bytes).</summary>
    public byte[] Storage => _bytes;
    public OriginalRoutePool(int owners = 32)
    {
        if (owners is < 1 or > 32) throw new ArgumentOutOfRangeException(nameof(owners));
        _bytes = new byte[owners * OwnerBytes];
        // 2480 initializes the first byte only; block tails survive reuse.
        for (int i = 0; i < _bytes.Length; i += BlockBytes) _bytes[i] = 255;
    }
    public void LoadBytes(ReadOnlySpan<byte> bytes)
    {
        if (bytes.Length != _bytes.Length) throw new ArgumentException("Route pool size mismatch");
        bytes.CopyTo(_bytes);
    }
    public static uint Cursor(ReadOnlySpan<byte> record) => BinaryPrimitives.ReadUInt32LittleEndian(record[0x28..]);
    public static void SetCursor(Span<byte> record, uint cursor) => BinaryPrimitives.WriteUInt32LittleEndian(record[0x28..], cursor);
    public bool Allocate(Span<byte> record, ReadOnlySpan<byte> directions)
    {
        int start = record[3] * OwnerBytes;
        if (start >= _bytes.Length) throw new ArgumentOutOfRangeException(nameof(record));
        // Input is the byte-per-direction result of the planner, including its terminator.
        int terminal = -1;
        for (int i = 0; i < directions.Length; i++) if ((directions[i] & 8) != 0) { terminal = i; break; }
        if (terminal < 0) throw new ArgumentException("Route needs a terminator");
        if (Fill(record, directions, start, start + OwnerBytes, out _)) return true;
        // NOT the original (G193, docs/remake.md): in the remake any owner may exceed its 128 route blocks using a dynamically growing extension area past the initial 32 owner slots.
        if (!_grow) return false;
        if (_extraStart == 0) { _extraStart = _bytes.Length; _extraHint = _extraStart; }
        int scan = Math.Max(_extraStart, _extraHint);
        if (scan < _bytes.Length && Fill(record, directions, scan, _bytes.Length, out int placed)) { _extraHint = placed + BlockBytes; return true; }
        int fresh = _bytes.Length;
        Array.Resize(ref _bytes, fresh + RouteGrowBlocks * BlockBytes);
        for (int i = fresh; i < _bytes.Length; i += BlockBytes) _bytes[i] = 255;
        Fill(record, directions, fresh, _bytes.Length, out int at);
        _extraHint = at + BlockBytes;
        return true;
    }
    private bool Fill(Span<byte> record, ReadOnlySpan<byte> directions, int start, int limit, out int block)
    {
        for (block = start; block < limit; block += BlockBytes)
        {
            if (_bytes[block] != 255) continue;
            SetCursor(record, (uint)(block * 2));
            for (int i = 0; i < BlockBytes - 1; i++)
            {
                int source = i * 2;
                // Native code reads a dword even at the terminator. Bytes beyond it have no semantic effect.
                byte low = directions[source], high = source + 1 < directions.Length ? directions[source + 1] : (byte)0;
                byte packed = (byte)((low & 15) | (high << 4));
                _bytes[block + i] = packed;
                if ((packed & 0x88) != 0) return true;
            }
            // Deliberately preserves the old low nibble, exactly as 8095 does.
            _bytes[block + 63] |= 128;
            return true;
        }
        return false;
    }
    public byte Peek(ReadOnlySpan<byte> record) => Read(Cursor(record));
    public byte Read(uint cursor)
    {
        if (cursor == NoRoute || cursor / 2 >= _bytes.Length) throw new InvalidOperationException("No valid route cursor");
        return (byte)((_bytes[cursor / 2] >> ((int)(cursor & 1) * 4)) & 15);
    }
    public void Consume(Span<byte> record)
    {
        if ((Peek(record) & 8) != 0) throw new InvalidOperationException("Cannot consume a terminator");
        SetCursor(record, Cursor(record) + 1);
    }
    public void Release(Span<byte> record)
    {
        uint cursor = Cursor(record);
        if (cursor == NoRoute) return;
        if (cursor / 2 >= _bytes.Length) throw new InvalidOperationException("Invalid route cursor");
        int block = (int)((cursor / 2) & ~63u);
        _bytes[block] = 255;
        if (_extraStart > 0 && block >= _extraStart && block < _extraHint) _extraHint = block;   // G193
        SetCursor(record, NoRoute);
    }
}
