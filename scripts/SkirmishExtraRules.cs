using System.Buffers.Binary;
using Godot;
namespace Northwind;

/// <summary>Rules that are NOT the original's (asked for by the user, 26.12): every one of them is a switch of <see cref="SkirmishRules"/> that is off in the port (docs/remake.md, «Новые правила»).</summary>
public sealed partial class Skirmish
{
    // ---- the return of the leader (SkirmishRules.HeroReturns) ----
    /// <summary>The leader is away for this long, seconds.</summary>
    public const double HeroReturnSeconds = 30;
    /// <summary>World steps left until the fallen leader is back; 0: he is not awaited. World steps the question about a castle elsewhere may stay without an answer.</summary>
    [ImageDefault] private int _heroWait;
    [ImageDefault] private int _heroAsked;
    [ImageDefault] private bool _heroPromised;
    /// <summary>The leader has fallen and no castle of the player stands here: the scene looks for one on the maps he has left (<see cref="PromiseHeroHome"/>); without an answer the mission is lost.</summary>
    public bool HeroNeedsHome => _heroWait > 0 && !_heroPromised && HeroCastle() == null;
    /// <summary>The leader is back on his feet where he fell and has to be sent to the castle on another map; the journey (<see cref="Depart"/>) ends it.</summary>
    [field: ImageDefault] public bool HeroGoesHome { get; private set; }
    /// <summary>Seconds until the fallen leader is back, 0 when he is not awaited.</summary>
    public double HeroReturnsIn => _heroWait / (2 * Rules.TicksPerSecond);
    /// <summary>A standing castle of the player, the nearest one to the place where the leader fell.</summary>
    public SkirmishActor? HeroCastle() => Actors.Where(a => a is { Team: 0, Standing: true, ConstructionRemaining: <= 0 } && a.Source.TemplateName == "Замок").OrderBy(a => a.Position.DistanceSquaredTo(Hero.Position)).ThenBy(a => a.Id).FirstOrDefault();
    public void PromiseHeroHome() { LogOrder("HeroHome", null); if (HeroNeedsHome) _heroPromised = true; }

    /// <summary>In the place of 44C0 for a dead leader: true while he is awaited (no message 0Eh, no defeat).</summary>
    private bool AwaitHero()
    {
        if (!Rules.HeroReturns || _leaderTaken != null || _leaderGone) return false;   // _leaderGone: nobody has answered, the defeat of the original has begun
        if (_heroWait == 0)
        {
            _heroWait = (int)(HeroReturnSeconds * 2 * Rules.TicksPerSecond); _heroAsked = 0; _heroPromised = false; ViewRequest = Hero.Cell;
            Log("Предводитель пал и вернётся в ближайший замок.");
        }
        if (HeroNeedsHome) { if (++_heroAsked > 120) { _heroWait = 0; _heroAsked = 0; return false; } } else _heroAsked = 0;
        if (_heroWait > 1) { _heroWait--; return true; }
        var castle = HeroCastle(); if (castle == null && !_heroPromised) return true;
        if (Revive(castle?.Cell ?? Hero.Cell, castle) is { }) { _heroWait = 0; HeroGoesHome = castle == null; _heroPromised = false; }
        return true;   // no free cell: again on the next step
    }
    /// <summary>The same leader again: his experience stays, his health is half of the full one. His items never left him (<see cref="LeaderContinuation"/>).</summary>
    private SkirmishActor? Revive(Vector2I near, SkirmishActor? castle)
    {
        var fallen = Hero; if (fallen == SkirmishActor.Nobody) return null; Vector2I? place = null;
        for (int radius = 0; radius <= 24 && place == null; radius++)
            for (int y = -radius; y <= radius && place == null; y++) for (int x = -radius; x <= radius && place == null; x++)
                if (Math.Max(Math.Abs(x), Math.Abs(y)) == radius && near + new Vector2I(x, y) is var cell && (castle == null || !Bounds(castle).Grow(16).HasPoint((Vector2)cell * 32 + Vector2.One * 16)) && CanStand(fallen, cell)) place = cell;
        if (place is not { } at) return null;
        var hero = NewEconomyActor(fallen.Source.TemplateIndex, at, true, true, 0, fallen.Source.TemplateFile);
        hero.Record[0x16] = fallen.Record[0x16]; hero.Health = Math.Max(1, hero.MaxHealth / 2); Face(hero, castle?.Parameters[0x70] ?? 0); hero.Record[0x17] |= 0x20;
        hero.Route.Attach(_routes, hero.Record); Actors.Add(hero); _chainChanged = true;
        Occupancy.WriteFootprint(hero.Parameters[3], hero.Parameters[4], hero.Record[0x0d], BinaryPrimitives.ReadUInt32LittleEndian(hero.Record.AsSpan(4)), BinaryPrimitives.ReadUInt32LittleEndian(hero.Record.AsSpan(8)), hero.Id);
        ViewRequest = at; Log("Предводитель вернулся."); return hero;
    }

    // ---- «Держать позицию»: an order the port never gives ----
    /// <summary>The soldiers stop here and go after nobody until their next order; who comes into reach is struck.</summary>
    public bool Hold(IEnumerable<uint> ids)
    {
        var list = ids.ToArray(); LogOrder("Hold", list); if (Paused || Outcome != "") return false;
        var units = list.Select(Find).OfType<SkirmishActor>().Where(a => a is { Team: 0, Alive: true, Structure: false, Worker: false } && TakesOrders(a)).ToList();
        foreach (var a in units) { a.Target = 0; a.Goal = null; a.ResumeGoal = null; a.LastJob = null; a.Withdraws = null; WriteOrder(a, 0x40); a.Holding = true; }
        return units.Count > 0;
    }
    /// <summary>Any other order lets them go.</summary>
    private void EndHold(string op, IEnumerable<uint>? ids, int[] ints)
    {
        if (op is "SquadMove" or "SquadAttack" or "SquadTimber" or "SquadMine" or "SquadCapture") { foreach (var a in SquadMembers((byte)ints[0])) { a.Holding = false; a.Withdraws = null; } }
        else if (op is "Move" or "Attack" or "Stop" or "OrderCapture" or "OrderLeaderBuild" or "OrderDig" && ids != null) foreach (uint id in ids) if (Find(id) is { } a) { a.Holding = false; a.Withdraws = null; }
    }
    /// <summary>After the unit's own decision: the walk to an enemy is not begun, and the enemy out of reach is forgotten, so that the next update looks for one in reach. A step aside for its own people stays.</summary>
    private static void KeepPlace(SkirmishActor actor)
    {
        if (!actor.Holding || actor.Record[0x2d] >> 4 != 2 || BitConverter.ToUInt32(actor.Record, 0x1c) == 0) return;
        actor.Record[0x2d] &= 0x0f; actor.Record.AsSpan(0x1c, 4).Clear(); actor.Record[0x14] &= 0xf8;
    }

    // ---- the repair by itself (SkirmishRules.AutoRepair) ----
    /// <summary>Whether the buildings of the player mend themselves; each one can be told not to.</summary>
    public bool SetAutoRepair(SkirmishActor building, bool on)
    {
        LogOrder("AutoRepair", [building.Id], on ? 1 : 0);
        if (Paused || Outcome != "" || building.Team != 0 || !building.Structure || !building.Alive) return false;
        building.NoAutoRepair = !on;
        if (!on && building.Repairing) { building.Repairing = false; building.Record[0x0f] = building.RepairFlags; }
        return true;
    }
    /// <summary>NOT in the original (docs/remake.md, asked for by the user, 27.12), off in the port: a building is mended by itself only from the half of its condition down (then up to the whole), and a tower under repair does not shoot.
    /// The towers of the AI wait for the half too, or a scratch would silence them.</summary>
    [field: ImageDefault] public bool LateRepair { get; private set; }
    /// <summary>The late repair from now on. An order of the journal and not a rule, like <see cref="SetSlowMood"/>: it also works in the maps begun before it.</summary>
    public void SetLateRepair(bool on) { if (LateRepair == on) return; LogOrder("LateRepair", null, on ? 1 : 0); LateRepair = on; }
    /// <summary>The building is still too sound to be mended by itself.</summary>
    private bool TooSound(SkirmishActor building) => LateRepair && 2 * (sbyte)building.Record[0x19] > building.Template.InitialCondition;
    /// <summary>The same «Ремонт» as by the button, started for every damaged building of the player while his stores hold ten steps of it.</summary>
    private void StartAutoRepairs()
    {
        if (!Rules.AutoRepair || (_globalTick & 7) != 0 || PlayerLed && Absence == AbsenceOrder.SpendNothing) return;
        foreach (var b in Actors)
        {
            if (b.Team != 0 || !b.Structure || b.NoAutoRepair || b.Repairing || !b.Alive || b.Ruined || b.ConstructionRemaining > 0 || (sbyte)b.Record[0x19] >= b.Template.InitialCondition || TooSound(b)) continue;
            uint Price(int at) => 10 * BinaryPrimitives.ReadUInt32LittleEndian(b.Parameters.AsSpan(at));
            if (Metal < Price(0x8c) || Wood < Price(0x90) || Gold < Price(0x94)) continue;
            StartRepair(b, byAi: true);
        }
    }
}
