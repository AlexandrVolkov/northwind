namespace Northwind;

/// <summary>LE:1 9F38..A10A. Scratch is the 16×16 copy at 1F45. Each row of
/// the cache at 33C has two runs of fourteen words. Object planes are not inputs.</summary>
public sealed class OriginalFogPass(OriginalFogGraphics graphics)
{
    public byte[] Scratch { get; } = new byte[256];
    public byte Parity { get; private set; }
    public byte PlayerBit { get; private set; }
    public const int EndOffset = 0x2810 + 448*640;

    public void Draw(Span<byte> frame, Span<byte> cache, ReadOnlySpan<byte> fog, int width, int height,
        int cameraX, int cameraY, byte participant)
    {
        if (width is < 14 or > 255 || height is < 14 or > 255 || fog.Length != width*height ||
            (uint)cameraX > width-14 || (uint)cameraY > height-14 || cache.Length < 0x310 || frame.Length < 640*480)
            throw new ArgumentException("Invalid fog viewport");
        PlayerBit = unchecked((byte)(1 << participant));
        Parity = (byte)((cameraX+cameraY)&1);
        // 9FAB copies contiguous bytes even across a row boundary. On a 14-cell axis
        // only one edge is then overwritten. Use FF for reads outside the allocated map.
        int start = (cameraY-1)*width+cameraX-1;
        for (int y = 0; y < 16; y++)
        for (int x = 0; x < 16; x++)
        {
            int index = start+y*width+x;
            Scratch[y*16+x] = (uint)index < fog.Length ? fog[index] : (byte)255;
        }
        if (cameraY == height-14) Scratch.AsSpan(240, 16).Fill(255);
        else if (cameraY == 0) Scratch.AsSpan(0, 16).Fill(255);
        if (cameraX == 0 || cameraX == width-14)
            for (int i = cameraX == 0 ? 0 : 15; i < 256; i += 16) Scratch[i] = 255;

        Span<byte> neighbours = stackalloc byte[8];
        for (int y = 0; y < 14; y++)
        for (int x = 0; x < 14; x++)
        {
            int p = 17+y*16+x;
            if ((Scratch[p] & PlayerBit) == 0) continue;
            int k = y*56+x*2;
            cache[k] = cache[k+1] = cache[k+28] = cache[k+29] = 255;
            Scratch.AsSpan(p-17, 3).CopyTo(neighbours);
            neighbours[3] = Scratch[p-1];
            neighbours[4] = Scratch[p+1];
            Scratch.AsSpan(p+15, 3).CopyTo(neighbours[5..]);
            byte corners = OriginalFogGraphics.FogCorners(Scratch[p], neighbours, (byte)(participant & 31));
            graphics.ShadeTile(frame, 640, 16+32*x, 16+32*y, corners, cameraX+x, cameraY+y);
        }
    }
}
