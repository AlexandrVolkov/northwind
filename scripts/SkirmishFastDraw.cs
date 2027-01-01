using System;
using System.Buffers.Binary;
using System.Collections.Generic;
using Godot;

namespace Northwind;

/// <summary>NOT the original (docs/remake.md, G195; off in the pure port via <see cref="FastDraw"/>): viewport-culled, zero-LINQ, overlap-safe layered texture batching
/// and static cached terrain canvas item for high-unit-count scenes (2000+ visible warriors). Produces pixel-identical output to <see cref="DrawBody"/>.</summary>
public sealed partial class SkirmishMain
{
    /// <summary>Enables G195 viewport-culled batched rendering and per-frame visible caching. False in the pure port so the port renders identically to before.</summary>
    public bool FastDraw { get; set; }

    // Per-frame visible actor cache (reused across SkirmishMain, RemakeOverlay, and Shades without LINQ allocations).
    private ulong _frameCacheId = ulong.MaxValue;
    private Skirmish? _frameCacheBattle;
    private Rect2 _frameCacheRect;
    private readonly List<SkirmishActor> _frameVisible = new(2048);
    private readonly List<SkirmishActor> _frameBridges = new(64);
    private readonly List<(float Y, float X, int Seq, SkirmishActor? Actor, byte[]? Print)> _frameLayer = new(2048);

    // Static cached terrain RenderingServer CanvasItem (drawn behind SkirmishMain, rebuilt only when visible tiles/HD mode change).
    private Rid _terrainCi;
    private Skirmish? _terrainBattle;
    private Rid _terrainSheetRid;
    private int _terrainX0, _terrainY0, _terrainX1, _terrainY1;
    private ushort[] _terrainTileCache = [];
    // Fast per-template frame & Rid caches (avoid string-tuple hashing and Texture2D.GetRid P/Invoke per actor).
    private readonly Dictionary<(string, int), Dictionary<int, BattleFrame>> _fastFrames = [];
    private readonly Dictionary<int, Rid> _teamSheetRids = [];
    private Rid _spritesRid, _spritesHordeRid;

    // Overlap-safe layered texture batcher (zero allocations per frame).
    private struct BatchQuad
    {
        public Rid Tex;
        public Rect2 Dest;
        public Rect2 Src;
        public Color Modulate;
        public int Layer;
    }

    private BatchQuad[] _batchQuads = new BatchQuad[4096];
    private int _batchCount;
    private int _batchMaxLayer;
    private int[] _batchCellStamp = [];
    private int[] _batchCellHead = [];
    private int _batchGridW, _batchGridH, _batchStamp;
    private int[] _batchNodeQuad = new int[8192];
    private int[] _batchNodeNext = new int[8192];
    private int _batchNodeCount;
    // Per-layer texture buckets for O(N) FlushBatch (reused across flushes).
    private int[] _layerHead = new int[64];
    private int[] _layerTail = new int[64];
    private int[] _quadNextInLayer = new int[4096];
    private readonly List<(Rid Tex, int Head, int Tail)> _texBuckets = new(32);
    private int[] _quadNextInTex = new int[4096];

    internal IReadOnlyList<SkirmishActor> VisibleDrawn(Rect2 view)
    {
        if (!FastDraw) return [.. DrawnObjects];
        ulong frame = Engine.GetProcessFrames();
        if (_frameCacheId == frame && ReferenceEquals(_frameCacheBattle, Battle) && _frameCacheRect.Encloses(view))
            return _frameVisible;
        FillVisibleCache(view, fillBridgesAndLayer: false);
        return _frameVisible;
    }

    private void FillVisibleCache(Rect2 cull, bool fillBridgesAndLayer)
    {
        _frameCacheId = Engine.GetProcessFrames();
        _frameCacheBattle = Battle;
        _frameCacheRect = cull;
        _frameVisible.Clear();
        if (fillBridgesAndLayer) { _frameBridges.Clear(); _frameLayer.Clear(); }
        float minX = cull.Position.X, minY = cull.Position.Y, maxX = cull.End.X, maxY = cull.End.Y;
        var actors = Battle.Actors;
        int seq = 0;
        for (int i = 0; i < actors.Count; i++)
        {
            var a = actors[i];
            var pos = a.Position;
            if (pos.X < minX || pos.X > maxX || pos.Y < minY || pos.Y > maxY) continue;
            bool alive = a.Alive;
            if ((alive || a.Collapsing) && a.Index02 == 7 || Skirmish.IsWorkerPit(a))
            {
                if (fillBridgesAndLayer) _frameBridges.Add(a);
                continue;
            }
            if ((alive || a.Dying || a.Collapsing || Battle.StruckDown(a)) && (!Skirmish.IsHiddenAnimal(a) || Battle.IsLocalLegend(a)) && a.Index02 != 7 && !Skirmish.IsWorkerPit(a) && (!Skirmish.UndrawnTemplate(a) || Battle.IsLocalLegend(a)) && !Skirmish.HiddenDragon(a))   // C167 as DrawnObjects
            {
                _frameVisible.Add(a);
                if (fillBridgesAndLayer) _frameLayer.Add((pos.Y, pos.X, seq++, a, null));
            }
        }
    }

    private void FreeFastDraw()
    {
        if (_terrainCi.IsValid) { RenderingServer.FreeRid(_terrainCi); _terrainCi = default; }
        _terrainBattle = null;
        _terrainSheetRid = default;
    }

    private void ClearFastTerrain()
    {
        if (_terrainCi.IsValid && _terrainBattle != null)
        {
            RenderingServer.CanvasItemClear(_terrainCi);
            _terrainBattle = null;
            _terrainSheetRid = default;
        }
    }

    private BattleFrame? LookupFrameFast(string file, int templateIndex, int frameIndex, int fallbackFrame)
    {
        if (!_fastFrames.TryGetValue((file, templateIndex), out var map))
        {
            map = [];
            foreach (var kv in _frames)
                if (kv.Key.Item1 == file && kv.Key.Item2 == templateIndex) map[kv.Key.Item3] = kv.Value;
            _fastFrames[(file, templateIndex)] = map;
        }
        if (map.TryGetValue(frameIndex, out var frame)) return frame;
        if (fallbackFrame != frameIndex && map.TryGetValue(fallbackFrame, out frame)) return frame;
        return FrameOfArmy(file, frameIndex, out var shared) ? shared : null;
    }

    private void UpdateFastTerrain(int x0, int y0, int x1, int y1)
    {
        if (!_terrainCi.IsValid)
        {
            _terrainCi = RenderingServer.CanvasItemCreate();
            RenderingServer.CanvasItemSetParent(_terrainCi, GetCanvasItem());
            RenderingServer.CanvasItemSetDrawBehindParent(_terrainCi, true);
            RenderingServer.CanvasItemSetDefaultTextureFilter(_terrainCi, RenderingServer.CanvasItemTextureFilter.Nearest);
        }
        int w = Battle.Map.Width;
        var cells = Battle.Map.Cells;
        int sampleTile = (x0 < x1 && y0 < y1) ? (int)(cells[y0 * w + x0] & 65535) : 0;
        Texture2D? hdSample = null;
        bool useHd = Pictures != null && Pictures.TileQuad(sampleTile, Vector2.Zero, out hdSample, out _, out _);
        Rid sheetRid = useHd ? hdSample!.GetRid() : _terrain.GetRid();
        int count = Math.Max(0, (x1 - x0) * (y1 - y0));

        bool dirty = !ReferenceEquals(_terrainBattle, Battle) || _terrainSheetRid != sheetRid
            || _terrainX0 != x0 || _terrainY0 != y0 || _terrainX1 != x1 || _terrainY1 != y1
            || _terrainTileCache.Length < count;
        if (!dirty)
        {
            int k = 0;
            for (int y = y0; y < y1 && !dirty; y++)
            {
                int row = y * w;
                for (int x = x0; x < x1; x++)
                    if (_terrainTileCache[k++] != (ushort)(cells[row + x] & 65535)) { dirty = true; break; }
            }
        }
        if (!dirty) return;

        if (_terrainTileCache.Length < count) _terrainTileCache = new ushort[Math.Max(count, 4096)];
        _terrainBattle = Battle;
        _terrainSheetRid = sheetRid;
        _terrainX0 = x0; _terrainY0 = y0; _terrainX1 = x1; _terrainY1 = y1;
        RenderingServer.CanvasItemClear(_terrainCi);
        int idx = 0;
        for (int y = y0; y < y1; y++)
        {
            int row = y * w;
            float py = y * 32;
            for (int x = x0; x < x1; x++)
            {
                ushort tile = (ushort)(cells[row + x] & 65535);
                _terrainTileCache[idx++] = tile;
                if (useHd && Pictures!.TileQuad(tile, new Vector2(x * 32, py), out _, out var hdPlace, out var hdRegion))
                    RenderingServer.CanvasItemAddTextureRectRegion(_terrainCi, hdPlace, sheetRid, hdRegion);
                else
                    RenderingServer.CanvasItemAddTextureRectRegion(_terrainCi, new Rect2(x * 32, py, 32, 32), sheetRid, new Rect2((tile & 31) * 32, (tile >> 5) * 32, 32, 32));
            }
        }
    }

    private void BeginBatch()
    {
        int w = Battle.Map.Width, h = Battle.Map.Height, area = w * h;
        if (_batchGridW != w || _batchGridH != h)
        {
            _batchGridW = w; _batchGridH = h;
            _batchCellStamp = new int[area];
            _batchCellHead = new int[area];
            _batchStamp = 0;
        }
        _batchCount = 0;
        _batchMaxLayer = 0;
        _batchNodeCount = 0;
        if (++_batchStamp == int.MaxValue) { Array.Clear(_batchCellStamp); _batchStamp = 1; }
    }

    private void QueueBatchSprite(Rid bodyTex, Rect2 dest, Rect2 src, Color bodyMod, Rid clothTex = default, Color clothMod = default)
    {
        int w = _batchGridW, h = _batchGridH, stamp = _batchStamp;
        // Expand by 1 world px in overlap check so adjacent sprites at fractional zoom never swap boundary pixels.
        var padded = dest.Grow(1f);
        int x0 = Math.Clamp((int)MathF.Floor(padded.Position.X / 32f), 0, w - 1);
        int y0 = Math.Clamp((int)MathF.Floor(padded.Position.Y / 32f), 0, h - 1);
        int x1 = Math.Clamp((int)MathF.Floor(padded.End.X / 32f), 0, w - 1);
        int y1 = Math.Clamp((int)MathF.Floor(padded.End.Y / 32f), 0, h - 1);

        int layer = 0;
        for (int cy = y0; cy <= y1; cy++)
        {
            int row = cy * w;
            for (int cx = x0; cx <= x1; cx++)
            {
                int ci = row + cx;
                if (_batchCellStamp[ci] != stamp) continue;
                for (int n = _batchCellHead[ci]; n >= 0; n = _batchNodeNext[n])
                {
                    ref readonly var prev = ref _batchQuads[_batchNodeQuad[n]];
                    if (prev.Layer >= layer && prev.Dest.Intersects(padded, true))
                        layer = prev.Layer + 1;
                }
            }
        }

        bool hasCloth = clothTex.IsValid;
        int need = _batchCount + (hasCloth ? 2 : 1);
        if (need > _batchQuads.Length)
        {
            int nextSize = _batchQuads.Length * 2;
            Array.Resize(ref _batchQuads, nextSize);
            Array.Resize(ref _quadNextInLayer, nextSize);
            Array.Resize(ref _quadNextInTex, nextSize);
        }

        int bodyIdx = _batchCount++;
        _batchQuads[bodyIdx] = new BatchQuad { Tex = bodyTex, Dest = dest, Src = src, Modulate = bodyMod, Layer = layer };
        int topIdx = bodyIdx;
        int topLayer = layer;
        if (hasCloth)
        {
            topIdx = _batchCount++;
            topLayer = layer + 1;
            _batchQuads[topIdx] = new BatchQuad { Tex = clothTex, Dest = dest, Src = src, Modulate = clothMod, Layer = topLayer };
        }
        if (topLayer > _batchMaxLayer) _batchMaxLayer = topLayer;

        for (int cy = y0; cy <= y1; cy++)
        {
            int row = cy * w;
            for (int cx = x0; cx <= x1; cx++)
            {
                int ci = row + cx;
                if (_batchNodeCount == _batchNodeQuad.Length)
                {
                    int nextSize = _batchNodeQuad.Length * 2;
                    Array.Resize(ref _batchNodeQuad, nextSize);
                    Array.Resize(ref _batchNodeNext, nextSize);
                }
                int node = _batchNodeCount++;
                _batchNodeQuad[node] = topIdx;
                if (_batchCellStamp[ci] != stamp) { _batchCellStamp[ci] = stamp; _batchNodeNext[node] = -1; }
                else _batchNodeNext[node] = _batchCellHead[ci];
                _batchCellHead[ci] = node;
            }
        }
    }

    private void FlushBatch(Rid canvasItem)
    {
        if (_batchCount == 0) return;
        int layers = _batchMaxLayer + 1;
        if (layers > _layerHead.Length)
        {
            int nextSize = Math.Max(layers, _layerHead.Length * 2);
            Array.Resize(ref _layerHead, nextSize);
            Array.Resize(ref _layerTail, nextSize);
        }
        for (int l = 0; l < layers; l++) _layerHead[l] = _layerTail[l] = -1;
        for (int i = 0; i < _batchCount; i++)
        {
            int l = _batchQuads[i].Layer;
            _quadNextInLayer[i] = -1;
            if (_layerHead[l] < 0) _layerHead[l] = _layerTail[l] = i;
            else { _quadNextInLayer[_layerTail[l]] = i; _layerTail[l] = i; }
        }
        Rid lastTex = default;
        for (int l = 0; l < layers; l++)
        {
            int first = _layerHead[l];
            if (first < 0) continue;
            _texBuckets.Clear();
            for (int q = first; q >= 0; q = _quadNextInLayer[q])
            {
                var tex = _batchQuads[q].Tex;
                _quadNextInTex[q] = -1;
                int found = -1;
                for (int t = 0; t < _texBuckets.Count; t++)
                    if (_texBuckets[t].Tex == tex) { found = t; break; }
                if (found < 0) _texBuckets.Add((tex, q, q));
                else
                {
                    var b = _texBuckets[found];
                    _quadNextInTex[b.Tail] = q;
                    _texBuckets[found] = (b.Tex, b.Head, q);
                }
            }
            if (lastTex.IsValid && _texBuckets.Count > 1)
            {
                for (int t = 1; t < _texBuckets.Count; t++)
                    if (_texBuckets[t].Tex == lastTex) { (_texBuckets[0], _texBuckets[t]) = (_texBuckets[t], _texBuckets[0]); break; }
            }
            for (int t = 0; t < _texBuckets.Count; t++)
            {
                var tex = _texBuckets[t].Tex;
                lastTex = tex;
                for (int q = _texBuckets[t].Head; q >= 0; q = _quadNextInTex[q])
                {
                    ref readonly var item = ref _batchQuads[q];
                    RenderingServer.CanvasItemAddTextureRectRegion(canvasItem, item.Dest, tex, item.Src, item.Modulate);
                }
            }
        }
        _batchCount = 0;
        _batchMaxLayer = 0;
        _batchNodeCount = 0;
        if (++_batchStamp == int.MaxValue) { Array.Clear(_batchCellStamp); _batchStamp = 1; }
    }

    private bool QueueFrameQuad(BattleFrame f, Vector2 at, int owner = -1)
    {
        int colours = owner >= 0 && f.TeamSlot >= 0 ? Battle.ColorTable((byte)owner) : -1;
        if (Pictures != null && Pictures.FrameQuadRids(f, at, colours, out var bodyRid, out var clothRid, out var clothColor, out var place, out var region))
        {
            QueueBatchSprite(bodyRid, place, region, Colors.White, clothRid, clothColor);
            return true;
        }
        var dest = new Rect2(at, new Vector2(f.Width, f.Height));
        if (colours >= 0)
        {
            if (!_teamSheetRids.TryGetValue(colours, out var sheetRid) && _teamSheets.TryGetValue(colours, out var sheet))
                _teamSheetRids[colours] = sheetRid = sheet.GetRid();
            if (sheetRid.IsValid)
            {
                QueueBatchSprite(sheetRid, dest, new Rect2((f.TeamSlot & 63) * 64, (f.TeamSlot >> 6) * 64, f.Width, f.Height), Colors.White);
                return true;
            }
        }
        Rid baseRid = f.Page == 1
            ? (_spritesHordeRid.IsValid ? _spritesHordeRid : _spritesHordeRid = _spritesHorde.GetRid())
            : (_spritesRid.IsValid ? _spritesRid : _spritesRid = _sprites.GetRid());
        QueueBatchSprite(baseRid, dest, new Rect2(f.X, f.Y, f.Width, f.Height), Colors.White);
        return true;
    }

    private void DrawBodyFast()
    {
        if (!_ready) return;
        var half = GetViewportRect().Size / Camera.Zoom / 2;
        var first = (Vector2I)((Camera.Position - half) / 32).Floor();
        Battle.ViewCorner = first;
        var last = (Vector2I)((Camera.Position + half) / 32).Ceil();
        int x0 = Math.Max(0, first.X), y0 = Math.Max(0, first.Y);
        int x1 = Math.Min(Battle.Map.Width, last.X), y1 = Math.Min(Battle.Map.Height, last.Y);
        UpdateFastTerrain(x0, y0, x1, y1);

        var worldView = new Rect2(Camera.Position - half, half * 2);
        var cull = worldView.Grow(256);
        float cMinX = cull.Position.X, cMinY = cull.Position.Y, cMaxX = cull.End.X, cMaxY = cull.End.Y;
        bool InCull(Vector2 p) => p.X >= cMinX && p.X <= cMaxX && p.Y >= cMinY && p.Y <= cMaxY;

        foreach (var record in Battle.Sparks)
        {
            var pt = new Vector2(BinaryPrimitives.ReadUInt32LittleEndian(record.AsSpan(7)), BinaryPrimitives.ReadUInt32LittleEndian(record.AsSpan(0xc)));
            if (!InCull(pt)) continue;
            if (_frames.TryGetValue(("ARMY__00.EFF", record[0], BinaryPrimitives.ReadUInt16LittleEndian(record.AsSpan(3))), out var spark))
                DrawFrame(spark, OriginalEffectAnchor(record, spark.Width, spark.Height));
        }
        if (Battle.PoolEffects(2, 0x1a, 7) is { Count: > 0 } clouds)
            for (int i = 0; i < clouds.Count; i++)
            {
                var cloud = clouds[i];
                var pt = new Vector2(BinaryPrimitives.ReadUInt32LittleEndian(cloud.AsSpan(7)), BinaryPrimitives.ReadUInt32LittleEndian(cloud.AsSpan(0xc)));
                if (!InCull(pt)) continue;
                if (_frames.TryGetValue(("ARMY__02.EFF", cloud[0], BinaryPrimitives.ReadUInt16LittleEndian(cloud.AsSpan(3))), out var dustFrame))
                    DrawFrame(dustFrame, OriginalEffectAnchor(cloud, dustFrame.Width, dustFrame.Height));
            }
        var pits = Battle.Pits;
        for (int i = 0; i < pits.Count; i++)
        {
            var pit = pits[i];
            var spot = new Vector2(BinaryPrimitives.ReadUInt32LittleEndian(pit.AsSpan(4)), BinaryPrimitives.ReadUInt32LittleEndian(pit.AsSpan(8)));
            if (!InCull(spot)) continue;
            if (_frames.TryGetValue(("ARMY__03.DAT", 12, BinaryPrimitives.ReadUInt16LittleEndian(pit.AsSpan(1))), out var pitFrame))
                DrawFrame(pitFrame, spot - new Vector2(pitFrame.Width >> 1, (pitFrame.Height >> 1) + pit[0x0c]));
        }

        FillVisibleCache(cull, fillBridgesAndLayer: true);
        for (int i = 0; i < _frameBridges.Count; i++) DrawActor(_frameBridges[i]);
        if (RuinsUnder) DrawRuinsCulled(cMinX, cMinY, cMaxX, cMaxY);
        GroundDrawn?.Invoke();

        int seq = _frameLayer.Count;
        foreach (var r in Battle.DeathPictures)
        {
            if ((Battle.Fx.Types.Of(r[1], r[0]).Mode & 4) != 0) continue;
            float rx = BinaryPrimitives.ReadUInt32LittleEndian(r.AsSpan(7)), ry = BinaryPrimitives.ReadUInt32LittleEndian(r.AsSpan(0xc));
            if (rx < cMinX || rx > cMaxX || ry < cMinY || ry > cMaxY) continue;
            _frameLayer.Add((ry, rx, seq++, null, r));
        }
        var prints = Battle.PoolEffects(0, 1, 0x10, 0x17);
        if (prints != null)
            for (int i = 0; i < prints.Count; i++)
            {
                var p = prints[i];
                float px = BinaryPrimitives.ReadUInt32LittleEndian(p.AsSpan(7)), py = BinaryPrimitives.ReadUInt32LittleEndian(p.AsSpan(0xc));
                if (px < cMinX || px > cMaxX || py < cMinY || py > cMaxY) continue;
                _frameLayer.Add((py, px, seq++, null, p));
            }

        _frameLayer.Sort(static (a, b) =>
        {
            int c = a.Y.CompareTo(b.Y);
            if (c != 0) return c;
            c = a.X.CompareTo(b.X);
            return c != 0 ? c : a.Seq.CompareTo(b.Seq);
        });

        var ci = GetCanvasItem();
        bool debug = _ui.Visible;
        int playerSlot = Battle.Rules.PlayerSlot;
        var driftFn = Drift;
        bool hasSel = Selection.Count > 0;
        BeginBatch();

        for (int i = 0; i < _frameLayer.Count; i++)
        {
            var entry = _frameLayer[i];
            if (entry.Actor is { } actor)
            {
                if (Skirmish.IsHidden(actor)) continue;
                Vector2 shift = driftFn != null ? driftFn(actor) : Vector2.Zero;
                bool unseen = Battle.HiddenFrom(actor, playerSlot);
                bool underTrees = (unseen || Battle.UnderTrees(actor)) && !OverTrees(actor);
                bool selected = hasSel && Selection.Contains(actor.Id);
                bool special = debug || underTrees || selected || actor.Smithy && SmithyLook != null || actor.Grade > 0 && GradeLook != null || actor.TowerKind != TowerKind.Plain && TowerLook != null;
                if (!special)
                {
                    int frameIndex = Skirmish.IsMageUnit(actor) && Battle.VanishFrame(actor) is { } vanishing ? vanishing : actor.Frame;
                    var (lookFile, lookTemplate) = DrawnAs(actor);
                    var frame = LookupFrameFast(lookFile, lookTemplate, frameIndex, actor.Frame) ?? (lookFile != actor.Source.TemplateFile || lookTemplate != actor.Source.TemplateIndex ? LookupFrameFast(actor.Source.TemplateFile, actor.Source.TemplateIndex, frameIndex, actor.Frame) : null);
                    if (frame != null)
                    {
                        QueueFrameQuad(frame, OriginalAnchor(actor, frame.Width, frame.Height) + shift, actor.Record[3]);
                        continue;
                    }
                }
                FlushBatch(ci);
                if (shift != Vector2.Zero) DrawSetTransform(shift);
                DrawActor(actor);
                if (shift != Vector2.Zero) DrawSetTransform(Vector2.Zero);
                continue;
            }
            var print = entry.Print!;
            if (print[0] is not (1 or 0x10 or 0x17) || print[1] != 0)
            {
                string file = Battle.ArmyFileName(print[1]); int number = BinaryPrimitives.ReadUInt16LittleEndian(print.AsSpan(3));
                if (FrameOfArmy(file.Replace(".DAT", ".EFF"), number, out var df) || FrameOfArmy(file, number, out df))
                    QueueFrameQuad(df, OriginalEffectAnchor(print, df.Width, df.Height), print[2] == 0xff ? -1 : print[2]);
                continue;
            }
            if (OriginalFootsteps.Anchor(print, Battle.Fx.Types) is { } at && _frames.TryGetValue(("ARMY__00.EFF", print[0], BinaryPrimitives.ReadUInt16LittleEndian(print.AsSpan(3))), out var footFrame))
                QueueFrameQuad(footFrame, new Vector2(at.X, at.Y));
        }
        FlushBatch(ci);

        // Over-layer flags (mode 6)
        var flags2 = Battle.PoolEffects(2, 0x1c, 0x1d);
        if (flags2 != null)
            for (int i = 0; i < flags2.Count; i++)
            {
                var f = flags2[i];
                if (InCull(new Vector2(BinaryPrimitives.ReadUInt32LittleEndian(f.AsSpan(7)), BinaryPrimitives.ReadUInt32LittleEndian(f.AsSpan(0xc))))) DrawFlag(f);
            }
        var flags1 = Battle.PoolEffects(1, 0x1d, 0x1e);
        if (flags1 != null)
            for (int i = 0; i < flags1.Count; i++)
            {
                var f = flags1[i];
                if (InCull(new Vector2(BinaryPrimitives.ReadUInt32LittleEndian(f.AsSpan(7)), BinaryPrimitives.ReadUInt32LittleEndian(f.AsSpan(0xc))))) DrawFlag(f);
            }

        if (_ui.Visible)
        {
            var producer = Selection.Count == 1 && Battle.Find(Selection.Single()) is { } barracks && Skirmish.IsBarracks(barracks) && barracks.Team == 0
                ? barracks : Selection.Contains(Battle.PlayerCastle.Id) ? Battle.PlayerCastle : null;
            if (!PlacingBuilding && producer is { Alive: true })
            {
                var template = producer == Battle.PlayerCastle ? Battle.RecruitmentTemplate ?? Battle.WorkerTemplate : Battle.MilitiaTemplate;
                var exit = Battle.RecruitExit(producer, template);
                var point = new Vector2(exit.X, exit.Y); var color = new Color(producer == Battle.PlayerCastle ? Battle.RecruitmentBlocked ? "ef8272" : "e7cd82" : Battle.BarracksRecruitmentBlocked(producer) ? "ef8272" : "e7cd82");
                DrawArc(point, 10, 0, Mathf.Tau, 24, color, 2);
                DrawString(ThemeDB.FallbackFont, point + new Vector2(-22, 22), "Выход", HorizontalAlignment.Left, -1, 12, color);
            }
            if (!PlacingBuilding && Selection.Any(id => Battle.Find(id)?.Worker == true))
            {
                var point = GetGlobalMousePosition(); var cell = new Vector2I((int)MathF.Floor(point.X / 32), (int)MathF.Floor(point.Y / 32));
                if (Battle.Fellable(cell))
                {
                    DrawRect(new Rect2((Vector2)(cell * 32), Vector2.One * 32), new Color("a0dfa0"), false, 2);
                    DrawString(ThemeDB.FallbackFont, (Vector2)(cell * 32) - new Vector2(0, 4), Battle.Bush(cell) ? "Кусты · ПКМ — расчистить" : "Лес · ПКМ — рубить", HorizontalAlignment.Left, -1, 12, new Color("d9e8b5"));
                }
            }
        }
        if (PlacingBridge) DrawPlacingBridgeOverlay();
        if (PlacingBuilding) DrawPlacingBuildingOverlay();
        if (!RuinsUnder) DrawRuinsCulled(cMinX, cMinY, cMaxX, cMaxY);

        foreach (var r in Battle.DeathPictures)
        {
            if ((Battle.Fx.Types.Of(r[1], r[0]).Mode & 4) == 0 && !(r[0] == 1 && r[1] is 1 or 2)) continue;
            if (!InCull(new Vector2(BinaryPrimitives.ReadUInt32LittleEndian(r.AsSpan(7)), BinaryPrimitives.ReadUInt32LittleEndian(r.AsSpan(0xc))))) continue;
            DrawDeathPicture(r);
        }

        // Missiles & effects (culled, shifting only when drift != Zero)
        foreach (var arrow in Battle.Arrows)
        {
            var at = new Vector2(BinaryPrimitives.ReadUInt32LittleEndian(arrow.AsSpan(7)), BinaryPrimitives.ReadUInt32LittleEndian(arrow.AsSpan(0xc)) - BinaryPrimitives.ReadUInt16LittleEndian(arrow.AsSpan(0x10)) / 256f);
            if (!InCull(at)) continue;
            Vector2 sh = driftFn != null ? driftFn(arrow) : Vector2.Zero;
            if (sh != Vector2.Zero) DrawSetTransform(sh);
            var velocity = new Vector2(BinaryPrimitives.ReadInt32LittleEndian(arrow.AsSpan(0x18)), BinaryPrimitives.ReadInt32LittleEndian(arrow.AsSpan(0x1c))).Normalized();
            if (!DrawEffectSprite(2, arrow)) DrawLine(at - velocity * 9 - new Vector2(0, 16), at - new Vector2(0, 16), new Color("e8dcc0"), 2);
            if (sh != Vector2.Zero) DrawSetTransform(Vector2.Zero);
        }
        DrawStonesCulled(Battle.Stones, cMinX, cMinY, cMaxX, cMaxY, driftFn);
        DrawStonesCulled(Battle.Dust, cMinX, cMinY, cMaxX, cMaxY, driftFn);
        foreach (var fragment in Battle.Fragments)
        {
            if (!InCull(new Vector2(BinaryPrimitives.ReadUInt32LittleEndian(fragment.AsSpan(7)), BinaryPrimitives.ReadUInt32LittleEndian(fragment.AsSpan(0xc))))) continue;
            Vector2 sh = driftFn != null ? driftFn(fragment) : Vector2.Zero;
            if (sh != Vector2.Zero) DrawSetTransform(sh);
            DrawEffectSprite(9, fragment);
            if (sh != Vector2.Zero) DrawSetTransform(Vector2.Zero);
        }
        foreach (var rock in Battle.Rocks)
        {
            if (!InCull(new Vector2(BinaryPrimitives.ReadUInt32LittleEndian(rock.AsSpan(7)), BinaryPrimitives.ReadUInt32LittleEndian(rock.AsSpan(0xc))))) continue;
            if (_frames.TryGetValue(("ARMY__00.EFF", 0x18, BinaryPrimitives.ReadUInt16LittleEndian(rock.AsSpan(3))), out var rockFrame))
            {
                Vector2 sh = driftFn != null ? driftFn(rock) : Vector2.Zero;
                DrawFrame(rockFrame, OriginalEffectAnchor(rock, 16, 16) + sh);
            }
        }
        foreach (var remains in Battle.Stones)
        {
            if (remains[0] != 7 || remains[1] != 3) continue;
            if (!InCull(new Vector2(BinaryPrimitives.ReadUInt32LittleEndian(remains.AsSpan(7)), BinaryPrimitives.ReadUInt32LittleEndian(remains.AsSpan(0xc))))) continue;
            if (_frames.TryGetValue(("ARMY__03.EFF", 7, BinaryPrimitives.ReadUInt16LittleEndian(remains.AsSpan(3))), out var remainsFrame))
                DrawFrame(remainsFrame, OriginalEffectAnchor(remains, 32, 32));
        }
        var dragonFxs = Battle.PoolEffects(3, 0x10, 0x11, 0x12, 0x13);
        if (dragonFxs != null)
            for (int i = 0; i < dragonFxs.Count; i++)
            {
                var d = dragonFxs[i];
                if (!InCull(new Vector2(BinaryPrimitives.ReadUInt32LittleEndian(d.AsSpan(7)), BinaryPrimitives.ReadUInt32LittleEndian(d.AsSpan(0xc))))) continue;
                if (_frames.TryGetValue(("ARMY__03.EFF", d[0], BinaryPrimitives.ReadUInt16LittleEndian(d.AsSpan(3))), out var dragonFrame))
                    DrawFrame(dragonFrame, OriginalEffectAnchor(d, dragonFrame.Width, dragonFrame.Height));
            }
        var lightnings = Battle.PoolEffects(0, 0x1e, 0x1f, 0x20);
        if (lightnings != null)
            for (int i = 0; i < lightnings.Count; i++)
            {
                var l = lightnings[i];
                if (InCull(new Vector2(BinaryPrimitives.ReadUInt32LittleEndian(l.AsSpan(7)), BinaryPrimitives.ReadUInt32LittleEndian(l.AsSpan(0xc))))) DrawEffectSprite(l[0], l);
            }
        foreach (var flash in Battle.MageFlashes)
        {
            if (!InCull(new Vector2(BinaryPrimitives.ReadUInt32LittleEndian(flash.AsSpan(7)), BinaryPrimitives.ReadUInt32LittleEndian(flash.AsSpan(0xc))))) continue;
            if (_frames.TryGetValue(("ARMY__03.EFF", 0, BinaryPrimitives.ReadUInt16LittleEndian(flash.AsSpan(3))), out var flashFrame))
                DrawFrame(flashFrame, OriginalEffectAnchor(flash, 72, 72));
        }
        if (_ui.Visible)
        {
            foreach (var effect in Battle.Effects)
            {
                DrawLine(effect.From - new Vector2(0, 16), effect.To - new Vector2(0, 16), new Color(effect.Team == 0 ? "f0d88a" : "f57862"), 2);
                DrawCircle(effect.To - new Vector2(0, 16), 6, new Color(1, .6f, .2f, .5f));
            }
            foreach (uint id in Selection)
            {
                var actor = Battle.Find(id); if (actor == null) continue;
                var point = actor.Position;
                foreach (var cell in actor.Route)
                { var next = new Vector2(cell.X * 32 + 16, cell.Y * 32 + 16); DrawLine(point, next, new Color(.4f, 1, .7f, .45f), 1); point = next; }
            }
        }
    }

    private void DrawStonesCulled(IEnumerable<byte[]> list, float cMinX, float cMinY, float cMaxX, float cMaxY, Func<object, Vector2>? driftFn)
    {
        foreach (var stone in list)
        {
            if (Battle.IsPoolDrawn(stone) || (stone[0] == Skirmish.ArrowType && stone[1] == 0) || stone[0] == Skirmish.RockType || stone[1] == 3) continue;
            var at = new Vector2(BinaryPrimitives.ReadUInt32LittleEndian(stone.AsSpan(7)), BinaryPrimitives.ReadUInt32LittleEndian(stone.AsSpan(0xc)) - BinaryPrimitives.ReadUInt16LittleEndian(stone.AsSpan(0x10)) / 256f);
            if (at.X < cMinX || at.X > cMaxX || at.Y < cMinY || at.Y > cMaxY) continue;
            Vector2 sh = driftFn != null ? driftFn(stone) : Vector2.Zero;
            if (sh != Vector2.Zero) DrawSetTransform(sh);
            if (stone[0] is 8 or 0x0a or 0x0b or 0x0c or 0x0d or 0x0e or 0x11 or 0x12 or 0x1d && DrawEffectSprite(stone[0], stone)) { }
            else if (stone[0] is 0x13 or 0x14 or 0x15 && DrawEffectSprite(stone[0], stone)) { }
            else if (stone[0] == OriginalCatapultRules.Stone) DrawCircle(at - new Vector2(0, 16), 4, new Color("8a8178"));
            else if (stone[0] == OriginalCatapultRules.Bolt) DrawCircle(at - new Vector2(0, 16), 3, new Color("c9b38a"));
            else if (stone[0] == OriginalCatapultRules.BigExplosion) DrawCircle(at - new Vector2(0, 16), 10 + (0x12 - stone[0x17]), new Color(1f, .6f, .25f, stone[0x17] / 30f));
            else if (stone[0] == OriginalFireRules.Shot) DrawCircle(at - new Vector2(0, 16), 3, new Color("ff9a2e"));
            else if (stone[0] == OriginalFireRules.Trail) DrawCircle(at - new Vector2(0, 16), 3, new Color(.5f, .5f, .5f, stone[0x17] / 22f));
            else if (stone[0] is OriginalBurnRules.Small or OriginalBurnRules.Medium or OriginalBurnRules.Large)
                DrawCircle(at - new Vector2(0, 12), 5 + 4 * (stone[0] - OriginalBurnRules.Small), new Color(1f, .45f, .1f, .75f));
            else if (stone[0] == OriginalBurnRules.Embers) DrawCircle(at - new Vector2(0, 16), 2, new Color("ffcf5a"));
            else if (stone[0] == OriginalBurnRules.Column) DrawCircle(at - new Vector2(0, 20), 7, new Color(.35f, .35f, .35f, stone[0x17] / 28f));
            else if (SmokeCircle(stone) is { } smoke) DrawCircle(at - new Vector2(0, 16), smoke.Radius, smoke.Color);
            if (sh != Vector2.Zero) DrawSetTransform(Vector2.Zero);
        }
    }

    private void DrawRuinsCulled(float cMinX, float cMinY, float cMaxX, float cMaxY)
    {
        var ruins = Battle.Ruins;
        for (int i = 0; i < ruins.Count; i++)
        {
            var (template, finalFrame, at, owner, left) = ruins[i];
            if (at.X < cMinX || at.X > cMaxX || at.Y < cMinY || at.Y > cMaxY) continue;
            var (a4, b4, baseFrame, line) = Battle.Templates02(template);
            int stride = 2 * a4 + b4, shape = line && stride > 0 ? Math.Max(0, (finalFrame - baseFrame) / stride) : 0;
            int blockStart = baseFrame + shape * stride + a4 + b4 - 1, blockEnd = baseFrame + shape * stride + 2 * a4 + b4 - 1;
            int from = finalFrame >= blockStart && finalFrame <= blockEnd ? finalFrame : blockStart;
            float progress = 1f - left / (float)Skirmish.CollapseTicks;
            ushort frameNumber = (ushort)Math.Clamp(from + (int)MathF.Round((blockEnd - from) * progress), blockStart, blockEnd);
            if (!_frames.TryGetValue(("ARMY__02.DAT", template, frameNumber), out var ruin) && !_frames.TryGetValue(("ARMY__02.DAT", template, finalFrame), out ruin)) continue;
            DrawFrame(ruin, at - new Vector2(ruin.Width >> 1, ruin.Height >> 1), owner);
        }
        foreach (var ruin in Battle.PoolRuins)
        {
            var at = new Vector2(BinaryPrimitives.ReadUInt32LittleEndian(ruin.AsSpan(7)), BinaryPrimitives.ReadUInt32LittleEndian(ruin.AsSpan(0xc)));
            if (at.X < cMinX || at.X > cMaxX || at.Y < cMinY || at.Y > cMaxY) continue;
            bool hidden = false;
            for (int j = 0; j < ruins.Count; j++) if (ruins[j].Point.DistanceSquaredTo(at) < 4) { hidden = true; break; }
            if (hidden) continue;
            string file = ruin[1] == 1 ? "ARMY__01.DAT" : "ARMY__02.DAT";
            if (!FrameOfArmy(file, BinaryPrimitives.ReadUInt16LittleEndian(ruin.AsSpan(3)), out var frame)) continue;
            DrawFrame(frame, OriginalEffectAnchor(ruin, frame.Width, frame.Height), ruin[2]);
        }
    }

    private void DrawPlacingBridgeOverlay()
    {
        var mouse = GetGlobalMousePosition(); var at = new Vector2I((int)MathF.Floor(mouse.X / 32), (int)MathF.Floor(mouse.Y / 32));
        var line = Battle.BridgeCells(_bridgeStart ?? at, at);
        bool affordable = !Battle.Paused && Battle.CanAffordBridge(line.Count);
        var c = affordable ? new Color(40 / 255f, 28 / 255f, 223 / 255f) : new Color(200 / 255f, 30 / 255f, 30 / 255f);
        var segment = Battle.LineTemplate.Construction; var halfFoot = new Vector2I(segment.FootprintWidth / 2, segment.FootprintHeight / 2);
        foreach (var cell in line)
        {
            var cc = Battle.Inside(cell) && Explored(cell) && Battle.BridgeCellFree(cell) ? c : new Color(200 / 255f, 30 / 255f, 30 / 255f);
            var r = new Rect2((Vector2)((cell - halfFoot) * 32), new Vector2(segment.FootprintWidth * 32, segment.FootprintHeight * 32)); DrawRect(r, new Color(cc, .25f)); DrawRect(r.Grow(-1), cc, false, 1);
        }
        if (_bridgeStart != null) DrawString(ThemeDB.FallbackFont, (Vector2)((line[^1] - halfFoot) * 32) + new Vector2(0, -5), $"Секций: {line.Count}", HorizontalAlignment.Left, -1, 12, c.Lightened(.5f));
    }

    private void DrawPlacingBuildingOverlay()
    {
        var point = GetGlobalMousePosition(); var cell = new Vector2I((int)MathF.Floor(point.X / 32), (int)MathF.Floor(point.Y / 32));
        var parameters = (PlacingTemplate ?? Battle.MillTemplate).Construction;
        var rect = new Rect2((Vector2)((cell - new Vector2I(parameters.FootprintWidth / 2, parameters.FootprintHeight / 2)) * 32), new Vector2(parameters.FootprintWidth * 32, parameters.FootprintHeight * 32));
        bool clear = PlacementClear(cell);
        if (_ui.Visible) { var color = clear ? new Color("8de5b8") : new Color("ef8272"); DrawRect(rect, new Color(color, .2f)); DrawRect(rect, color, false, 2); }
        else
        {
            var c = clear ? new Color(40 / 255f, 28 / 255f, 223 / 255f) : new Color(200 / 255f, 30 / 255f, 30 / 255f);
            var r = rect.Grow(-1);
            DrawRect(new Rect2(r.Position.X + 3, r.Position.Y, r.Size.X - 6, 1), c); DrawRect(new Rect2(r.Position.X + 3, r.End.Y - 1, r.Size.X - 6, 1), c);
            DrawRect(new Rect2(r.Position.X, r.Position.Y + 3, 1, r.Size.Y - 6), c); DrawRect(new Rect2(r.End.X - 1, r.Position.Y + 3, 1, r.Size.Y - 6), c);
            foreach (var (cx, cy, dx, dy) in new[] { (r.Position.X, r.Position.Y, 1, 1), (r.End.X - 1, r.Position.Y, -1, 1), (r.Position.X, r.End.Y - 1, 1, -1), (r.End.X - 1, r.End.Y - 1, -1, -1) })
            { DrawRect(new Rect2(cx + dx, cy + dy * 2, 1, 1), c); DrawRect(new Rect2(cx + dx * 2, cy + dy, 1, 1), c); }
        }
        if (PlacingMine && cell.X >= 0 && cell.Y >= 0 && cell.X < Battle.Map.Width && cell.Y < Battle.Map.Height)
        {
            var deposit = Battle.MineDepositAt(cell);
            DrawString(ThemeDB.FallbackFont, rect.Position - new Vector2(0, 5), $"Руда: {deposit.Count} клеток · тип {deposit.Type}",
                HorizontalAlignment.Left, -1, 12, deposit.Count > 0 ? new Color("e7cd82") : new Color("ef8272"));
        }
        var entry = Battle.MillEntry(cell);
        if (PlacingMill && entry.Valid)
        {
            var pointOfEntry = new Vector2(entry.X, entry.Y);
            DrawLine(rect.GetCenter(), pointOfEntry, new Color("e7cd82"), 2);
            DrawCircle(pointOfEntry, 6, new Color("e7cd82"));
            DrawString(ThemeDB.FallbackFont, pointOfEntry + new Vector2(-24, -10), "Приём груза", HorizontalAlignment.Left, -1, 12, new Color("e7cd82"));
        }
    }
}
