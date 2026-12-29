namespace Northwind;

/// <summary>NOT the original (docs/remake.md, «Стаи», asked for by the user, 29.12; off in the port). The wolves of one forest people that live near each other are a pack: the one with the smallest number leads,
/// the others keep near him, and the pack falls together on a man who walks alone near the leader. The bear lives alone as before. An order of the journal.</summary>
public sealed partial class Skirmish
{
    [field: ImageDefault] public bool Packs { get; private set; }
    public void TakePacks() { if (Packs) return; LogOrder("Packs", null); Packs = true; _packLook = _wildTicks / PackLookUpdates; }
    /// <summary>A look every 64 updates; a pack holds the wolves within <see cref="PackReach"/> cells of its leader, they keep within <see cref="PackStay"/>; the prey is within <see cref="PreyReach"/> of the leader
    /// and has nobody of its own within <see cref="AloneReach"/>. Chosen by Claude, they wait for the user.</summary>
    public const int PackLookUpdates = 64, PackReach = 8, PackStay = 3, PreyReach = 6, AloneReach = 4;
    [ImageDefault] private long _packLook;
    private const int Wolf = 2;
    public static bool IsWildWolf(SkirmishActor a) => IsAnimal(a) && a.Source.TemplateIndex == Wolf;
    /// <summary>The packs as they are now: the leader first.</summary>
    public List<List<SkirmishActor>> WolfPacks()
    {
        var free = _fauna.Where(a => a.Alive && !a.Removed && IsWildWolf(a)).OrderBy(a => a.Id).ToList(); var packs = new List<List<SkirmishActor>>();
        while (free.Count > 0)
        {
            var leader = free[0]; var pack = free.Where(a => a.Record[3] == leader.Record[3] && Apart(a.Cell, leader.Cell) <= PackReach).ToList();
            free.RemoveAll(pack.Contains); if (pack.Count > 1) packs.Add(pack);
        }
        return packs;
    }
    private bool Hunts(SkirmishActor wolf) => (wolf.Record[0x14] & 0xf8) == 0x50 || wolf.Target != 0;
    private void StepPacks()
    {
        if (!Packs || _wildTicks / PackLookUpdates <= _packLook) return;
        _packLook = _wildTicks / PackLookUpdates;
        foreach (var pack in WolfPacks())
        {
            var leader = pack[0]; byte owner = leader.Record[3]; uint hostile = owner < Diplomacy.Count ? Diplomacy.Hostile[owner] : 0;
            var prey = pack.Any(Hunts) ? null : Actors.Where(a => a.Alive && !a.Removed && !a.Structure && !IsAnimal(a) && a.Record[3] < 32 && (hostile & 1u << a.Record[3]) != 0 && !IsHidden(a) && Apart(a.Cell, leader.Cell) <= PreyReach
                && !Actors.Any(o => o != a && o.Alive && !o.Structure && o.Record[3] == a.Record[3] && !IsAnimal(o) && Apart(o.Cell, a.Cell) <= AloneReach)).OrderBy(a => Apart(a.Cell, leader.Cell)).ThenBy(a => a.Id).FirstOrDefault();
            foreach (var wolf in pack)
            {
                if (prey != null) { System.Buffers.Binary.BinaryPrimitives.WriteUInt32LittleEndian(wolf.Record.AsSpan(0x1c), prey.Id); wolf.Record[0x14] = (byte)((wolf.Record[0x14] & 7) | 0x50); continue; }
                if (wolf != leader && !Hunts(wolf) && !wolf.Stepping && wolf.Goal == null && Apart(wolf.Cell, leader.Cell) > PackStay) OrderMove(wolf, leader.Cell, 2);
            }
        }
    }
}
