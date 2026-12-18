namespace Northwind;

/// <summary>1D616. Coordinates are centres relative to the camera, before elevation.</summary>
public static class OriginalSpriteRenderer
{
    public readonly record struct Item(int X, int Y, byte Z, byte Layer, byte Owner,
        byte Width, byte Height, byte[] Runs, byte? EffectFlags = null,
        uint TemplateFlags = 0, ushort Status = 0, byte Visibility = 255, byte Terrain = 0,
        byte Health = 0, byte MaximumHealth = 0, uint Reference = 0, byte Group = 0,
        ushort? FrameIndex = null);

    // 1E133. The fourth byte of the x86 dword load belongs to the next entry.
    public static int FrameOffset(ReadOnlySpan<byte> spr, int index)
    {
        if (spr.Length < 2) throw new InvalidDataException("Missing SPR header");
        int count = System.Buffers.Binary.BinaryPrimitives.ReadUInt16LittleEndian(spr);
        if ((uint)index >= count) throw new ArgumentOutOfRangeException(nameof(index));
        int start = 2+3*count;
        if (start >= spr.Length) throw new InvalidDataException("Missing SPR payload");
        int entry = 2+3*index;
        int pos = start + (spr[entry] | spr[entry+1]<<8 | spr[entry+2]<<16);
        if (pos >= spr.Length) throw new InvalidDataException("Invalid SPR offset");
        return pos;
    }

    public readonly record struct Selection(uint? Current, byte? Group, uint Allies);

    public sealed record Preview(byte[] Ds, OriginalBuilder Builder, Func<byte, uint, uint, bool> Place, bool Paint = false)
    {
        /// <summary>AEA8 selects the builder owner, template and army for every AF07 probe.</summary>
        public static Preview Checked(byte[] ds, OriginalBuilder builder, IBuildCheckWorld world)
        {
            int Read(int address) => checked((int)BitConverter.ToUInt32(ds, address));
            return new Preview(ds, builder, (_, x, y) =>
                OriginalBuildCheck.Allowed(world, ds.AsSpan(Read(0x2849)), ds[0x284d], ds[0x284e],
                    ds[Read(0x1969)+3], x, y), Paint: true);
        }

        // 1D659. Use the same backing DS for the endpoint and each placement test.
        public void Draw(byte layer, byte[]? frame = null, byte[]? dirty = null)
        {
            uint Read(int offset) => BitConverter.ToUInt32(Ds, offset);
            void Write(int offset, uint value) => BitConverter.TryWriteBytes(Ds.AsSpan(offset), value);
            int template = checked((int)Read(0x2849));
            if (Ds[template+0x77] != layer) return;
            if (Paint)
            {
                ArgumentNullException.ThrowIfNull(frame);
                int width = Ds[template+3], height = Ds[template+4];
                Write(0x27ec, (uint)(width & 1) << 4);
                Write(0x27f0, (uint)(height & 1) << 4);
                SpriteMarkers.PreparePlacement(Ds, width, height);
            }
            Ds[0x27f4] = 1;
            uint x = (Read(0x1932) & 0xffe0) + Read(0x27ec) + Read(0x190e);
            uint y = (Read(0x1936) & 0xffe0) + Read(0x27f0) + Read(0x1912);
            Write(0x2841, x);
            Write(0x2845, y);
            Write(0x4f8, x);
            Write(0x4fc, y);
            // In paint mode Place supplies AF07's ZF. A failed point does not stop 1D718.
            HashSet<(uint, uint, byte)>? seen = Paint ? new() : null;
            bool Visit(uint px, uint py)
            {
                if (seen != null && !seen.Add((px, py, Ds[0x50d])))
                    throw new InvalidDataException("Repeating placement step");
                bool allowed = Place(layer, px, py);
                if (!Paint) return allowed;
                if (!allowed) Ds[0x27f4] &= 0xfe;
                SpriteMarkers.Placement(frame!, dirty, Ds, allowed,
                    unchecked((int)(px-Read(0x190e))), unchecked((int)(py-Read(0x1912))));
                return true;
            }
            if (Read(0x4f0) == 0) Visit(x, y);
            else OriginalPlacementEntries.Preview(Ds, template, x, y, Builder, Visit);
        }
    }

    // 1D1D0 puts the newest entry before ties, even across the object/effect boundary.
    private static void Insert(List<Item> list, Item item)
    {
        if (list.Count >= 506) return;
        int at = list.Count;
        while (at > 0)
        {
            var prev = list[at-1];
            if (prev.Y < item.Y || (prev.Y == item.Y && prev.X < item.X)) break;
            at--;
        }
        list.Insert(at, item);
    }

    private static bool Visible(Item item)
    {
        int x = item.X-item.Width/2, y = item.Y-item.Height/2-item.Z;
        return x < 448 && y < 448 && x > -item.Width && y > -item.Height;
    }

    /// <summary>Pass participant chains in owner order, then the separate 22h-stride effect pool.</summary>
    public static void Draw(byte[] frame, IReadOnlyList<Item> units, IReadOnlyList<Item> effects,
        byte[][] colors, byte viewer, byte mode, Action<Item>? hiddenOwn = null,
        Preview? placement = null, Selection? selection = null, Action<Item>? onSelection = null,
        byte[]? dirty = null, Action<Item>? onSortedItem = null)
    {
        if (mode == 9) return;
        if (frame.Length != 640*480) throw new ArgumentException("Expected a 640x480 frame");
        if (dirty != null && dirty.Length != 28*28) throw new ArgumentException("Expected a 28x28 dirty map");
        var list = new List<Item>(506);
        for (byte layer = 0; layer < 3; layer++)
        {
            list.Clear();
            foreach (var unit in units)
                if ((unit.Layer & 3) == layer && (unit.Status & 128) == 0 &&
                    (unit.TemplateFlags & 0x80000) == 0 && Visible(unit))
                    Insert(list, unit);
            foreach (var fx in effects)
                if ((fx.Layer & 3) == layer && (fx.EffectFlags & 5) == 0 && Visible(fx))
                    Insert(list, fx);
            foreach (var item in list)
            {
                onSortedItem?.Invoke(item);
                if (item.EffectFlags == null && item.Health is > 0 and < 128 && selection is { } state)
                {
                    // 1D455: both tests can succeed, including for a hidden unit.
                    void Outline()
                    {
                        onSelection?.Invoke(item);
                        SpriteMarkers.Selected(frame, item, viewer, state.Allies, dirty);
                    }
                    if (state.Current == item.Reference) Outline();
                    if (item.Owner == viewer && state.Group == item.Group) Outline();
                }
                if (item.EffectFlags == null && layer != 2 &&
                    (item.Terrain == 1 || (item.Visibility & (byte)(1 << viewer)) == 0))
                {
                    if (item.Owner == viewer)
                    {
                        hiddenOwn?.Invoke(item);
                        if (item.Health is > 0 and < 128) SpriteMarkers.Hidden(frame, item, dirty);
                    }
                    continue;
                }
                Blit(frame, item, colors, dirty);
            }
            foreach (var fx in effects)
                if ((fx.Layer & 3) == layer && (fx.EffectFlags & 5) == 4 && Visible(fx))
                    Blit(frame, fx, colors, dirty);
            if (mode is 3 or 5 or 10) placement?.Draw(layer, frame, dirty);
        }
    }

    // 3F32 marks all touched 16x16 tiles, including transparent runs. The caller owns clearing.
    internal static void Mark(byte[]? dirty, int x, int y, int right, int bottom)
    {
        if (dirty == null || x > right || y > bottom) return;
        for (int row = y >> 4; row <= bottom >> 4; row++)
            dirty.AsSpan(row * 28 + (x >> 4), (right >> 4) - (x >> 4) + 1).Fill(255);
    }

    // 1E153 and 1E325. High bit denotes a literal run, clear denotes untouched pixels.
    private static void Blit(byte[] frame, Item item, byte[][] colors, byte[]? dirty)
    {
        byte[]? palette = item.EffectFlags is byte flags && (flags & 2) == 0 ? null : colors[item.Owner];
        int left = item.X-item.Width/2, top = item.Y-item.Height/2-item.Z;
        Mark(dirty, Math.Max(0, left), Math.Max(0, top), Math.Min(447, left+item.Width-1),
            Math.Min(447, top+item.Height-1));
        var runs = item.Runs;
        int pos = item.FrameIndex is ushort indexInFile ? FrameOffset(runs, indexInFile) : 0;
        for (int y = 0; y < item.Height; y++)
        {
            int row = top+y;
            for (int x = 0; x < item.Width;)
            {
                byte control = runs[pos++];
                int length = control & 127;
                if (length == 0 || x+length > item.Width) throw new InvalidDataException("Invalid SPR run");
                if (control >= 128)
                {
                    if ((uint)row < 448)
                        for (int j = Math.Max(0, -left-x); j < Math.Min(length, 448-left-x); j++)
                        {
                            byte index = runs[pos+j];
                            frame[(row+16)*640+16+left+x+j] = palette == null ? index : palette[index];
                        }
                    pos += length;
                }
                x += length;
            }
        }
    }
}
