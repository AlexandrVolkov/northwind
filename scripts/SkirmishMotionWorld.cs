namespace Northwind;

/// <summary>The services of the unit motion machine (<see cref="OriginalUnitMotion"/>, LE:1 9210) for a unit of the skirmish: the walk state calls the ported step 70B0 over the walk world of the skirmish
/// (<see cref="SkirmishWalkWorld"/>) with the entry flags of the machine (BL 40h when a different state is requested); the other services (turn 9653, border events, death) are the ones of the
/// skirmish. The move state 4 (12930), the effects of the swing and the border death are not driven yet.</summary>
public sealed class SkirmishMotionWorld(OriginalUnitWalk walk) : IMotionWorld
{
    public OriginalUnitMotion? Motion; public byte[] Record = []; public byte[] Template = []; public byte LastWalkFlags; public bool Walked;
    /// <summary>The impact of the swing of this update (9727 with its arguments) and the resolver of the object references (OBE[1C]).</summary>
    public WorkerImpact? Impact; public Func<uint, byte[]?>? Resolver;
    public byte PlayerOwner { get; set; } = 0xff; public byte MapWidth { get; set; } = 0; public byte MapHeight { get; set; } = 0;
    /// <summary><see cref="SkirmishWalkWorld.GiveBackEarlyRoute"/>, before every step of the walk.</summary>
    public Action? BeforeWalk;
    public byte WalkStep(uint request22) { Walked = true; BeforeWalk?.Invoke(); LastWalkFlags = walk.Step(Record, Template, 2, 2, Motion!.Bl); return LastWalkFlags; }
    /// <summary>The move of state 4 (12930, <see cref="OriginalUnitMove"/>): supplied by the skirmish for the unit of this update (<c>Skirmish.MoveStepOf</c>); without it the move ends at once.</summary>
    public Func<byte, byte>? MoveStepOf;
    public byte MoveStep(uint request22) => MoveStepOf != null ? MoveStepOf(Motion!.Bl) : (byte)0x40;
    public bool TurnStep(byte target) => OriginalMotionPreparation.TurnToward(Record, target, Template);
    /// <summary>The unit of this update at the border (<c>Skirmish.BorderClass</c>, <c>Skirmish.CrossBorder</c>).</summary>
    public Func<byte>? Border; public Func<bool>? Cross;
    public byte BorderEvents() => Border?.Invoke() ?? 1;
    public bool DeathCheck() => Cross?.Invoke() ?? false;
    public void Effect(byte army, byte type, byte layer, uint x, uint y, uint selfReference, uint targetX, uint targetY) => Impact = new WorkerImpact(x, y, (ushort)targetX, (ushort)targetY, army, type, layer);
    public void Die() { }   // 95D3 of a unit that has crossed: +17 has 80h, so A4DF does nothing
    public byte[]? Resolve(uint reference) => Resolver?.Invoke(reference);
}
