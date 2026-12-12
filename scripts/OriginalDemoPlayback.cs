using static System.Buffers.Binary.BinaryPrimitives;

namespace Northwind;

/// <summary>One call to LE:1 115F4 per playback tick. The caller owns timing and termination.</summary>
public sealed class OriginalDemoPlayback
{
    private readonly ReadOnlyMemory<byte> _source;
    private readonly byte[] _record = new byte[7];
    public int Position { get; private set; }
    public byte Remaining { get; private set; } = 1;
    public ReadOnlySpan<byte> Record => _record;
    public uint ButtonWordPair { get; private set; }
    public ushort Buttons => (ushort)ButtonWordPair;
    public byte PreviousOnChange { get; private set; }
    public ushort X => ReadUInt16LittleEndian(Record[2..]);
    public ushort Y => ReadUInt16LittleEndian(Record[4..]);
    public byte CampaignState { get; private set; }

    public OriginalDemoPlayback(ReadOnlyMemory<byte> source, uint buttons = 0, byte campaignState = 0)
    {
        _source = source;
        ButtonWordPair = buttons;
        CampaignState = campaignState;
        Read(1); // 114A6 reads just one byte into 417C.
    }

    private void Read(int requested)
    {
        // DOS short reads leave the previous bytes beyond the returned count intact.
        int count = Math.Min(requested, _source.Length - Position);
        _source.Span.Slice(Position, count).CopyTo(_record);
        Position += count;
    }

    public void Tick(ushort key)
    {
        if (key != 0) CampaignState = 0xff;
        Remaining = unchecked((byte)(Remaining - 1));
        if (Remaining == 0)
        {
            Read(7);
            Remaining = Record[6];
        }
        // 1153A compares BX but 11548 stores EBX, including the adjoining X word.
        bool changed = Buttons != ReadUInt16LittleEndian(Record);
        PreviousOnChange = changed ? (byte)Buttons : (byte)0;
        if (changed) ButtonWordPair = ReadUInt32LittleEndian(Record);
    }

    public (uint WorldX, uint WorldY, int CursorX, int CursorY) Project(
        uint left, uint top, uint width, uint height, ushort hotX, ushort hotY)
    {
        uint wx = unchecked(left + (uint)Math.Max(0, X-16));
        uint wy = unchecked(top + (uint)Math.Max(0, Y-16));
        return (Math.Min(wx, unchecked(width-1)), Math.Min(wy, unchecked(height-1)),
            Math.Clamp(X-hotX, 0, 608), Math.Clamp(Y-hotY, 0, 448));
    }
}
