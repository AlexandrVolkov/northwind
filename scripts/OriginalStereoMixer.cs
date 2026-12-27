using static System.Buffers.Binary.BinaryPrimitives;

namespace Northwind;

/// <summary>LE:1 14279..1431B, 1433D..1459A. PCM voices to stereo PCM.</summary>
public sealed class OriginalStereoMixer
{
    public const int VoiceCount = 255, VoiceSize = 32;
    public byte CurrentHalf { get; private set; }
    public byte PreviousHalf { get; private set; }
    public int LeftOffset { get; private set; } = -1;
    public int RightOffset { get; private set; } = -1;

    public OriginalStereoMixer(byte previousHalf) => PreviousHalf = previousHalf;

    // 13E7D builds 128,120,...,8. 13F93 uses half values for distance and horizontal offset.
    internal static (int Left, int Right) Gains(int dx, int dy)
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
            int scaled = Math.Clamp((sample-128)*gain/128, -128, 127);
            output[start] = (byte)Math.Clamp(output[start]+scaled, 0, 255);
            start += 2;
        }
    }

    // 1446A chooses a subroutine using bits 8..9 of the format word.
    private static int MixPcm(Span<byte> output, int start, ReadOnlySpan<byte> samples,
        Span<byte> voice, int frames)
    {
        int format = voice[23]&3;
        bool stereo = (format&1) != 0, wide = (format&2) != 0;
        int stride = (stereo ? 2 : 1)*(wide ? 2 : 1);
        int count = Math.Min(frames, samples.Length >> (voice[22]&31));
        if (count <= 0 || stride*count > samples.Length || start+count*2 > output.Length)
            throw new ArgumentException("Invalid PCM block or missing output guard byte");
        for (int i = 0; i < count; i++)
        {
            int source = i*stride+(wide ? 1 : 0);
            int left = samples[source] ^ (wide ? 128 : 0);
            int right = stereo ? samples[source+stride/2] ^ (wide ? 128 : 0) : left;
            output[start] = (byte)Math.Clamp(output[start]+left-128, 0, 255);
            output[start+1] = (byte)Math.Clamp(output[start+1]+right-128, 0, 255);
            start += 2;
        }
        WriteUInt32LittleEndian(voice[18..], unchecked(ReadUInt32LittleEndian(voice[18..])+(uint)frames));
        return count*stride;
    }

    // 1451F and 14551 read the current destination byte at +1F, including earlier voices.
    private static void MixAmbient(Span<byte> output, int start, ReadOnlySpan<byte> samples, int weight)
    {
        if (weight == 0 || output[start+31] == 0) return;
        int gain = Math.Max(10, ((weight*output[start+31]) >> 7)&255);
        Mix(output, start, samples, gain);
    }

    public bool Fill(Span<byte> output, int frames, uint dmaCount, bool swap,
        Span<byte> voices, ReadOnlySpan<byte> samples, uint sampleBase, int cameraX, int cameraY,
        ReadOnlySpan<byte> ambient = default)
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
            int mode = voice[26]&3;
            int consumed = frames;
            int offset = checked((int)(address-sampleBase));
            if (mode == 2)
                consumed = MixPcm(output, LeftOffset, samples.Slice(offset, remaining), voice, frames);
            else
            {
                var chunk = samples.Slice(offset, Math.Min(remaining, frames));
                if (mode == 3)
                {
                    int index = ReadInt32LittleEndian(voice[27..]);
                    if ((uint)index >= 16 || ambient.Length < 32 || output.Length <= start+32)
                        throw new ArgumentException("Missing ambient weights or output lookahead");
                    MixAmbient(output, LeftOffset, chunk, ambient[index]);
                    MixAmbient(output, RightOffset, chunk, ambient[16+index]);
                }
                else
                {
                    var (left, right) = mode == 0
                        ? Gains(ReadInt32LittleEndian(voice[18..])-cameraX-7, ReadInt32LittleEndian(voice[22..])-cameraY-7)
                        : (128, 128);
                    Mix(output, LeftOffset, chunk, left);
                    Mix(output, RightOffset, chunk, right);
                }
            }
            WriteUInt32LittleEndian(voice[14..], address+(uint)consumed);
            if (remaining > consumed)
                WriteInt32LittleEndian(voice[10..], remaining-consumed);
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
