using Godot;
namespace Northwind.Remake;

/// <summary>The numbers of a fighter as the original counts them (docs/combat.md): the blow, the armour, the reach, and how many blows bring somebody down.</summary>
public static class Fighter
{
    /// <summary>The blow of a sword grows with the experience (5 + (experience + 1) / 64); arrows, stones and fire always strike with DAT[71].</summary>
    public static int Blow(SkirmishActor a)
    {
        if (a.Parameters.Length < 0x76 || a.Parameters[0x70] == 0 && !Skirmish.IsMageUnit(a) || a.Parameters[0x71] is 0 or 255) return 0;
        return a.Parameters[0x70] is 0x80 or 0x86 ? OriginalCombatRules.StrikeAttack(a.Record[0x16]) : a.Index02 == 13 ? a.Parameters[0x71] * (100 + Skirmish.TowerShare(a.Grade)) / 100 : a.Parameters[0x71];
    }
    public static int Armour(SkirmishActor a) => a.Parameters[0x44];
    public static int Range(SkirmishActor a) => a.Parameters[0x72];
    /// <summary>What a blow takes; 0: the weapon does not bite (8B5E: such an enemy is not even attacked). An experienced man shakes off a part of every wound (90E9).</summary>
    public static int Wound(SkirmishActor by, SkirmishActor target)
    {
        int wound = Blow(by) - Armour(target); if (wound <= 0 || by.Parameters[0x71] <= Armour(target)) return 0;
        bool dead = (BitConverter.ToUInt32(target.Parameters, 0x40) & 0x10) != 0; return Math.Max(1, wound - (dead ? 0 : target.Record[0x16] >> 5));
    }
    /// <summary>A building falls at its threshold DAT[46], a man at nought.</summary>
    private static int Life(SkirmishActor a) => Math.Max(1, (a.Health - (a.Structure ? (sbyte)a.Parameters[0x46] : 0)) * (100 + (a.Structure ? Skirmish.GradeShare(a.Grade) : 0)) / 100);
    /// <summary>The blows of one fighter, or the volleys of all of them together; null: none of them can wound him.</summary>
    public static int? Blows(IEnumerable<SkirmishActor> by, SkirmishActor target)
    {
        int together = by.Sum(a => Wound(a, target)); return together == 0 ? null : (Life(target) + together - 1) / together;
    }
    public static string Count(int n, string one, string few, string many) => $"{n} {(n % 100 is >= 11 and <= 14 ? many : (n % 10) switch { 1 => one, >= 2 and <= 4 => few, _ => many })}";
    public static string Line(SkirmishActor a) => Blow(a) > 0 ? $"Удар {Blow(a)}   Защита {Armour(a)}   Дальность {Range(a)}" : $"Защита {Armour(a)}";
}
