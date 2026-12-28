using Godot;
namespace Northwind;

/// <summary>The skill of the leader (№ 75; NOT the original's, chosen by the user, 27.12; <see cref="SkirmishRules.HeroSkills"/>, off in the port): three of them open one after another with his experience and grow by steps of their own (<see cref="GiftSteps"/>), 28.12; before, the player chose one for the whole campaign.
/// They are kinds of <see cref="SkillKind"/> past those a people learns. The numbers are of the remake. The leaders of the other peoples have none.</summary>
public sealed partial class Skirmish
{
    /// <summary>The experience of the choice; the cells around the leader his skill reaches.</summary>
    public const int GiftExperience = 20, GiftReach = 8;
    public static readonly SkillKind[] Gifts = [SkillKind.Inspire, SkillKind.March, SkillKind.Raise];
    public static bool IsGift(SkillKind kind) => kind >= SkillKind.Inspire;
    /// <summary>What the player has chosen, plus one; it goes with the leader from map to map and stays when he falls.</summary>
    [field: ImageDefault] public byte GiftChosen { get; private set; }
    public SkillKind? Gift => GiftChosen == 0 ? null : (SkillKind)(GiftChosen - 1);
    /// <summary>The experience at which each of the <see cref="Gifts"/> opens and grows; a man has 127 at most.</summary>
    public static readonly int[][] GiftSteps = [[20, 40, 80], [40, 80, 100], [80, 100, 120]];
    /// <summary>All three by the experience, not one chosen: an order of the journal, so that it also works in the campaigns begun before it. The seconds are of the three skills: at work, then until ready.</summary>
    [field: ImageDefault] public bool GiftsInOrder { get; private set; }
    [ImageDefault] private double[]? _giftTimes;
    public void TakeGiftsInOrder()
    {
        if (GiftsInOrder || !Rules.HeroSkills) return; LogOrder("GiftsInOrder", null); GiftsInOrder = true; _giftTimes = new double[2 * Gifts.Length];
        if (Gift is { } kind && HasPlayer && Hero is { } hero) { _giftTimes[Place(kind)] = hero.SkillLeft; _giftTimes[Place(kind) + Gifts.Length] = hero.SkillWait; hero.SkillLeft = hero.SkillWait = 0; }
    }
    private static int Place(SkillKind kind) => kind - SkillKind.Inspire;
    /// <summary>0: not open yet. The skill chosen before 28.12 stays, at its former rank at least.</summary>
    public int GiftRank(SkillKind kind)
    {
        if (!Rules.HeroSkills || !HasPlayer || Hero is not { } hero) return 0; int chosen = Gift == kind ? SkillRank(hero) : 0;
        return GiftsInOrder ? Math.Max(chosen, GiftSteps[Place(kind)].Count(step => (sbyte)hero.Record[0x16] >= step)) : chosen;
    }
    /// <summary>The seconds the skill still works, and those until it is ready.</summary>
    public double GiftLeft(SkillKind kind) => !HasPlayer ? 0 : _giftTimes is { } t ? t[Place(kind)] : Gift == kind ? Hero.SkillLeft : 0;
    public double GiftWait(SkillKind kind) => !HasPlayer ? 0 : _giftTimes is { } t ? t[Place(kind) + Gifts.Length] : Gift == kind ? Hero.SkillWait : 0;
    /// <summary>A skill of the leader is at work around him.</summary>
    public bool GiftWorks => Gifts.Any(kind => GiftLeft(kind) > 0);
    private void SetGiftTime(SkillKind kind, bool wait, double value) { if (_giftTimes is { } t) t[Place(kind) + (wait ? Gifts.Length : 0)] = value; else if (wait) Hero.SkillWait = value; else Hero.SkillLeft = value; }
    public bool CanChooseGift => Rules.HeroSkills && !GiftsInOrder && GiftChosen == 0 && !Paused && Outcome == "" && HasPlayer && Hero is { Alive: true, Team: 0 } hero && (sbyte)hero.Record[0x16] >= GiftExperience;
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
        if (hero == null) return 0; int rank = GiftRank(kind);
        if (kind != SkillKind.Raise) { SetGiftTime(kind, false, GiftSeconds(kind, rank)); return 1; }
        var hurt = Actors.Where(a => Helped(a) && a.Index02 is not (16 or 26) && a.Health < a.MaxHealth).ToList(); if (hurt.Count == 0) return 0;
        foreach (var a in hurt) a.Health = Math.Min(a.MaxHealth, a.Health + Math.Max(1, a.MaxHealth * GiftHealing(rank) / 100)); SetGiftTime(kind, true, GiftPause(kind, rank)); return 1;
    }
    private void StepGift(double dt)
    {
        if (!HasPlayer || GiftChosen == 0 && !GiftsInOrder || Hero is not { Alive: true }) return;
        foreach (var kind in Gifts)
        {
            if (GiftWait(kind) is > 0 and var wait) { SetGiftTime(kind, true, Math.Max(0, wait - dt)); continue; }
            if (GiftLeft(kind) is not (> 0 and var left)) continue; SetGiftTime(kind, false, Math.Max(0, left - dt)); if (left - dt <= 0) SetGiftTime(kind, true, GiftPause(kind, Math.Max(1, GiftRank(kind))));
        }
    }
    /// <summary>Every second update a turn more for a man near his leader: in the fight or on the way.</summary>
    private bool GiftTurn(SkirmishActor actor)
    {
        if (GiftChosen == 0 && !GiftsInOrder || actor.Record[3] != Rules.PlayerSlot || actor.Mending != 0 || !HasPlayer || Hero is not { Alive: true } || !GiftWorks || !Helped(actor)) return false; bool walks = (actor.Record[0x2d] & 15) == 2;
        if (GiftLeft(walks ? SkillKind.March : SkillKind.Inspire) <= 0 || !walks && actor.Target == 0) return false;
        actor.SkillClock += .5; if (actor.SkillClock < 1) return false; actor.SkillClock -= 1; return true;
    }
}
