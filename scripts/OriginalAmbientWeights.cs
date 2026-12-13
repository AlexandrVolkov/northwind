namespace Northwind;

/// <summary>LE:1 1495C and 149C3. Use one instance per map and pass Weights to OriginalStereoMixer.</summary>
public sealed class OriginalAmbientWeights
{
    private readonly MapData _map;
    private readonly byte[] _properties;
    private readonly byte[] _weights = new byte[32];
    public ReadOnlySpan<byte> Weights => _weights;
    public int CameraX { get; private set; } = -1;
    public int CameraY { get; private set; } = -1;

    /// <summary>The weights over the records as they lie on disk (the verified 1495C alone).</summary>
    public OriginalAmbientWeights(MapData map) : this(map, Convert.FromHexString(map.SegmentPropertiesHex)) { }

    private OriginalAmbientWeights(MapData map, byte[] properties)
    {
        _map = map;
        _properties = properties;
    }

    /// <summary>The weights of a running mission: 14838 rewrites the ambient indices of SEG2 before the world plays (<see cref="Classify"/>).</summary>
    public static OriginalAmbientWeights ForMission(MapData map) => new(map, Classify(Convert.FromHexString(map.SegmentPropertiesHex)));

    /// <summary>LE:1 14877..148DB (in 14838, the start of the mission sound): the ambient index of every SEG2 record (high nibble of byte 1) becomes the one of its terrain class (byte 0 &amp; 7):
    /// 0→3, 1→1, 2→0, 3→4, 4→5, 5→2, 6→6, 7→7. The six looped MAP_1.FX channels (148ED..14956: sounds 3, 1, 0, 4, 5, 2; 141E0 stores the sound number in the voice +1Bh)
    /// take the weights of the bin of their own sound. Verified with tools/verify_ambient_classes.py (the 12 maps and all values).</summary>
    public static byte[] Classify(byte[] properties)
    {
        ReadOnlySpan<byte> index = [3, 1, 0, 4, 5, 2, 6, 7];
        var result = (byte[])properties.Clone();
        for (int at = 0; at + 1 < result.Length; at += 8) result[at + 1] = (byte)((result[at + 1] & 0x0f) | index[result[at] & 7] << 4);
        return result;
    }

    public void Update(int x, int y, bool enabled, bool active)
    {
        if (!enabled || !active || (x == CameraX && y == CameraY)) return;
        if (x < 0 || y < 0 || x+14 >= _map.Width || y+7 >= _map.Height)
            throw new ArgumentOutOfRangeException(nameof(x), "Listener outside map");
        Count(x, y+7, _weights.AsSpan(0, 16));
        Count(x+14, y+7, _weights.AsSpan(16));
        CameraX = x;
        CameraY = y;
    }

    private void Count(int x, int y, Span<byte> bins)
    {
        bins.Clear();
        int right = Math.Min(x+12, _map.Width), bottom = Math.Min(y+12, _map.Height);
        for (int row = Math.Max(0, y-12); row < bottom; row++)
            for (int col = Math.Max(0, x-12); col < right; col++)
            {
                int tile = (int)(_map.Cells[row*_map.Width+col] & 0xffff);
                int index = _properties[8*tile+1] >> 4;
                if (bins[index] < 128) bins[index]++;
            }
        for (int i = 0; i < bins.Length; i++)
            if (bins[i] < 10) bins[i] = 0;
    }
}
