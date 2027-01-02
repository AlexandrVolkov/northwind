using System.Buffers.Binary;
using Godot;
namespace Northwind;

/// <summary>The moving of a building (NOT the original's, asked for by the user, 28.12; the port never orders it): for half of its price a finished building stands at once on another place. Its level, health, queue and lessons go with it.
/// The castle, the gates, the fences and the bridges stay where they are.</summary>
public sealed partial class Skirmish
{
    public static bool Movable(SkirmishActor a) => Gradable(a) && a.Index02 != CastleIndex;
    public bool CanMove(SkirmishActor a) => Movable(a) && a is { Team: 0, Standing: true, Ruined: false, Demolished: false, ConstructionRemaining: <= 0 } && PlayerCastle.Alive;
    public ResourceQuad MovePrice(SkirmishActor a) { var p = PriceOf(a); return new((p.First + 1) / 2, (p.Second + 1) / 2, (p.Third + 1) / 2, 0); }
    /// <summary>The rules of a new building; its own cells are free for it, and its own circle does not carry the border.</summary>
    public bool MoveFits(SkirmishActor a, Vector2I cell)
    {
        if (!Inside(cell) || !CanMove(a) || cell == a.Cell || NearCastleOnly(a.Template) && !InReach((Vector2)cell * 32 + Vector2.One * 16, a)) return false;
        int w = a.Template.Construction.FootprintWidth, h = a.Template.Construction.FootprintHeight; var first = cell - new Vector2I(w / 2, h / 2);
        for (int k = 0; k < w * h; k++) if (!BuildCellFree(a.Template, first + new Vector2I(k % w, k / w), a.Id)) return false;
        return !IsMine(a) || MineDepositAt(cell).Count > 0;
    }
    public SkirmishActor? MoveBuilding(SkirmishActor house, Vector2I cell)
    {
        LogOrder("MoveBuilding", [house.Id], cell.X, cell.Y);
        if (Paused || Outcome != "" || !MoveFits(house, cell)) return null;
        var price = MovePrice(house); if (!CanAfford(price)) { Log(MissingResources(price)); return null; }
        var have = Resources; var left = new ResourceQuad(have.First - price.First, have.Second - price.Second, have.Third - price.Third, have.Fourth); Book(LedgerKind.Build, house.Record[3], have, left); SetResources(left);
        Occupancy.ClearReference(house.Id); var was = house.Position;
        BinaryPrimitives.WriteUInt32LittleEndian(house.Record.AsSpan(4), OriginalWorkerDelivery.BuildingAnchor((byte)cell.X, house.Parameters[3])); BinaryPrimitives.WriteUInt32LittleEndian(house.Record.AsSpan(8), OriginalWorkerDelivery.BuildingAnchor((byte)cell.Y, house.Parameters[4]));
        Occupancy.WriteFootprint(house.Parameters[3], house.Parameters[4], house.Record[0x0d], (uint)house.Position.X, (uint)house.Position.Y, house.Id);
        Fx.MoveMarks(EffectParent(house), (int)(house.Position.X - was.X), (int)(house.Position.Y - was.Y));   // 01.01.2027: its flag goes with it
        if (IsMine(house))
        {   // the ore is that of the new place, as for a new mine
            var ore = OriginalMineRules.Initialize(Map.Cells, Map.Width, Map.Height, (uint)house.Position.X, (uint)house.Position.Y);
            house.Record[0x23] = ore.Type; BinaryPrimitives.WriteUInt32LittleEndian(house.Record.AsSpan(0x24), ore.Remaining * OreShare);
        }
        Reveal(house); Log($"{house.Title}: на новом месте."); return house;
    }
}
