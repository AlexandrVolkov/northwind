using Godot;
namespace Northwind;

/// <summary>«Отступить» (NOT the original's, chosen by the user, 27.12; <see cref="SkirmishRules.Retreats"/>, off in the port). In the original a blow ends the order «Идти» (8273 answers a strike): the man turns round and fights.
/// Here the withdrawing men take the blows and go on until they are there or get another order.</summary>
public sealed partial class Skirmish
{
    /// <summary>How many times a man whose way is blocked asks for it again: about 11 s.</summary>
    private const byte RetreatPatience = 25;
    /// <summary>They go to the place and fight nobody on the way.</summary>
    public bool Retreat(IEnumerable<uint> ids, Vector2I destination)
    {
        var list = ids.ToArray(); if (!Rules.Retreats || Move(list, destination) == 0) return false;
        Withdraw(list); return true;
    }
    /// <summary>The walk they have just been sent on is a retreat (an entry of the journal of its own, after the «Move»).</summary>
    private void Withdraw(IEnumerable<uint> ids)
    {
        LogOrder("Retreat", ids);
        foreach (var a in ids.Select(Find).OfType<SkirmishActor>()) if (a is { Team: 0, Alive: true, Structure: false, Worker: false, Goal: { } goal } && TakesOrders(a)) { a.Withdraws = goal; a.Balks = 0; }
    }
    /// <summary>Before the unit's own decision: the blow is not answered, the enemy is forgotten, and a walk that has ended too early begins again. The dying (90E9) run by their own rule.</summary>
    private void GoOnRetreating(SkirmishActor actor)
    {
        if (actor.Withdraws is not { } place) return;
        if ((sbyte)actor.Record[0x19] <= DyingAt || actor.Cell == place) { actor.Withdraws = null; return; }
        actor.Record[0x17] &= 0xfd; actor.Record.AsSpan(0x1c, 4).Clear(); actor.Target = 0; actor.MirroredTarget = 0; actor.ResumeGoal = null;
        if (actor.Stepping || (actor.Record[0x14] & 0x47) != 0 && (actor.Record[0x14] & 0x38) != 0x10 && (actor.Record[0x14] & 7) != 2 || (_globalTick & 7) != 0) return;
        if (Math.Max(Math.Abs(actor.Cell.X - place.X), Math.Abs(actor.Cell.Y - place.Y)) <= 1 || ++actor.Balks > RetreatPatience) { actor.Withdraws = null; return; }
        actor.Goal = place; actor.Record[0x22] = (byte)place.X; actor.Record[0x23] = (byte)place.Y; WriteOrder(actor, 0x48);
    }
}
