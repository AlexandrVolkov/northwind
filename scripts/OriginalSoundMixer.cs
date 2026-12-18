using static System.Buffers.Binary.BinaryPrimitives;

namespace Northwind;

/// <summary>FX dispatch 1416B and voice table 70A6, followed by the existing stereo DMA path.</summary>
public sealed class OriginalSoundMixer(byte previousHalf = 0)
{
    private readonly OriginalStereoMixer stereo = new(previousHalf);
    public byte[] Voices { get; } = new byte[OriginalStereoMixer.VoiceCount*OriginalStereoMixer.VoiceSize];
    public byte LockDepth { get; private set; }
    public uint LastSound { get; private set; }
    public bool Enabled { get; set; } = true;

    public enum Admission { Suppressed, Invalid, Duplicate, Full, Started }

    // A4A9 ignores zero and selects [191E] with BX=0101.
    public Admission InterfaceEffect(SoundBankEntry work, uint bankBase, int sound, int x, int y, Func<byte> draw)
        => sound == 0 ? Admission.Suppressed : Play(work, bankBase, sound, 0x101, x, y, draw);

    public Admission Play(SoundBankEntry bank, uint bankBase, int sound, ushort bx, int x, int y, Func<byte> draw)
    {
        if (!Enabled) return Admission.Suppressed;
        if ((uint)sound >= bank.Sounds.Length) return Admission.Invalid;
        LastSound = (uint)sound;
        var variants = bank.Sounds[sound].Variants;
        var variant = variants[OriginalSoundRules.Variant(draw(), variants.Length)];
        uint pcm = bankBase+(uint)variant.PcmOffset;
        int copies = 0;
        for (int i = 0; i < Voices.Length; i += 32)
            if (Voices[i] != 0 && ReadUInt32LittleEndian(Voices.AsSpan(i+6)) == pcm) copies++;
        if (copies > 1) return Admission.Duplicate;
        return Allocate(pcm, variant.RawSizeWord, bx, x, y);
    }

    // 141B5: the first idle slot wins. The high byte of the sample header is copied verbatim.
    private Admission Allocate(uint pcm, uint size, ushort bx, int x, int y)
    {
        LockDepth++;
        try
        {
            for (int i = 0; i < Voices.Length; i += 32)
            {
                var v = Voices.AsSpan(i,32);
                if (v[0] != 0) continue;
                WriteUInt32LittleEndian(v[2..], size & 0xffffff);
                WriteUInt32LittleEndian(v[6..], pcm);
                v.Slice(2,8).CopyTo(v[10..]);
                WriteInt32LittleEndian(v[18..], x);
                WriteInt32LittleEndian(v[22..], y);
                v[1] = (byte)(bx >> 8);
                v[26] = (byte)bx;
                WriteUInt32LittleEndian(v[27..], LastSound);
                v[31] = (byte)(size >> 24);
                v[0] = 1;
                return Admission.Started;
            }
            return Admission.Full;
        }
        finally { LockDepth--; }
    }

    public void StopAll()
    {
        LockDepth++;
        for (int i = 0; i < Voices.Length; i += 32) Voices[i] = 0;
        LockDepth--;
    }

    public bool Fill(Span<byte> output, int frames, uint dmaCount, bool swap,
        ReadOnlySpan<byte> samples, uint sampleBase, int cameraX, int cameraY, ReadOnlySpan<byte> ambient = default)
        => LockDepth != 1 && stereo.Fill(output, frames, dmaCount, swap, Voices, samples, sampleBase,
            cameraX, cameraY, ambient);
}
