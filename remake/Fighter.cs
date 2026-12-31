using Godot;
namespace Northwind.Remake;

/// <summary>The numbers of a fighter as the original counts them (docs/combat.md): the blow, the armour, the reach, and how many blows bring somebody down.</summary>
public static class Fighter
{
    /// <summary>The blow of a sword grows with the experience (5 + (experience + 1) / 64); arrows, stones and fire always strike with DAT[71].</summary>
    public static int Blow(SkirmishActor a)
    {
        if (Skirmish.IsMageUnit(a) || a.TowerKind == TowerKind.Scout) return 0;   // the fire and the lightning of the mages have no number of their own here; a scout does not shoot
        if (a.TowerKind is TowerKind.Catapult or TowerKind.Ballista) return MachineBlow;
        if (a.Parameters.Length < 0x76 || a.Parameters[0x70] == 0 || a.Parameters[0x71] is 0 or 255) return 0;
        if (Burns(a)) return OriginalFireRules.Attack; if (a.Parameters[0x70] == 0x99) return 3;   // DAT[71] of these is only the filter of the targets (8B5E)
        return a.Parameters[0x70] is 0x80 or 0x86 ? OriginalCombatRules.StrikeAttack(a.Record[0x16]) : a.Index02 == 13 ? a.Parameters[0x71] * (100 + Skirmish.TowerShare(a.Grade)) / 100 : a.Parameters[0x71];
    }
    /// <summary>The stones and the bolts, also from the top of a tower.</summary>
    private const int MachineBlow = 10;
    /// <summary>His arrows set on fire.</summary>
    public static bool Burns(SkirmishActor a) => a.Parameters.Length > 0x70 && a.Parameters[0x70] == 0x91;
    /// <summary>What a fire takes at a time, whatever the armour.</summary>
    private const int Fire = 5;
    public static int Armour(SkirmishActor a) => a.Parameters[0x44];
    public static int Range(SkirmishActor a) => a.Parameters[0x72];
    /// <summary>What a blow takes; 0: the weapon does not bite (8B5E: such an enemy is not even attacked). An experienced man shakes off a part of every wound (90E9).</summary>
    public static int Wound(SkirmishActor by, SkirmishActor target)
    {
        int wound = Blow(by) - Armour(target); if (wound <= 0 || by.Parameters[0x71] <= Armour(target)) return 0;
        bool dead = (BitConverter.ToUInt32(target.Parameters, 0x40) & 0x10) != 0; return Math.Max(1, wound - (dead ? 0 : target.Record[0x16] >> 5));
    }
    /// <summary>A building falls at its threshold DAT[46], a man at nought.</summary>
    public static int Life(SkirmishActor a) => Math.Max(1, (a.Health - (a.Structure ? (sbyte)a.Parameters[0x46] : 0)) * (100 + (a.Structure ? Skirmish.GradeShare(a.Grade) : 0)) / 100);
    /// <summary>The blows of one fighter, or the volleys of all of them together; null: none of them can wound him. With the battle the levels of the smithy count by their chances, and so does the cheat.</summary>
    public static int? Blows(IEnumerable<SkirmishActor> by, SkirmishActor target, Skirmish? battle = null)
    {
        double together = by.Sum(a => (Wound(a, target) + (Burns(a) && !target.Structure ? Fire : 0)) * (battle?.ForgeShare(a, target) ?? 1)); if (together <= 0) return null;
        return battle != null && (battle.Cheats & SkirmishCheats.OneBlow) != 0 ? 1 : Math.Max(1, (int)Math.Ceiling(Life(target) / together - 1e-6));
    }
    public static string Count(int n, string one, string few, string many) => $"{n} {(n % 100 is >= 11 and <= 14 ? many : (n % 10) switch { 1 => one, >= 2 and <= 4 => few, _ => many })}";
    /// <summary>The number of blows is only the likely one: the smithy gives chances, the fire burns by itself.</summary>
    public static bool Roughly(IEnumerable<SkirmishActor> by, SkirmishActor target, Skirmish battle) => (battle.Cheats & SkirmishCheats.OneBlow) == 0 && by.Any(a => Burns(a) || battle.ForgeShare(a, target) != 1);
    public static string Line(SkirmishActor a, Skirmish? battle = null) => battle?.IsLocalLegend(a) == true ? $"Удар {battle.LegendAttack}   Защита {(battle.LegendsHeroLike ? battle.LegendArmour : Armour(a))}   Дальность {Range(a)}" : /* C167: the local strength cannot be encoded as ordinary experience. */ a.TowerKind == TowerKind.Scout ? $"Не стреляет, видит на {Skirmish.ScoutSight(a)} клеток   Защита {Armour(a)}" : Skirmish.IsMageUnit(a) ? $"Огонь или молния   Защита {Armour(a)}   Дальность {Range(a)}" : Burns(a) ? $"Удар {Blow(a)} и огонь   Защита {Armour(a)}   Дальность {Range(a)}" : Blow(a) > 0 ? $"Удар {Blow(a)}   Защита {Armour(a)}   Дальность {Range(a)}" : $"Защита {Armour(a)}";
}
