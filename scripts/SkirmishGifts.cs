using Godot;
namespace Northwind;

/// <summary>The skill of the leader (№ 75; NOT the original's, chosen by the user, 27.12; <see cref="SkirmishRules.HeroSkills"/>, off in the port): with experience the player chooses one of three, once for the whole campaign, and it grows by the ranks of the other skills
/// (<see cref="SkillRank"/>). They are kinds of <see cref="SkillKind"/> past those a people learns. The numbers are of the remake. The leaders of the other peoples have none.</summary>
public sealed partial class Skirmish
{
    /// <summary>The experience of the choice; the cells around the leader his skill reaches.</summary>
    public const int GiftExperience = 20, GiftReach = 8;
    public static readonly SkillKind[] Gifts = [SkillKind.Inspire, SkillKind.March, SkillKind.Raise];
    public static bool IsGift(SkillKind kind) => kind >= SkillKind.Inspire;
    /// <summary>What the player has chosen, plus one; it goes with the leader from map to map and stays when he falls.</summary>
    [field: ImageDefault] public byte GiftChosen { get; private set; }
    public SkillKind? Gift => GiftChosen == 0 ? null : (SkillKind)(GiftChosen - 1);
    public bool CanChooseGift => Rules.HeroSkills && GiftChosen == 0 && !Paused && Outcome == "" && HasPlayer && Hero is { Alive: true, Team: 0 } hero && (sbyte)hero.Record[0x16] >= GiftExperience;
    public bool ChooseGift(SkillKind kind)
    {
        LogOrder("Gift", null, (int)kind); if (!CanChooseGift || !Gifts.Contains(kind)) return false; GiftChosen = (byte)(kind + 1); Log($"Предводитель теперь умеет: «{SkillName(kind)}»."); return true;
    }
    /// <summary>The leader comes to another map with his skill.</summary>
    public void TakeGift(byte chosen) { if (!Rules.HeroSkills || chosen == GiftChosen) return; LogOrder("GiftTaken", null, chosen); GiftChosen = chosen; }

    private static double GiftSeconds(SkillKind kind, int rank) => kind switch { SkillKind.Inspire => 8 + 4 * rank, SkillKind.March => 10 + 10 * rank, _ => 0 };
    /// <summary>Per cent of the full health.</summary>
    private static int GiftHealing(int rank) => 10 + 15 * rank;
    private static string GiftText(SkillKind kind, int rank) => kind switch
    {
        SkillKind.Inspire => $"Свои рядом {GiftSeconds(kind, rank):0} с бьют и стреляют в полтора раза чаще", SkillKind.March => $"Свои рядом {GiftSeconds(kind, rank):0} с идут в полтора раза быстрее", _ => $"Свои рядом сразу получают {GiftHealing(rank)} % здоровья",
    };
    private static double GiftPause(SkillKind kind, int rank) => kind switch { SkillKind.Inspire => 105 - 15 * rank, SkillKind.March => 105 - 15 * rank, _ => 140 - 20 * rank };
    /// <summary>Those the skill helps: the player's people near the leader, no machine and no bribed man who lies low.</summary>
    private bool Helped(SkirmishActor a) => a is { Alive: true, Structure: false, Scenery: false, Turncoat: false } && a.Record[3] == Rules.PlayerSlot && Far(a.Cell, Hero.Cell) <= GiftReach;
    private int UseGift(SkirmishActor? hero, SkillKind kind)
    {
        if (hero == null) return 0; int rank = SkillRank(hero);
        if (kind != SkillKind.Raise) { hero.SkillLeft = GiftSeconds(kind, rank); return 1; }
        var hurt = Actors.Where(a => Helped(a) && a.Index02 is not (16 or 26) && a.Health < a.MaxHealth).ToList(); if (hurt.Count == 0) return 0;
        foreach (var a in hurt) a.Health = Math.Min(a.MaxHealth, a.Health + Math.Max(1, a.MaxHealth * GiftHealing(rank) / 100)); hero.SkillWait = GiftPause(kind, rank); return 1;
    }
    private void StepGift(double dt)
    {
        if (Gift is not { } kind || !HasPlayer || Hero is not { Alive: true } hero) return; if (hero.SkillWait > 0) { hero.SkillWait = Math.Max(0, hero.SkillWait - dt); return; }
        if (hero.SkillLeft > 0 && (hero.SkillLeft -= dt) <= 0) { hero.SkillLeft = 0; hero.SkillWait = GiftPause(kind, SkillRank(hero)); }
    }
    /// <summary>Every second update a turn more for a man near his leader: in the fight or on the way.</summary>
    private bool GiftTurn(SkirmishActor actor)
    {
        if (GiftChosen == 0 || actor.Record[3] != Rules.PlayerSlot || actor.Mending != 0 || !HasPlayer || Hero is not { Alive: true, SkillLeft: > 0 } || !Helped(actor)) return false; bool walks = (actor.Record[0x2d] & 15) == 2;
        if (Gift == SkillKind.March ? !walks : walks || actor.Target == 0) return false;
        actor.SkillClock += .5; if (actor.SkillClock < 1) return false; actor.SkillClock -= 1; return true;
    }
}
