namespace Northwind;

/// <summary>Disk image consumed by 11486 and 115F4. Keep a short final read intact.</summary>
public sealed class OriginalDemoFile
{
    private readonly byte[] _bytes;

    private OriginalDemoFile(byte[] bytes) => _bytes = bytes;

    public static OriginalDemoFile Load(string path) => new(File.ReadAllBytes(path));

    public static OriginalDemoFile Read(Stream source)
    {
        using var buffer = new MemoryStream();
        source.CopyTo(buffer);
        return new(buffer.ToArray());
    }

    public ReadOnlySpan<byte> Bytes => _bytes;

    public OriginalDemoPlayback Start(uint buttons = 0, byte campaignState = 0)
        => new(_bytes, buttons, campaignState);
}
