using static System.Buffers.Binary.BinaryPrimitives;

namespace Northwind;

/// <summary>LE:1 14279..1431B, 1433D and 143DE. Unsigned eight-bit mono voices to stereo PCM.</summary>
public sealed class OriginalStereoMixer
{
    public const int VoiceCount = 255, VoiceSize = 32;
    public byte CurrentHalf { get; private set; }
    public byte PreviousHalf { get; private set; }
    public int LeftOffset { get; private set; } = -1;
    public int RightOffset { get; private set; } = -1;

    public OriginalStereoMixer(byte previousHalf) => PreviousHalf = previousHalf;

    // 13E7D builds 128,120,...,8. 13F93 uses half values for distance and horizontal offset.
    private static (int Left, int Right) Gains(int dx, int dy)
    {
        int distance = Math.Max(Math.Abs(dx), Math.Abs(dy));
        if (distance >= 16) return (0, 0);
        int level = 64-4*distance, pan = 64-4*Math.Abs(dx);
        int a = Math.Min(128, level+pan), b = Math.Max(0, level-pan);
        return dx < 0 ? (a, b) : (b, a);
    }

    // The original indexes two tables, 13F50 for volume then 13F2D for saturated addition.
    private static void Mix(Span<byte> output, int start, ReadOnlySpan<byte> samples, int gain)
    {
        if (gain == 0) return;
        foreach (byte sample in samples)
        {
            int scaled = (sample-128)*gain/128;
            output[start] = (byte)Math.Clamp(output[start]+scaled, 0, 255);
            start += 2;
        }
    }

    public bool Fill(Span<byte> output, int frames, uint dmaCount, bool swap,
        Span<byte> voices, ReadOnlySpan<byte> samples, uint sampleBase, int cameraX, int cameraY)
    {
        if (frames <= 0 || frames > output.Length/4 || voices.Length < VoiceCount*VoiceSize)
            throw new ArgumentException("Invalid double buffer or voice table");
        int halfSize = frames*2;
        CurrentHalf = (byte)(dmaCount <= halfSize ? 1 : 0);
        if (CurrentHalf == PreviousHalf) return false;
        PreviousHalf = CurrentHalf;
        int start = CurrentHalf == 1 ? 0 : halfSize;
        LeftOffset = start+(swap ? 1 : 0);
        RightOffset = start+(swap ? 0 : 1);
        output.Slice(start, halfSize).Fill(128);
        for (int slot = 0; slot < VoiceCount; slot++)
        {
            Span<byte> voice = voices.Slice(slot*VoiceSize, VoiceSize);
            if (voice[0] == 0) continue;
            int remaining = ReadInt32LittleEndian(voice[10..]);
            uint address = ReadUInt32LittleEndian(voice[14..]);
            var (left, right) = (voice[26]&3) switch
            {
                0 => Gains(ReadInt32LittleEndian(voice[18..])-cameraX-7, ReadInt32LittleEndian(voice[22..])-cameraY-7),
                1 => (128, 128),
                _ => throw new NotSupportedException("Only mixer modes 0 and 1 are supported")
            };
            var chunk = samples.Slice(checked((int)(address-sampleBase)), Math.Min(remaining, frames));
            Mix(output, LeftOffset, chunk, left);
            Mix(output, RightOffset, chunk, right);
            WriteUInt32LittleEndian(voice[14..], address+(uint)frames);
            if (remaining > frames)
                WriteInt32LittleEndian(voice[10..], remaining-frames);
            else if (voice[1] == 1)
                voice[0] = 0;
            else
            {
                if (voice[1] > 1) voice[1]--;
                voice.Slice(2, 8).CopyTo(voice[10..]);
            }
        }
        return true;
    }
}
