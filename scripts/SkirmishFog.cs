using System.Buffers.Binary;
using Godot;
namespace Northwind;

/// <summary>The fog of war on the screen (docs/fog-of-war.md): 9F38 over the drawn world, what the original draws after it (the widgets of E08B), the pointer 67BD, the small map A24E.</summary>
public sealed partial class SkirmishMain
{
    /// <summary>The key F4 of the port; the original always draws the fog.</summary>
    public bool ShowFog { get; set; } = true;
    private FogLayer _fog = null!;
    public FogLayer Fog => _fog;
    private Node2D _overFog = null!;
    private void BuildFog()
    {
        AddChild(_fog = new FogLayer(this)); AddChild(_overFog = new Node2D { TextureFilter = TextureFilterEnum.Nearest }); _overFog.Draw += DrawOverFog;
    }

    private void RedrawWorld() { QueueRedraw(); _fog.QueueRedraw(); _overFog.QueueRedraw(); }

    private bool Seen(Vector2I cell) { int i = cell.Y * Battle.Map.Width + cell.X; return !Battle.Inside(cell) || i >= Battle.FogMap.Length || !OriginalFogReaders.Hidden(Battle.FogMap[i], (byte)Battle.Rules.PlayerSlot); }
    /// <summary>The bit of the player in [18DA] is clear, or the fog is off.</summary>
    public bool Explored(Vector2I cell) => !ShowFog || Seen(cell);
    /// <summary>67BD..6867: over a cell the player has not seen the pointer finds nothing; an object of somebody else is not found on a tile of the class 1 (the forest, 6859) or while its +20 has no bit of the player (685E).
    /// ADAPTER: the object is the one of the port's hit test (<see cref="Skirmish.At"/>), not of the planes.</summary>
    public SkirmishActor? Pick(Vector2 point)
    {
        var cell = CellAt(point); if (!Explored(cell) || Battle.At(point) is not { } found) return null;
        if ((System.Buffers.Binary.BinaryPrimitives.ReadUInt32LittleEndian(found.Parameters.AsSpan(0x40)) & 0x8000) != 0) return null;   // 6845: the items on the ground, the generators, the stone walls: a click there is one on the bare cell (a unit standing on an item comes before it in At, as the upper planes do in 67F5..6819)
        return found.Record[3] != Battle.Rules.PlayerSlot && !OverTrees(found) && (Battle.Inside(cell) && (Battle.TerrainByte(cell) & 7) == 1 && !Battle.Scouted(cell, Battle.Rules.PlayerSlot) || (found.VisibleTo & (1 << (Battle.Rules.PlayerSlot & 7))) == 0) ? null : found;
    }
    /// <summary>5B04..5B38, the first widget of the panel 4E, which 5716 opens for every single selected object: the selected object of somebody else that has gone into the dark is not selected any more (672F).</summary>
    private void DropHiddenSelection()
    {
        if (Selection.Count == 1 && Battle.Find(Selection.Single()) is { } other && other.Team != 0 && !Explored(other.Cell)) { Selection.Clear(); RefreshUi(); }
    }

    /// <summary>E08B after 9F38: the flags of the squads lie over the fog; so do the box and the mark of the port.</summary>
    private void DrawOverFog()
    {
        if (!_ready) return;
        DrawSquadFlags();
        if (_ui.Visible && _orderMark is { } mark && Battle.Elapsed < _markUntil)
        { _overFog.DrawArc(mark, 15, 0, Mathf.Tau, 32, new Color("f7d67e"), 2); _overFog.DrawCircle(mark, 3, Colors.White); }
        if (!_drag) return;
        var rect = new Rect2(_dragStart, WorldAt(ClampToMap(GetViewport().GetMousePosition())) - _dragStart).Abs();   // the first corner stays on the map ([1C7E], [1C82]) while the view scrolls
        _overFog.DrawRect(rect, new Color(.3f, .9f, .7f, .12f)); _overFog.DrawRect(rect, new Color("88e7bf"), false, 1);
    }

    /// <summary>LE:2 1C50: the colours of the participants on the small map (indices of COLOR1.PAL); the bytes 8..15 are the place of the map [1C58]/[1C5C] = 228h - W / 2, 60h - H / 2 (2588..25AB).</summary>
    public static byte[] SmallMapColors(int width, int height)
    {
        byte[] colors = [0x26, 0x87, 0x95, 0xc0, 0x04, 0x53, 0x42, 0x60, 0, 0, 0, 0, 0, 0, 0, 0];
        BinaryPrimitives.WriteInt32LittleEndian(colors.AsSpan(8), 0x228 - (width >> 1)); BinaryPrimitives.WriteInt32LittleEndian(colors.AsSpan(12), 0x60 - (height >> 1)); return colors;
    }
    public double SmallMapMs;   // G195
    public Image? SmallMapImage { get; private set; } private ImageTexture? _smallMap; private byte[] _smallMapRgb = []; private long _smallMapUpdate = -1;
    private byte[] _smallMapBasePalette = []; private int[][]? _smallMapBaseSource;   // G195
    internal int[] TileColour(int cell) => _terrainColors[Battle.Map.Cells[cell] & 65535];
    /// <summary>A24E..A31B: a cell the player has not seen is black, else the owner of the object of the plane 2 or 1, else the colour of the tile. The original draws it after every world step ([1C4E]).</summary>
    public Texture2D SmallMap()
    {
        int w = Battle.Map.Width, h = Battle.Map.Height, plane = w * h;
        if (_smallMap != null && SmallMapImage!.GetWidth() == w && SmallMapImage.GetHeight() == h && _smallMapUpdate == Battle.UpdatesRun) return _smallMap;
        long t0 = System.Diagnostics.Stopwatch.GetTimestamp();   // G195
        if (_smallMapRgb.Length != plane * 3) { _smallMapRgb = new byte[plane * 3]; _smallMap = null; }
        if (!ReferenceEquals(_smallMapBaseSource, _terrainColors))
        {
            _smallMapBaseSource = _terrainColors;
            _smallMapBasePalette = new byte[_terrainColors.Length * 3];
            for (int t = 0; t < _terrainColors.Length; t++) { var c = _terrainColors[t]; _smallMapBasePalette[t * 3] = (byte)c[0]; _smallMapBasePalette[t * 3 + 1] = (byte)c[1]; _smallMapBasePalette[t * 3 + 2] = (byte)c[2]; }
        }
        var graphics = FogLayer.Graphics; var pal = graphics.Palette; var cells = Battle.Occupancy.Cells; var fog = Battle.FogMap; var mapCells = Battle.Map.Cells;
        byte player = (byte)Battle.Rules.PlayerSlot, last = (byte)(Battle.ParticipantCount - 1); var colors = SmallMapColors(w, h);
        byte darkR = pal[0], darkG = pal[1], darkB = pal[2];
        bool showFog = ShowFog; int fogLen = fog.Length;
        for (int i = 0; i < plane; i++)
        {
            int dst = i * 3;
            byte fogByte = showFog && i < fogLen ? fog[i] : (byte)0;
            uint reference = cells[2 * plane + i];
            if (reference == 0) reference = cells[plane + i];
            int owner = reference != 0 && Battle.Find(reference) is { } actor ? actor.Record[3] : -1;
            int source = OriginalFogReaders.MinimapSource(fogByte, player, owner, last);
            if (source == OriginalFogReaders.Dark) { _smallMapRgb[dst] = darkR; _smallMapRgb[dst + 1] = darkG; _smallMapRgb[dst + 2] = darkB; }
            else if (source >= 0) { int pi = colors[source] * 3; _smallMapRgb[dst] = pal[pi]; _smallMapRgb[dst + 1] = pal[pi + 1]; _smallMapRgb[dst + 2] = pal[pi + 2]; }
            else { int ti = (int)(mapCells[i] & 65535) * 3; _smallMapRgb[dst] = _smallMapBasePalette[ti]; _smallMapRgb[dst + 1] = _smallMapBasePalette[ti + 1]; _smallMapRgb[dst + 2] = _smallMapBasePalette[ti + 2]; }
        }
        _smallMapUpdate = Battle.UpdatesRun;
        if (_smallMap == null) { SmallMapImage = Image.CreateFromData(w, h, false, Image.Format.Rgb8, _smallMapRgb); _smallMap = ImageTexture.CreateFromImage(SmallMapImage); }
        else { SmallMapImage!.SetData(w, h, false, Image.Format.Rgb8, _smallMapRgb); _smallMap.Update(SmallMapImage); }
        SmallMapMs += (System.Diagnostics.Stopwatch.GetTimestamp() - t0) * 1000.0 / System.Diagnostics.Stopwatch.Frequency;   // G195
        return _smallMap;
    }

    /// <summary>9F38 for the screen of the port: a shader over the finished world that takes every pixel back to its index of the palette (6 bits of a colour, as the DAC has them), shades it by the weight of
    /// the 32×32 tile (WORK.SPR 166..193) with FADE_COL.TAB and paints the closed cells black. ADAPTERS: a colour outside of the palette (the marks of the port) takes the nearest index; the equal colours
    /// 182/183 and 185/186 share one index, their shades differ by one step; the map outside its border counts as not seen on every side (9FAB..9FED fills one of two on a map 14 cells wide).</summary>
    public sealed partial class FogLayer(SkirmishMain game) : Node2D
    {
        private static OriginalFogGraphics? _graphics; private static Texture2D? _weights, _shades, _palette, _index;
        public static OriginalFogGraphics Graphics => _graphics ??= OriginalFogGraphics.Load();
        private byte[] _cells = []; private byte[] _scratch = []; private Vector2I _size; private Image? _image; private ImageTexture? _texture;   // G195
        private bool _anyDark = true;   // G195
        /// <summary>The cells as the shader gets them: 255 not seen, a border of one cell around the map.</summary>
        public byte[] Cells => _cells;

        private const string Code = """
            shader_type canvas_item;
            render_mode unshaded, blend_disabled;
            uniform sampler2D screen : hint_screen_texture, repeat_disable, filter_nearest;
            uniform sampler2D cells : filter_nearest; uniform sampler2D weights : filter_nearest; uniform sampler2D shades : filter_nearest;
            uniform sampler2D colours : filter_nearest; uniform sampler2D indices : filter_nearest;
            varying vec2 world;
            void vertex() { world = VERTEX; }
            bool dark(ivec2 c) { return texelFetch(cells, c + ivec2(1), 0).r > 0.5; }
            void fragment() {
                ivec2 p = ivec2(floor(world)); ivec2 c = p / 32; ivec2 q = p - c * 32;
                if (!dark(c)) discard;
                bool n = dark(c + ivec2(0, -1)), w = dark(c + ivec2(-1, 0)), e = dark(c + ivec2(1, 0)), s = dark(c + ivec2(0, 1));
                int corners = 0;
                if (n && e && dark(c + ivec2(1, -1))) corners += 1;
                if (n && w && dark(c + ivec2(-1, -1))) corners += 2;
                if (w && s && dark(c + ivec2(-1, 1))) corners += 4;
                if (e && s && dark(c + ivec2(1, 1))) corners += 8;
                if (corners == 0) discard;
                if (corners == 15) COLOR = vec4(texelFetch(colours, ivec2(0), 0).rgb, 1.0);
                else {
                    int tile = 2 * corners - 2 + (c.x + c.y) % 2;
                    int weight = int(round(texelFetch(weights, ivec2(tile % 8, tile / 8) * 32 + q, 0).r * 255.0));
                    ivec3 rgb = ivec3(round(textureLod(screen, SCREEN_UV, 0.0).rgb * 255.0)) / 4;
                    int at = rgb.r + rgb.g * 64 + rgb.b * 4096;
                    int index = int(round(texelFetch(indices, ivec2(at % 512, at / 512), 0).r * 255.0));
                    int shade = int(round(texelFetch(shades, ivec2(index, weight), 0).r * 255.0));
                    COLOR = vec4(texelFetch(colours, ivec2(shade, 0), 0).rgb, 1.0);
                }
            }
            """;

        public override void _Ready()
        {
            static ImageTexture Make(int w, int h, Image.Format format, byte[] data) => ImageTexture.CreateFromImage(Image.CreateFromData(w, h, false, format, data));
            _weights ??= Make(256, 128, Image.Format.R8, Graphics.Weights); _shades ??= Make(256, 9, Image.Format.R8, Graphics.ShadeIndices);
            _palette ??= Make(256, 1, Image.Format.Rgb8, Graphics.Palette); _index ??= Make(512, 512, Image.Format.R8, Graphics.IndexOfColour());
            var material = new ShaderMaterial { Shader = new Shader { Code = Code } };
            material.SetShaderParameter("weights", _weights); material.SetShaderParameter("shades", _shades); material.SetShaderParameter("colours", _palette); material.SetShaderParameter("indices", _index);
            Material = material;
        }

        /// <summary>[18DA] of the running battle as the texture of the shader.</summary>
        public void Refresh()
        {
            var battle = game.Battle; int w = battle.Map.Width, h = battle.Map.Height; var fog = battle.FogMap; if (fog.Length != w * h) return;
            int need = (w + 2) * (h + 2);
            if (_scratch.Length != need) { _scratch = new byte[need]; Array.Fill(_scratch, (byte)255); }   // G195
            byte player = (byte)battle.Rules.PlayerSlot;
            bool anyDark = false;
            for (int y = 0; y < h; y++)
            {
                int srcRow = y * w, dstRow = (y + 1) * (w + 2) + 1;
                for (int x = 0; x < w; x++)
                {
                    byte v = OriginalFogReaders.Hidden(fog[srcRow + x], player) ? (byte)255 : (byte)0;
                    _scratch[dstRow + x] = v;
                    if (v != 0) anyDark = true;
                }
            }
            _anyDark = anyDark;
            if (_size == new Vector2I(w, h) && _scratch.AsSpan().SequenceEqual(_cells)) return;
            if (_cells.Length != need) _cells = new byte[need];
            Buffer.BlockCopy(_scratch, 0, _cells, 0, need);
            if (_size != new Vector2I(w, h)) { _size = new(w, h); _image = Image.CreateFromData(w + 2, h + 2, false, Image.Format.R8, _cells); _texture = ImageTexture.CreateFromImage(_image); ((ShaderMaterial)Material).SetShaderParameter("cells", _texture); }
            else { _image!.SetData(w + 2, h + 2, false, Image.Format.R8, _cells); _texture!.Update(_image); }
        }

        public override void _Draw()
        {
            if (!game._ready || !game.ShowFog) return;
            Refresh(); if (_texture == null) return;
            var back = GetViewport().GetCanvasTransform().AffineInverse(); var from = back * Vector2.Zero;   // all of the window: the frame of the HUD lies over it
            var view = new Rect2(from, back * GetViewport().GetVisibleRect().Size - from).Intersection(new Rect2(0, 0, _size.X * 32, _size.Y * 32));
            if (!view.HasArea()) return;
            if (game.FastDraw)   // G195: shader discards every pixel with !dark(c); skip full-screen screen_texture copy when no visible cell is dark, or clip to dark bounds
            {
                if (!_anyDark) return;
                int x0 = Math.Max(0, (int)MathF.Floor(view.Position.X / 32f));
                int y0 = Math.Max(0, (int)MathF.Floor(view.Position.Y / 32f));
                int x1 = Math.Min(_size.X - 1, (int)MathF.Floor(view.End.X / 32f));
                int y1 = Math.Min(_size.Y - 1, (int)MathF.Floor(view.End.Y / 32f));
                int minX = int.MaxValue, minY = int.MaxValue, maxX = int.MinValue, maxY = int.MinValue;
                int stride = _size.X + 2;
                for (int cy = y0; cy <= y1; cy++)
                {
                    int row = (cy + 1) * stride + 1;
                    for (int cx = x0; cx <= x1; cx++)
                        if (_cells[row + cx] != 0)
                        {
                            if (cx < minX) minX = cx; if (cx > maxX) maxX = cx;
                            if (cy < minY) minY = cy; if (cy > maxY) maxY = cy;
                        }
                }
                if (minX > maxX) return;
                var darkRect = new Rect2(minX * 32, minY * 32, (maxX - minX + 1) * 32, (maxY - minY + 1) * 32);
                view = view.Intersection(darkRect);
                if (!view.HasArea()) return;
            }
            DrawRect(view, Colors.White);
        }
    }
}
