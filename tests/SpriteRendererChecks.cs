using System.Text.Json;
using Northwind;

public partial class TestRunner
{
    private void DenseSpriteChecks(byte[] spr, byte[] background, byte[][] colors)
    {
        using var doc = GameData.Read<JsonDocument>("res://tests/fixtures/sprite-dense.json");
        static string Hash(byte[] bytes) => Convert.ToHexStringLower(System.Security.Cryptography.SHA256.HashData(bytes));
        foreach (var row in doc.RootElement.EnumerateArray())
        {
            int n = row[0].GetInt32();
            var units = Enumerable.Range(0,n).Select(i => new OriginalSpriteRenderer.Item(
                10+i%24*16,10+i/24*16,0,2,1,9,7,spr, Reference: (uint)(0x30400+i*49),
                FrameIndex: (ushort)(i%4))).ToArray();
            OriginalSpriteRenderer.Item[] effects = [
                new(10,10,0,2,1,9,7,spr,0, Reference: 0x40000, FrameIndex: 3),
                new(420,400,0,2,1,9,7,spr,2, Reference: 0x40022, FrameIndex: 2),
                new(420,420,0,2,1,9,7,spr,4, Reference: 0x40044, FrameIndex: 1)
            ];
            var frame = (byte[])background.Clone();
            var dirty = Enumerable.Repeat((byte)0xa5,784).ToArray();
            var order = new List<byte>();
            OriginalSpriteRenderer.Draw(frame, units, effects, colors, 0, 0, dirty: dirty,
                onSortedItem: item => order.AddRange(BitConverter.GetBytes(item.Reference)));
            Check(order.Count == 4*row[1].GetInt32(), $"Sorted count {n}");
            Check(Hash(order.ToArray()) == row[2].GetString(), $"Sorted order {n}");
            Check(Hash(frame) == row[3].GetString(), $"Dense frame {n}");
            Check(Hash(dirty) == row[4].GetString(), $"Dense damage {n}");
        }
        Check(doc.RootElement.GetArrayLength() == 6, "Dense sprite scenes");
    }

    private void SpriteLiteralChecks(byte[][] colors)
    {
        using var doc = GameData.Read<JsonDocument>("res://tests/fixtures/sprite-literals.json");
        int count = 0;
        foreach (var row in doc.RootElement.EnumerateArray())
        {
            bool translated = row[0].GetInt32() == 0x1e153;
            int left = row[1].GetInt32(), shift = row[3].GetInt32();
            var frame = Enumerable.Repeat(row[2].GetByte(), 640*480).ToArray();
            var runs = new List<byte>();
            for (int y = 0; y < 8; y++)
            {
                runs.Add(1);
                runs.Add(0xa0);
                for (int x = 0; x < 32; x++) runs.Add(unchecked((byte)(32*y+x+shift)));
                runs.Add(1);
            }
            OriginalSpriteRenderer.Item effect = new(left+17,104,0,0,1,34,8,runs.ToArray(),
                translated ? (byte)2 : (byte)0);
            OriginalSpriteRenderer.Draw(frame, [], [effect], colors, 0, 0);
            var hash = Convert.ToHexStringLower(System.Security.Cryptography.SHA256.HashData(frame));
            Check(hash == row[4].GetString(), $"Literal indices {row}");
            count++;
        }
        Check(count == 40, $"Literal scenes {count}");
    }

    private void SpriteRendererChecks()
    {
        using var doc = GameData.Read<JsonDocument>("res://tests/fixtures/sprite-renderer.json");
        var root = doc.RootElement;
        var runs = root.GetProperty("sprites").EnumerateArray().Select(e => Convert.FromHexString(e.GetString()!)).ToArray();
        var background = Enumerable.Range(0, 640*480).Select(i => unchecked((byte)i)).ToArray();
        byte[][] colors = [background[..256], background[57..313]];
        var packed = new List<byte> { (byte)runs.Length, 0 };
        int offset = 0;
        foreach (var run in runs)
        {
            packed.AddRange(BitConverter.GetBytes(offset).Take(3));
            offset += run.Length;
        }
        byte[] spr = packed.Concat(runs.SelectMany(r => r)).ToArray();
        SpriteOffsetChecks();
        SpriteLiteralChecks(colors);
        DenseSpriteChecks(spr, background, colors);
        RefreshChecks(runs[1], background, colors);
        using var overlays = GameData.Read<JsonDocument>("res://tests/fixtures/sprite-overlays.json");
        int tested = 0, suppressed = 0;
        foreach (var test in overlays.RootElement.EnumerateArray())
        {
            var r = test[0];
            var frame = (byte[])background.Clone();
            bool transparent = r.GetArrayLength() == 15;
            byte width = transparent ? r[13].GetByte() : (byte)9;
            byte height = transparent ? r[14].GetByte() : (byte)7;
            var unit = new OriginalSpriteRenderer.Item(r[0].GetInt32(), r[1].GetInt32(), r[12].GetByte(),
                r[2].GetByte(), r[3].GetByte(), width, height, transparent ? Enumerable.Repeat(width, height).ToArray() : runs[1], TemplateFlags: r[7].GetUInt32(),
                Visibility: r[4].GetByte(), Health: r[5].GetByte(), MaximumHealth: r[6].GetByte(),
                Reference: 0x30040, Group: r[9].GetByte() == 2 ? (byte)6 : (byte)5);
            OriginalSpriteRenderer.Selection? selection = r[11].GetByte() == 0 ? null :
                new(r[8].GetByte() == 0 ? null : unit.Reference, r[9].GetByte() == 0 ? null : (byte)5,
                    r[10].GetUInt32() << 1);
            var dirty = new byte[28*28];
            var expectedDirty = new byte[dirty.Length];
            foreach (var tile in test[4].EnumerateArray()) expectedDirty[tile.GetInt32()] = 255;
            int outlines = 0, hidden = 0;
            OriginalSpriteRenderer.Draw(frame, [unit], [], colors, 0, 0, _ => hidden++,
                selection: selection, onSelection: _ => outlines++, dirty: dirty);
            Check(dirty.AsSpan().SequenceEqual(expectedDirty), $"Dirty tiles in scene {tested}: {r}");
            var hash = Convert.ToHexStringLower(System.Security.Cryptography.SHA256.HashData(frame));
            Check(outlines == test[1].GetInt32() && hidden == test[2].GetInt32() &&
                hash == test[3].GetString(), $"Overlay {tested}: {r}, calls {outlines}/{hidden}, frame {hash}");
            if (outlines != 0)
            {
                byte[] withoutSelection = (byte[])background.Clone();
                OriginalSpriteRenderer.Draw(withoutSelection, [unit], [], colors, 0, 0);
                if (!withoutSelection.AsSpan().SequenceEqual(frame)) suppressed++;
            }
            tested++;
        }
        Check(tested == 416 && suppressed >= 100, $"Overlay scenarios {tested}, changed without outlines {suppressed}");
        int scene = 0, moved = 0, recolored = 0;
        foreach (var test in root.GetProperty("cases").EnumerateArray())
        {
            var units = new List<OriginalSpriteRenderer.Item>();
            var effects = new List<OriginalSpriteRenderer.Item>();
            foreach (var input in test.GetProperty("entries").EnumerateArray())
            {
                int kind = input[0].GetInt32();
                (kind < 0 ? units : effects).Add(new(input[4].GetInt32(), input[5].GetInt32(), input[6].GetByte(),
                    input[3].GetByte(), input[2].GetByte(), 9, 7, spr, kind < 0 ? null : (byte)kind, FrameIndex: input[1].GetUInt16()));
            }
            var expected = (byte[])background.Clone();
            foreach (var delta in test.GetProperty("changed").EnumerateArray())
                expected[delta[0].GetInt32()] = delta[1].GetByte();
            byte[] Render(byte[][] palette, byte[]? dirty = null)
            {
                var frame = (byte[])background.Clone();
                OriginalSpriteRenderer.Draw(frame, units.OrderBy(u => u.Owner).ToArray(), effects,
                    palette, 0, test.GetProperty("mode").GetByte(), dirty: dirty);
                return frame;
            }
            var dirty = Enumerable.Repeat((byte)0xa5, 28*28).ToArray();
            var expectedDirty = (byte[])dirty.Clone();
            foreach (var tile in test.GetProperty("dirty").EnumerateArray()) expectedDirty[tile.GetInt32()] = 255;
            var actual = Render(colors, dirty);
            Check(dirty.AsSpan().SequenceEqual(expectedDirty), $"Dirty tiles in base scene {scene}");
            for (int i = 0; i < expected.Length; i++)
                if (actual[i] != expected[i])
                    throw new InvalidDataException($"Scene {scene}, pixel ({i%640},{i/640}) expected {expected[i]}, got {actual[i]}");
            if (!expected.AsSpan().SequenceEqual(Render([colors[0], colors[0]]))) recolored++;
            units[0] = units[0] with { X = units[0].X+1 };
            if (!expected.AsSpan().SequenceEqual(Render(colors))) moved++;
            scene++;
        }
        using var source = GameData.Read<JsonDocument>("res://tests/fixtures/builder.json");
        var builder = new OriginalBuilder(Convert.FromHexString(source.RootElement.GetProperty("arctangent_hex").GetString()!));
        foreach (var row in root.GetProperty("preview").EnumerateArray())
        {
            byte[] ds = new byte[0x6000];
            void Write(int offset, uint value) => BitConverter.TryWriteBytes(ds.AsSpan(offset), value);
            Write(0x2849, 0x5000);
            ds[0x5003] = ds[0x5004] = 1;
            ds[0x5077] = row[1].GetByte();
            ds[0x5078] = (byte)(row[2].GetInt32() == 2 ? 1 : 0);
            if (row[2].GetInt32() > 0)
            {
                Write(0x4f0, 160);
                Write(0x4f4, 192);
            }
            Write(0x1932, 0x100a7);
            Write(0x1936, 95);
            Write(0x27ec, 16);
            Write(0x27f0, 16);
            Write(0x190e, 128);
            Write(0x1912, 128);
            int visits = 0;
            bool Visit(byte layer, uint x, uint y)
            {
                var expected = row[3][visits++];
                return expected[0].GetByte() == layer && expected[1].GetUInt32() == x && expected[2].GetUInt32() == y
                    ? true : throw new InvalidDataException($"Unexpected placement {layer} ({x},{y})");
            }
            OriginalSpriteRenderer.Draw(background, [], [], colors, 0, row[0].GetByte(),
                placement: new(ds, builder, Visit));
            Check(visits == row[3].GetArrayLength() && ds[0x27f4] == row[4].GetByte() &&
                  Convert.ToHexStringLower(ds.AsSpan(0x4f8,8)) == row[5].GetString() &&
                  Convert.ToHexStringLower(ds.AsSpan(0x2841,8)) == row[6].GetString(), $"Preview {row}");
        }
        using var placements = GameData.Read<JsonDocument>("res://tests/fixtures/placement-pixels.json");
        using var native = GameData.Read<JsonDocument>("res://tests/fixtures/placement-native.json");
        int painted = 0;
        foreach (var row in placements.RootElement.EnumerateArray().Concat(native.RootElement.EnumerateArray()))
        {
            var r = row[0];
            byte[] ds = new byte[0x6000], dirty = new byte[784];
            void Write(int address, uint value) => BitConverter.TryWriteBytes(ds.AsSpan(address), value);
            Write(0x2849, 0x5000);
            ds[0x5003] = r[0].GetByte();
            ds[0x5004] = r[1].GetByte();
            ds[0x5077] = r[5].GetByte();
            ds[0x5078] = (byte)(r[2].GetByte() == 2 ? 1 : 0);
            if (r[2].GetByte() != 0) { Write(0x4f0, 160); Write(0x4f4, 192); }
            Write(0x1932, r[3].GetUInt32());
            Write(0x1936, r[4].GetUInt32());
            Write(0x190e, 128);
            Write(0x1912, 128);
            int visits = 0;
            OriginalSpriteRenderer.Preview? rule = null;
            if (r.GetArrayLength() == 7)
            {
                int policy = r[6].GetInt32();
                int cell = (4 + (r[4].GetInt32() >> 5))*32 + 4 + (r[3].GetInt32() >> 5);
                uint[] tiles = new uint[1024], grid = new uint[3072];
                if (policy == 0) tiles[cell] = 1;
                if (policy == 1) grid[1024*r[5].GetByte()+cell] = 64;
                byte[] properties = new byte[16];
                properties[8] = 1;
                Write(0x1969, 0x3000);
                ds[0x504e] = 255;
                ds[0x5058] = 1;
                var world = new BuildCheckWorld(32, 32, tiles, properties, grid,
                    new() { [64] = new byte[54] }, _ => ds[0x5000..0x50ab], [],
                    policy != 4, true, policy == 2 ? cell : -1, []);
                rule = OriginalSpriteRenderer.Preview.Checked(ds, builder, world);
            }
            bool Validate(byte layer, uint x, uint y)
            {
                var point = row[1][visits++];
                Check(layer == r[5].GetByte() && x == point[0].GetUInt32() && y == point[1].GetUInt32(),
                    $"Placement point {r} {visits}");
                bool expected = point[2].GetByte() != 0;
                bool allowed = rule?.Place(layer, x, y) ?? expected;
                if (rule != null) Check(allowed == expected, $"AF07 at {x},{y} in {r}");
                return allowed;
            }
            var frame = (byte[])background.Clone();
            byte[] modes = [3, 5, 10];
            OriginalSpriteRenderer.Draw(frame, [], [], colors, 0, modes[r[5].GetByte()],
                placement: new(ds, builder, Validate, Paint: true), dirty: dirty);
            static string Digest(byte[] bytes) => Convert.ToHexStringLower(System.Security.Cryptography.SHA256.HashData(bytes));
            Check(visits == row[1].GetArrayLength() && ds[0x27f4] == row[2].GetByte() &&
                Digest(frame) == row[3].GetString() && Digest(dirty) == row[4].GetString(), $"Placement pixels {painted}: {r}");
            painted++;
        }
        Check(painted == 480, "Placement coverage");
        Godot.GD.Print($"Sprite mutations {moved} shifted, {recolored} recolored");
        Check(scene == 24 && moved == 21 && recolored == 15, "Sprite frames and mutation controls");
    }
}

public partial class TestRunner
{
    private void SpriteOffsetChecks()
    {
        var game = Environment.GetEnvironmentVariable("NORTHWIND_GAME");
        if (string.IsNullOrEmpty(game)) return;
        using var doc = GameData.Read<JsonDocument>("res://tests/fixtures/sprite-offsets.json");
        int total = 0;
        foreach (var file in doc.RootElement.EnumerateObject())
        {
            byte[] spr = System.IO.File.ReadAllBytes(System.IO.Path.Combine(game, file.Name));
            int count = file.Value[0].GetInt32();
            Check(BitConverter.ToUInt16(spr) == count, $"Frame count {file.Name}");
            var offsets = new byte[4*count];
            for (int i = 0; i < count; i++)
                System.Buffers.Binary.BinaryPrimitives.WriteInt32LittleEndian(offsets.AsSpan(i*4),
                    OriginalSpriteRenderer.FrameOffset(spr, i));
            string hash = Convert.ToHexStringLower(System.Security.Cryptography.SHA256.HashData(offsets));
            Check(hash == file.Value[1].GetString(), $"Frame offsets {file.Name}");
            total += count;
        }
        Check(total == 8137, $"SPR entries {total}");
    }

    private void RefreshChecks(byte[] runs, byte[] background, byte[][] colors)
    {
        using var doc = GameData.Read<JsonDocument>("res://tests/fixtures/sprite-refresh.json");
        var refresh = new OriginalSpriteRefresh();
        var frame = (byte[])background.Clone();
        var visible = Enumerable.Repeat((byte)0x55, frame.Length).ToArray();
        var map = Enumerable.Range(0,1024).Select(i => 0xab000000u | (uint)((i*5+i/32)%8)).ToArray();
        var tiles = Enumerable.Range(0,8192).Select(i => unchecked((byte)(i*13+i/1024*17))).ToArray();
        static string Hash(byte[] data) => Convert.ToHexStringLower(System.Security.Cryptography.SHA256.HashData(data));
        int tick = 0;
        foreach (var row in doc.RootElement.EnumerateArray())
        {
            var p = row[0].EnumerateArray().Select(v => v.GetInt32()).ToArray();
            if (tick%16 == 0) Array.Fill(refresh.View, (byte)255);
            if (tick%11 == 0) Array.Fill(refresh.Screen, (byte)255);
            refresh.Merge();
            refresh.Restore(frame, map, 32, p[1], p[2], tiles, (byte)p[0]);
            OriginalSpriteRenderer.Item unit = new(p[3],p[4],0,0,0,9,7,runs);
            OriginalSpriteRenderer.Draw(frame, p[5] == 0 ? [] : [unit], [], colors, 0, (byte)p[0], dirty: refresh.View);
            refresh.Merge();
            var rects = new List<int[]>();
            var banks = new List<int>();
            refresh.Present(frame, visible, (pos,w,h) => rects.Add([pos,w,h]), banks.Add);
            Check(JsonSerializer.Serialize(rects) == row[1].GetRawText(), $"Refresh rectangles {tick}");
            Check(banks.SequenceEqual(row[2].EnumerateArray().Select(v => v.GetInt32())), $"Refresh banks {tick}");
            Check(Hash(frame) == row[3].GetString(), $"Refresh frame {tick}");
            Check(Hash(visible) == row[4].GetString(), $"Refresh output {tick}");
            Check(Hash(refresh.View) == row[5].GetString(), $"Refresh damage {tick}");
            tick++;
        }
        Check(tick == 64, $"Refresh frames {tick}");
    }
}
