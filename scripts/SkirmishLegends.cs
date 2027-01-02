using Godot;
using System.Buffers.Binary;
using System.Text.Json;
namespace Northwind;

// C167: identities and once-only creation, journaled by the campaign overlay.
// The port leaves it off; territorial turns use the native brain.
public sealed class LocalLegend
{
    public string Key = "", Name = "", Story = "", File = "";
    public int Template;
    public Rect2I Square;
    public Vector2I Home;
    public SkirmishActor? Actor;
    [ImageDefault] public bool WasHit;
    [ImageDefault] public long LastHitTick;
    [ImageDefault] public uint LastAttacker;
    [ImageDefault] public bool Returning, HealOnReturn;
    /// <summary>What it lost since its last turn: the leader's healing (<see cref="Skirmish.LegendHeal"/>) takes from it.</summary>
    [ImageDefault] public int Wound;
    /// <summary>Its fall has been told (<see cref="Skirmish.LegendFell"/>).</summary>
    [ImageDefault] public bool Fallen;
    /// <summary>01.01.2027 («Жизнь легенд»): when it fell (<see cref="Skirmish.LegendRiseSeconds"/> later it rises), when it walks next, how often it rose and walked, and the last spoils it gave.</summary>
    [ImageDefault] public long FellTick, NextWander, WalkEnds;
    [ImageDefault] public int Rises, Wanders, SpoilsMetal, SpoilsWood, SpoilsGold;
    [ImageDefault] public int SpoilsOwner;
}

public sealed partial class SkirmishActor
{
    [field: ImageDefault] public string? LegendName { get; internal set; }
}

public sealed partial class Skirmish
{
    // Slot 5 is empty in the actual map-1 SCN, outside the three selectable heroes,
    // Ilya(3), Teymur(4), Rufin(6) and fauna(7). Refuse to borrow an occupied slot.
    public const byte LegendOwner = 5;
    [field: ImageDefault] public bool Legends { get; private set; }
    [ImageDefault] private List<LocalLegend>? _legends;
    [ImageDefault] private int _legendMaximum, _legendAttack;
    public IReadOnlyList<LocalLegend> LocalLegends => _legends is { } sites ? sites : Array.Empty<LocalLegend>();
    public int LegendAttack => _legendAttack;

    public void TakeLegends()
    {
        if (Legends) return;
        if (Map.MapNumber != 1) { LogOrder("Legends", null); Legends = true; return; }
        using var document = GameData.Read<JsonDocument>("res://data/remake_legends.json");
        TakeLegendsFrom(document.RootElement);
    }
    // Validate the entire plan before the journal or any live state changes.
    internal void TakeLegendsFrom(JsonElement root)
    {
        if (Legends) return;
        if (Map.MapNumber != 1 || root.GetProperty("map").GetInt32() != Map.MapNumber)
            throw new InvalidOperationException("C167: this legend plan belongs to map 1");
        if (LegendOwner >= Diplomacy.Count || LegendOwner == Rules.PlayerSlot
            || Actors.Any(a => a.Record[3] == LegendOwner) || ObjectPool.Length(LegendOwner) != 1)
            throw new InvalidOperationException("C167: the map-1 neutral chain is occupied");
        var baseline = root.GetProperty("baseline");
        var (maximum, attack, armour) = LegendStrength(baseline);   // 31.12: the leader at the top of his experience
        var sites = new List<LocalLegend>();
        foreach (var row in root.GetProperty("legends").EnumerateArray())
        {
            var box = row.GetProperty("square"); var home = row.GetProperty("home");
            var site = new LocalLegend { Key = row.GetProperty("id").GetString()!, Name = row.GetProperty("name").GetString()!,
                Story = row.GetProperty("story").GetString()!, File = row.GetProperty("file").GetString()!, Template = row.GetProperty("template").GetInt32(),
                Square = new Rect2I(box[0].GetInt32(), box[1].GetInt32(), box[2].GetInt32(), box[2].GetInt32()), Home = new(home[0].GetInt32(), home[1].GetInt32()) };
            var parameters = Convert.FromHexString(_templates.Armies[site.File].Templates[site.Template].RawRecordHex);
            if (!_armyFiles.Contains(site.File) || parameters[3] != 1 || parameters[4] != 1
                || (BinaryPrimitives.ReadUInt32LittleEndian(parameters.AsSpan(0x40)) & 8) != 0
                || string.IsNullOrWhiteSpace(site.Key) || string.IsNullOrWhiteSpace(site.Name)
                || site.Square.Size.X <= 0 || site.Square.Position.X < 0 || site.Square.Position.Y < 0
                || site.Square.End.X > Map.Width || site.Square.End.Y > Map.Height || !site.Square.HasPoint(site.Home)
                || sites.Any(other => other.Key == site.Key || other.Square.Intersects(site.Square)))
                throw new InvalidDataException("C167: invalid or overlapping legend site");
            sites.Add(site);
        }
        if (sites.Count == 0) throw new InvalidDataException("C167: no legend sites");
        LogOrder("Legends", null); _legendMaximum = maximum; _legendAttack = attack; _legendArmour = armour; _legendHero = true; _legends = sites; Legends = true; BindLegendSources();
        PlaceLegends();
    }
    // A758's failed allocation has no script call. Allocate first, then initialize a successful
    // actor, so a pending birth never spends initialization RNG or a runtime reference on failure.
    private SkirmishActor? NewLegendActor(LocalLegend site, Vector2I cell)
    {
        var template = _templates.Armies[site.File].Templates[site.Template]; var parameters = Convert.FromHexString(template.RawRecordHex);
        byte army = checked((byte)_armyFiles.IndexOf(site.File));
        uint x = OriginalWorkerDelivery.BuildingAnchor((byte)cell.X, parameters[3]), y = OriginalWorkerDelivery.BuildingAnchor((byte)cell.Y, parameters[4]);
        int pool = ObjectPool.Place(LegendOwner, army, (byte)site.Template, x, y, 1, template.InitialCondition, template.InitialFrame);
        if (pool < 0) return null;
        var raw = new byte[template.RuntimeRecordBytes];
        OriginalObjectAllocator.Fill(raw, army, LegendOwner, (byte)site.Template, 1, x, y, template.InitialCondition, template.InitialFrame);
        BinaryPrimitives.WriteUInt16LittleEndian(raw.AsSpan(0x17), 0); BinaryPrimitives.WriteUInt32LittleEndian(raw.AsSpan(0x10), (uint)raw.Length);
        InitializeSoldier(raw, parameters);
        return new SkirmishActor { Source = new ObjectRecord { RuntimeReference = _nextEconomyId++, TemplateName = template.Name,
            TemplateFile = site.File, TemplateIndex = site.Template, RecordBytes = raw.Length, RawX = x, RawY = y, RawLayer = 1 },
            Template = template, Parameters = parameters, Record = raw, Rules = SpecOf(site.File, template, parameters), Team = FoundedTeam + LegendOwner, PoolRecord = pool };
    }
    private void PlaceLegends()
    {
        if (!Legends || _legends == null) return;
        foreach (var site in _legends)
        {
            // Retain the actor after death/removal: null means never created, not dead.
            if (site.Actor != null) continue;
            var parameters = Convert.FromHexString(_templates.Armies[site.File].Templates[site.Template].RawRecordHex);
            var cells = new List<Vector2I>();
            for (int y = site.Square.Position.Y; y < site.Square.End.Y; y++)
                for (int x = site.Square.Position.X; x < site.Square.End.X; x++) cells.Add(new(x, y));
            foreach (var cell in cells.OrderBy(c => Apart(c, site.Home)).ThenBy(c => c.Y).ThenBy(c => c.X))
            {
                uint x = OriginalWorkerDelivery.BuildingAnchor((byte)cell.X, parameters[3]), y = OriginalWorkerDelivery.BuildingAnchor((byte)cell.Y, parameters[4]);
                if (OriginalCreationPlacement.Probe((byte)Map.Width, (byte)Map.Height, Map.Cells, _properties, Occupancy.Cells, 1, parameters, x, y,
                    r => { var obj = ResolveMovementObject(r); return (obj.Record, obj.Template); }).Status != BuilderProbe.Clear) continue;
                var actor = NewLegendActor(site, cell);
                if (actor == null) break;
                actor.LegendName = site.Name; ExtendVitals(actor, _legendMaximum); if (_legendHero) MakeHeroLike(actor); Face(actor, 0);
                actor.Route.Attach(_routes, actor.Record); Actors.Add(actor); _chainChanged = true; site.Actor = actor;
                ObjectPool.Store(actor.PoolRecord, actor.Record, actor.Record[0], (byte)site.Template);
                Occupancy.WriteFootprint(parameters[3], parameters[4], 1, (uint)actor.Position.X, (uint)actor.Position.Y, actor.Id);
                break;
            }
        }
    }

}
