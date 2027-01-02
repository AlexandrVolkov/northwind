using System.Linq;
using Godot;
namespace Northwind;

/// <summary>NOT the original's, off in the port: the skills of the troops and the waves of the stronger AI look at their target as a common shot does (docs/target-choice.md, C01–C04, C06). Whoever stands in the forest unseen is not aimed at,
/// a volley ends when its target makes peace or changes sides, a grapeshot is not thrown over friends by the machine itself, a burning building is no target of a wave.</summary>
public sealed partial class Skirmish
{
    [field: ImageDefault] public bool CarefulAim { get; private set; }
    /// <summary>The remake asks for it in every battle, so an older save gets it too.</summary>
    public void SetCarefulAim(bool on) { if (CarefulAim == on) return; LogOrder("CarefulAim", null, on ? 1 : 0); CarefulAim = on; }

    /// <summary>A sound of ARMY__00.FX for a skill that was silent (docs/remake-sounds.md): the shields close 1, the rage 14, the ground catches fire 5 and burns 8. A sound takes a byte of [19ED], so it belongs to the journaled switch too.</summary>
    private void SkillSound(int id, Vector2 at) { if (CarefulAim) Raise(ArmyBank(0), id, at); }
    /// <summary>He stands in the forest, and no scout tower of the people looks there.</summary>
    private bool Lurks(int owner, SkirmishActor a) => CarefulAim && !a.Structure && InForestCell(a.Cell) && !Scouted(a.Cell, owner) && !(a.LegendName != null && IsLocalLegend(a));   // 01.01.2027: a legend does not hide in the forest
    /// <summary>An enemy the people of <paramref name="owner"/> know of.</summary>
    private bool SeenFoe(int owner, SkirmishActor a) => Foe(owner, a) && !Lurks(owner, a);
    /// <summary>A man no skill used by itself may hurt: an own one, a turncoat, a neighbour at peace. The beasts are nobody's friends.</summary>
    private bool Spared(int owner, SkirmishActor a) => a.Record[3] == owner || CarefulAim && !Foe(owner, a) && !(Rules.Fauna && IsFaunaSlot(a.Record[3]));
    /// <summary>The rest of a volley is still for him.</summary>
    private bool VolleyGoesOn(SkirmishActor archer, SkirmishActor target)
    {
        if (!CarefulAim) return true; int owner = archer.Record[3];
        return target.Record[3] != owner && !Overlooked((byte)owner, archer, target) && !(Far(archer.Cell, target.Cell) > 1 && Lurks(owner, target)) && (Diplomacy.AtWar(owner, target.Record[3]) || Rules.Fauna && IsFaunaSlot(target.Record[3]));
    }
    /// <summary>A wave of the AI may choose the object.</summary>
    private bool WaveSees(int slot, SkirmishActor a) => !CarefulAim || a.Standing && !IsHidden(a) && !Lurks(slot, a);
}
