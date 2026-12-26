using System.Buffers.Binary;
using Godot;
namespace Northwind;

/// <summary>The edge of the map (docs/campaign-transition.md): a unit of the player that comes to rest in a cell of the border (92F1..9342 inside the unit machine 9210) goes over to the neighbouring place of the
/// campaign (10799 → 103EC). It is true of every unit, not only of the leader: the troops sent ahead wait in the record (place, 0x22) of the file of the campaign, and 10802 puts them on that map when the leader comes there.</summary>
public sealed partial class Skirmish
{
    /// <summary>[1972] for the unit machine: the player's units look at the border only in the campaign (a test skirmish has no neighbouring places).</summary>
    private byte BorderOwner => CampaignPlace != null && HasPlayer ? (byte)Rules.PlayerSlot : (byte)0xff;
    /// <summary>The leader has come to rest on the border and the neighbouring place exists. ADAPTER: 103EC sends him inside the update and the loop then leaves the map ([1EC6] = 1); the port ends the update first,
    /// <see cref="Advance"/> runs no further one, and the scene sends him (<see cref="Depart"/>, an order of the journal).</summary>
    public bool LeaderExit { get; private set; }
    public bool TakeLeaderExit() { bool exit = LeaderExit; LeaderExit = false; return exit; }

    /// <summary>D12C: the terrain class of the cell under the unit; 1 forbids the exit.</summary>
    private byte BorderClass(SkirmishActor actor) => Inside(actor.Cell) ? (byte)(TerrainByte(actor.Cell) & 7) : (byte)1;
    /// <summary>10799: the unit goes to the neighbouring place; true (ZF = 1) = it has left this map. 103EC refuses a place outside the grid and a full record 0x22.</summary>
    private bool CrossBorder(SkirmishActor actor)
    {
        if (CampaignPlace is not { } here) return false;
        int direction = OriginalCampaignExit.Direction(actor.Cell.X, actor.Cell.Y, Map.Width, Map.Height); if (direction < 0) return false;
        var to = OriginalCampaignExit.Arrival(direction, here.X, here.Y, BinaryPrimitives.ReadUInt32LittleEndian(actor.Record.AsSpan(4)), BinaryPrimitives.ReadUInt32LittleEndian(actor.Record.AsSpan(8)));
        if (actor.Hero) { LeaderExit |= CampaignEpisode.Load().MapAt(to.PlaceX, to.PlaceY) != 0; return false; }
        if (CampaignFile == null) return false;
        var dos = new FileSaveDos(CampaignFile);
        try { if (SendRecord(actor.Record, (byte)to.PlaceX, (byte)to.PlaceY, to.X, to.Y, dos, actor) == null) return false; } finally { dos.Close(); }
        LeaveWorld(actor); Log($"{actor.Source.TemplateName}: ушёл на соседнюю карту и ждёт там предводителя."); return true;
    }
    /// <summary>10771..10789 on the side of the port: the cells of the object are free, its record is dead; the next object pass takes it out of the chain (<see cref="DetachDeparted"/>).</summary>
    private void LeaveWorld(SkirmishActor actor)
    {
        Occupancy.ClearReference(actor.Id); actor.Route.Clear();
        actor.Record[0x19] = 0; actor.Stepping = false; actor.Dying = false; actor.Removed = true; actor.Target = 0; actor.Goal = actor.ResumeGoal = null;
        if (Rules.OldHandOver) { _departed.Add(actor); return; }
        LeaveRecord(actor, actor.Record); actor.PoolRecord = PoolDetached;   // 1077D..10789: the same bits as D298..D2A4, the record counts itself out (A5A9)
    }

    /// <summary>The record of the port with the development tree of the player on the map he has left. ADAPTER of the storage: the original reads it from the army tables of the record (place left, 0x11).</summary>
    private const uint TypeTree = 0x7003;
    /// <summary>The leader leaves: his tree goes into the file of the campaign, for 10A1E..10AD0 on the next map.</summary>
    public void WriteTree(ISaveDos dos)
    {
        var tree = TreeOf(Rules.PlayerSlot); if (tree.Length == 0) return;
        var ds = new byte[0x8000]; var box = new OriginalSaveContainer(ds, dos); box.FindOrCreate(TypeTree);
        const uint At = 0x3000; BinaryPrimitives.WriteInt32LittleEndian(ds.AsSpan((int)At), tree.Length); tree.CopyTo(ds, (int)At + 4); box.Write((uint)tree.Length + 4, At); box.Finish();
    }
    /// <summary>10A1E..10AD0: after the arrival of the leader the tree of the player [1972] is that of the map he has left: what he has researched stays with him. Nothing without a record (a save of an older version).</summary>
    private void TakeTree(ISaveDos dos)
    {
        var tree = TreeOf(Rules.PlayerSlot); if (tree.Length == 0) return;
        var ds = new byte[0x8000]; var box = new OriginalSaveContainer(ds, dos); box.Find(TypeTree); if (box.Cf) return;
        const uint At = 0x3000; box.Read((uint)tree.Length + 4, At); box.Finish();
        if (BinaryPrimitives.ReadInt32LittleEndian(ds.AsSpan((int)At)) == tree.Length) ds.AsSpan((int)At + 4, tree.Length).CopyTo(tree);
    }
}
