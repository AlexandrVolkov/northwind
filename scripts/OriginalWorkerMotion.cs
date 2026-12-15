namespace Northwind;

/// <summary>9210 including 93AD and 945C. Route movement and border callbacks to the caller,
/// and create the impact in the 9727 pool before invoking its WRK initializer.</summary>
public sealed class OriginalWorkerMotion(IMotionWorld services, EffectMemory effects,
    Func<byte, byte, uint> scriptOffset, Action<uint, uint, uint, uint, uint, uint> initialize) : IMotionWorld
{
    public byte PlayerOwner => services.PlayerOwner;
    public byte MapWidth => services.MapWidth;
    public byte MapHeight => services.MapHeight;
    public byte WalkStep(uint request) => services.WalkStep(request);
    public byte MoveStep(uint request) => services.MoveStep(request);
    public bool TurnStep(byte target) => services.TurnStep(target);
    public byte BorderEvents() => services.BorderEvents();
    public bool DeathCheck() => services.DeathCheck();
    public void Die() => services.Die();
    public byte[]? Resolve(uint reference) => services.Resolve(reference);

    public void Effect(byte army, byte type, byte layer, uint x, uint y, uint self, uint targetX, uint targetY)
    {
        byte table = (type & 128) == 0 ? army : (byte)0;
        effects.ScriptOffset[table] = scriptOffset(table, (byte)(type & 127));
        var g = new ActionRegs { Eax = army, Ebx = (uint)(type | layer << 8), Ecx = x, Edx = y, Esi = self };
        OriginalEffectPool.Create(effects, g, [self, targetX, targetY], initialize);
    }
}
