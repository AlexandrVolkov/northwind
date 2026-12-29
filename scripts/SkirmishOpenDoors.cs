using System.Buffers.Binary;
using Godot;
namespace Northwind;

/// <summary>NOT the original, never on in the port (docs/remake.md, a complaint of the user, 27.12: the AI had put a smithy before the sawmill and the men with the logs could not reach it): the settlements of the strong AI
/// (<see cref="SkirmishRules.AiLevel"/>) keep the ground before the doors of their buildings free, and pull down what already jams a door where the loads are taken.</summary>
public sealed partial class Skirmish
{
    /// <summary>An order of the journal and no rule of the battle, so that a mission begun before it gets it too.</summary>
    [field: ImageDefault] public bool OpenDoors { get; private set; }
    public void TakeOpenDoors() { if (OpenDoors) return; LogOrder("OpenDoors", null); OpenDoors = true; }
    private bool MindsDoors(int slot) => OpenDoors && Level > 0 && (slot != Rules.PlayerSlot || PlayerLed);

    /// <summary>Cells kept free on every side of a door, so that two men pass each other there; two at the sawmill, whose door is beside the wall where the logs come from all sides. More at the castle would take the
    /// places five cells from it, where the planner of the original puts half of its buildings.</summary>
    private static int DoorRoom(byte[] parameters) => (BinaryPrimitives.ReadUInt32LittleEndian(parameters.AsSpan(0x40)) & 0xf00) == 0x200 ? 2 : 1;
    private static bool TakesLoads(byte[] parameters) => (BinaryPrimitives.ReadUInt32LittleEndian(parameters.AsSpan(0x40)) & 0xf08) is 0x208 or 0x408 or 0x508;   // the sawmill, the mine, the castle
    private static Rect2I Ground(byte[] parameters, Vector2I cell) => new(cell.X - parameters[3] / 2, cell.Y - parameters[4] / 2, parameters[3], parameters[4]);
    /// <summary>The door of a building (DAT[53], DAT[54], where 8DB0 sends a man) with the room before it; null: it has none.</summary>
    private static Rect2I? DoorGround(byte[] parameters, Vector2I cell)
    {
        if (parameters[0x53] == 0 && parameters[0x54] == 0) return null;
        int x = cell.X * 32 + ((parameters[3] & 1) << 4) + (sbyte)parameters[0x53], y = cell.Y * 32 + ((parameters[4] & 1) << 4) + (sbyte)parameters[0x54], room = DoorRoom(parameters);
        return new Rect2I((x >> 5) - room, (y >> 5) - room, 2 * room + 1, 2 * room + 1);
    }
    /// <summary>What stands on the ground and is walked round: no bridge and no trap, which lie in the plane 0.</summary>
    private static bool StandsInTheWay(byte[] parameters) => (parameters[0x77] & 3) != 0;
    private bool LeavesDoors(byte[] parameters, int slot, Vector2I cell)
    {
        if (!MindsDoors(slot) || !StandsInTheWay(parameters)) return true;
        // The places of the ore are few, and wood is wanted early: the mine asks for one cell less before every door, the sawmill before its own.
        uint kind = BinaryPrimitives.ReadUInt32LittleEndian(parameters.AsSpan(0x40)) & 0xf00; int others = kind == 0x400 ? -1 : 0, mine = kind is 0x200 or 0x400 ? -1 : 0;
        var ground = Ground(parameters, cell); var door = DoorGround(parameters, cell);
        foreach (var a in Actors)
        {
            if (!a.Alive || !a.Structure || !StandsInTheWay(a.Parameters)) continue;
            if (a.Record[3] == slot && DoorGround(a.Parameters, a.Cell) is { } other && other.Grow(others).Intersects(ground)) return false;
            if (door is { } own && own.Grow(mine).Intersects(Ground(a.Parameters, a.Cell))) return false;
        }
        return true;
    }
    /// <summary>NOT the original (docs/remake.md, asked for by the user, 28.12: the settlements stood so close that their own troops and workers got stuck): two free cells between the buildings of the strong AI, one beside a
    /// mine or a tower. Fences and walls may stand closer. An order of the journal, so it works in the maps begun before it.</summary>
    [field: ImageDefault] public bool WideSites { get; private set; }
    public void TakeWideSites() { if (WideSites || Level == 0) return; LogOrder("WideSites", null); WideSites = true; }
    private static bool Line(byte[] parameters) => (BinaryPrimitives.ReadUInt32LittleEndian(parameters.AsSpan(0x40)) & 0x80) != 0;
    /// <summary>Two cells, and one beside a mine, a tower and the houses of the troops (barracks, stable, factory): the planner of the original finds no other place for those.</summary>
    private static int Room(byte[] parameters) => (BinaryPrimitives.ReadUInt32LittleEndian(parameters.AsSpan(0x40)) & 0xf00) is 0 or 0x400 or 0x900 ? 1 : 2;
    private bool Roomy(byte[] parameters, int slot, Vector2I cell)
    {
        if (!WideSites || Level == 0 || slot == Rules.PlayerSlot && !PlayerLed || !StandsInTheWay(parameters) || Line(parameters)) return true;
        var ground = Ground(parameters, cell);
        foreach (var a in Actors)
        {
            if (!a.Alive || !a.Structure || !StandsInTheWay(a.Parameters) || Line(a.Parameters)) continue;
            if (ground.Grow(Math.Min(Room(parameters), Room(a.Parameters))).Intersects(Ground(a.Parameters, a.Cell))) return false;
        }
        return true;
    }
    /// <summary>One free cell on every side, as 22FE4 asks of the places the planner finds by itself.</summary>
    private bool WalkedRound(byte[] parameters, int slot, Vector2I cell)
    {
        if (!MindsDoors(slot)) return true; var ground = Ground(parameters, cell).Grow(1);
        return !Actors.Any(a => a.Alive && a.Structure && StandsInTheWay(a.Parameters) && ground.Intersects(Ground(a.Parameters, a.Cell)));
    }
    /// <summary>The place was good when the order was given and is not when the builder comes to it: nothing is built and nothing paid (AFDB would take the price of a refused place). A line pays for the segments the doors refuse.</summary>
    private bool GroundRefused(SkirmishActor builder, byte[] parameters)
    {
        Vector2I At(int offset) => new(BinaryPrimitives.ReadUInt16LittleEndian(builder.Record.AsSpan(offset)) >> 5, BinaryPrimitives.ReadUInt16LittleEndian(builder.Record.AsSpan(offset + 2)) >> 5);
        int slot = builder.Record[3]; bool line = (BinaryPrimitives.ReadUInt32LittleEndian(parameters.AsSpan(0x40)) & 0x80) != 0;
        return line ? LostSites.Count > 0 && (LostGroundAt(slot, At(0x29)) || LostGroundAt(slot, At(0x2d))) : MindsDoors(slot) && !LeavesDoors(parameters, slot, At(0x29)) || !Roomy(parameters, slot, At(0x29)) || LostSites.Count > 0 && LostGroundAt(slot, At(0x29));   // G185 S01: Roomy too, or the price goes and nothing is built
    }

    /// <summary>Looks of 128 updates (7 seconds) during which nobody before a crowded door has moved.</summary>
    private const int JamLooks = 6;
    /// <summary>Two men or more with loads stand before a door of the settlement and none of them moves, and its own buildings stand in the room before that door: the cheaper side goes, and is built again in a better place. The
    /// castle always stays, and a mine too, for the ore is under it.</summary>
    private void FreeDoors(int slot)
    {
        if (!MindsDoors(slot)) return;
        foreach (var house in Actors.Where(a => a.Alive && a.Structure && a.Record[3] == slot && a.ConstructionRemaining <= 0 && !a.Demolished && TakesLoads(a.Parameters)).ToList())
        {
            if (DoorGround(house.Parameters, house.Cell) is not { } room) continue;
            var near = room.Grow(1); uint queue = 17; int men = 0;
            foreach (var w in Actors) if (w is { Alive: true, Worker: true } && w.Record[3] == slot && w.Record[0x31] != 0 && near.HasPoint(w.Cell)) { men++; queue = unchecked(((queue * 31 + w.Id) * 31 + (uint)w.Position.X) * 31 + (uint)w.Position.Y); }
            bool walled = Actors.Any(a => a != house && a.Alive && a.Structure && StandsInTheWay(a.Parameters) && Ground(a.Parameters, a.Cell).HasPoint(room.GetCenter()));   // nobody can ever come in
            if (!walled && (men < 2 || queue != house.DoorQueue)) { house.DoorQueue = men < 2 ? 0 : queue; house.DoorLooks = 0; continue; }
            if (++house.DoorLooks < JamLooks && !walled) continue; house.DoorLooks = 0;
            var inTheWay = Actors.Where(a => a != house && a.Alive && a.Structure && a.Record[3] == slot && StandsInTheWay(a.Parameters) && room.Intersects(Ground(a.Parameters, a.Cell))).ToList();
            if (inTheWay.Count == 0) { LetOut(house, slot); continue; }
            if (inTheWay.Any(a => a.Demolished)) continue;
            bool castle = inTheWay.Any(a => a.Index02 == 2), mill = house.Index02 == SawmillIndex; if (castle && house.Index02 == 2) continue;
            var have = AiResources(slot); var price = PriceOf(house);
            bool cheaper = mill && Worth(house) <= inTheWay.Sum(Worth) && have.First >= price.First && have.Second >= price.Second && have.Third >= price.Third;
            if (castle || cheaper) PullDown(house); else foreach (var a in inTheWay) PullDown(a);
        }
    }
    /// <summary>Nothing stands in the way and the men hold each other up: the one who comes out of the door wants the cell of one who waits for it. He leaves by another side; when men with loads stand on all of them, one of these makes room
    /// first (the planner sends him to the door again).</summary>
    private void LetOut(SkirmishActor house, int slot)
    {
        var door = DoorGround(house.Parameters, house.Cell)!.Value.GetCenter();
        if (Actors.Find(w => w is { Alive: true, Worker: true } && w.Record[3] == slot && w.Record[0x31] == 0 && w.Cell == door) is not { } man) return;
        // Straight on over free cells, four at the most: the search of the way does not mind the men who stand in it.
        Vector2I? Aside(SkirmishActor w)
        {
            Vector2I? best = null; int most = 0;
            foreach (var d in StepDirections) { int k = 0; while (k < 4 && CanStand(w, w.Cell + d * (k + 1))) k++; if (k > most && Apart(w.Cell + d * k, door) >= 2) { most = k; best = w.Cell + d * k; } }
            return best;
        }
        if (Aside(man) is not { } spot)
        {
            var waiting = Actors.Where(w => w is { Alive: true, Worker: true } && w.Record[3] == slot && Apart(w.Cell, door) == 1).OrderBy(w => w.Id).Select(w => (Man: w, Spot: Aside(w))).FirstOrDefault(w => w.Spot != null);
            if (waiting.Spot is not { } away) return; (man, spot) = (waiting.Man, away);
        }
        if ((man.Record[0x24] & 7) >= 3) return;
        man.Route.Clear(); man.Stepping = false; man.Record[0x24] = man.Record[0x2d] = 0;   // the step that waits for the taken cell; from the phase 3 on he is on his way already
        OrderMove(man, spot, 0);
    }
    private long Worth(SkirmishActor a) { var p = PriceOf(a); long sum = (long)p.First + p.Second + p.Third; for (int k = 1; k <= a.Grade; k++) { var g = GradePrice(a, k); sum += (long)g.First + g.Second + g.Third; } return sum; }
}
