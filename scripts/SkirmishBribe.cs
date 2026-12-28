using System.Buffers.Binary;
using Godot;
namespace Northwind;

/// <summary>What a share of the army of a people costs: who goes over, for how much gold, and the reasons that change the price.</summary>
public sealed record BribeOffer(int Percent, IReadOnlyList<SkirmishActor> Men, int Gold);

/// <summary>The bribery (NOT the original's, asked for by the user, 27.12; <see cref="SkirmishRules.Bribes"/>, off in the port; docs/remake.md, «Подкуп»): the player pays and random warriors of another people become his in secret.
/// Such a turncoat stays in the chain of his people (+3, the team, the colour), so the census, the wages and the strength of the army count him as before and nobody there notices anything; only the squads and the plans of the AI do not
/// get him any more (<see cref="Loyal"/>). He takes the orders of the player, and neither side strikes the other. He comes over openly (<see cref="ComeOver"/>) with his first blow, beside a castle of the player, or when his people has no other warrior left.</summary>
public sealed partial class Skirmish
{
    /// <summary>The turncoats are never more than this share of the army.</summary>
    public const int BribeLimit = 50;
    /// <summary>The gold for a man: his price as a recruit by this; per cent for a people that cannot pay its wages, for a hurt man, for one near his leader or castle, for every former bribe of the people.</summary>
    public const int BribeTimes = 3, BribeUnpaid = -40, BribeHurt = -25, BribeWatched = 50, BribeAgain = 25;
    /// <summary>No discounts make a man cheaper than so many of his prices as a recruit.</summary>
    public const int BribeLeast = 2;
    /// <summary>How near, in cells, a leader or a castle watches the men, and a castle of the player takes a turncoat in; or a gate, which would not let him through.</summary>
    public const int BribeWatch = 8, BribeHome = 5, BribeGate = 2;
    /// <summary>The former comrades do not look for one who has just come over for so long, in seconds.</summary>
    public const double BribeSurprise = 5;

    /// <summary>How many times each people has been bribed; null before the first time.</summary>
    [ImageDefault] private int[]? _bribes;

    internal void CountBribeForTest(int slot) => (_bribes ??= new int[32])[slot]++;
    public int BribesOf(int slot) => _bribes != null && slot >= 0 && slot < _bribes.Length ? _bribes[slot] : 0;
    /// <summary>The turncoats that are still in hiding.</summary>
    public IEnumerable<SkirmishActor> Turncoats => Rules.Bribes ? Actors.Where(a => a is { Turncoat: true, Alive: true }) : [];
    /// <summary>The player gives him orders: his own people and the turncoats.</summary>
    public static bool Commanded(SkirmishActor a) => a.Team == 0 || a.Turncoat;
    /// <summary>Whom the squads and the plans of the AI may use.</summary>
    private static bool Loyal(SkirmishActor a) => !a.Turncoat;

    /// <summary>A warrior who takes a bribe: a man or a machine that was hired for money and gets wages; no leader, worker, mage, beast or bewitched one.</summary>
    public static bool Bribable(SkirmishActor a) => a is { Alive: true, Structure: false, Worker: false, Hero: false, Scenery: false, Removed: false, Source.TemplateFile: "ARMY__01.DAT" or "ARMY__02.DAT" }
        && a.Parameters.Length > 0x8b && (BinaryPrimitives.ReadUInt32LittleEndian(a.Parameters.AsSpan(0x40)) & 0x808) == 0x800 && a.MaxHealth <= 20 && HirePrice(a) > 0;
    private static int HirePrice(SkirmishActor a) { var p = Price(a.Template); return (int)(p.First + p.Second + p.Third); }
    /// <summary>The army of the people, the turncoats too.</summary>
    public List<SkirmishActor> ArmyOf(int slot) => [.. Actors.Where(a => a.Record[3] == slot && Bribable(a))];
    /// <summary>The people has not enough gold for the next pay day (16 for each warrior, 21E99).</summary>
    public bool CannotPay(int slot) => AiResources(slot).Third < 16u * (uint)ArmyOf(slot).Count;
    /// <summary>The leader or the castle of his people is near.</summary>
    public bool Watched(SkirmishActor man) => Actors.Any(a => a.Record[3] == man.Record[3] && a != man && a.Standing && (a.Hero || a.Source.TemplateName == "Замок") && CellsTo(man, a) <= BribeWatch);
    private int CellsTo(SkirmishActor from, SkirmishActor to)
    {
        if (!to.Structure) return Math.Max(Math.Abs(from.Cell.X - to.Cell.X), Math.Abs(from.Cell.Y - to.Cell.Y));
        var r = Bounds(to); int left = (int)r.Position.X >> 5, top = (int)r.Position.Y >> 5, right = (int)(r.End.X - 1) >> 5, bottom = (int)(r.End.Y - 1) >> 5;
        return Math.Max(Math.Max(left - from.Cell.X, from.Cell.X - right), Math.Max(Math.Max(top - from.Cell.Y, from.Cell.Y - bottom), 0));
    }
    /// <summary>The gold for one man.</summary>
    public int BribePrice(SkirmishActor man) => BribePrice(man, CannotPay(man.Record[3]));
    private int BribePrice(SkirmishActor man, bool unpaid)
    {
        int share = 100 + BribeAgain * BribesOf(man.Record[3]) + (unpaid ? BribeUnpaid : 0) + (man.Health * 2 < man.MaxHealth ? BribeHurt : 0) + (Watched(man) ? BribeWatched : 0);
        int hire = HirePrice(man), price = hire * BribeTimes * share / 100; return Rules.Balance > 0 ? Math.Max(price, hire * BribeLeast) : price;
    }
    /// <summary>Who would go over for the share of the army: chance chooses them, the same ones until something changes in the army, so that the price is known before it is paid. Empty when nobody can be had.</summary>
    public BribeOffer OfferBribe(int slot, int percent)
    {
        if (!Rules.Bribes || slot == Rules.PlayerSlot || slot < 0 || slot >= Diplomacy.Count || percent <= 0) return new(percent, [], 0);
        var army = ArmyOf(slot); int bought = army.Count(a => a.Turncoat), room = army.Count * BribeLimit / 100 - bought, count = Math.Min(room, (army.Count * Math.Min(percent, BribeLimit) + 99) / 100);
        if (count <= 0) return new(percent, [], 0);
        bool unpaid = CannotPay(slot); uint seed = (uint)BribesOf(slot);
        var men = army.Where(a => !a.Turncoat).OrderBy(a => Lot(a.Id, seed)).ThenBy(a => a.Id).Take(count).ToList(); return new(percent, men, men.Sum(a => BribePrice(a, unpaid)));
    }
    private static uint Lot(uint id, uint seed) { uint h = unchecked((id ^ seed * 0x9E3779B9u) * 0x85EBCA6Bu); h ^= h >> 13; h = unchecked(h * 0xC2B2AE35u); return h ^ h >> 16; }

    /// <summary>The player pays, and the men of <see cref="OfferBribe"/> are his turncoats from now on. Their leader is told nothing.</summary>
    public bool Bribe(int slot, int percent)
    {
        LogOrder("Bribe", null, slot, percent);
        if (Paused || Outcome != "" || (Diplomacy.Count > slot && slot >= 0 && (Diplomacy.Relations[Rules.PlayerSlot, slot] | Diplomacy.Relations[slot, Rules.PlayerSlot]) == 0)) return false;
        var offer = OfferBribe(slot, percent); var have = Resources; if (offer.Men.Count == 0 || have.Third < offer.Gold) return false;
        var rest = have with { Third = have.Third - (uint)offer.Gold }; Book(LedgerKind.Army, Rules.PlayerSlot, have, rest); SetResources(rest);
        (_bribes ??= new int[32])[slot]++;
        foreach (var man in offer.Men)
        {
            ForgetInSquads(man.Id); man.Record[0x1b] = 0; man.Detached = false; man.Turncoat = true; man.TurncoatAim = 0; Halt(man);
            foreach (var a in Actors) if (a.Target == man.Id && Befriends(a.Record[3])) Forget(a);
        }
        Log($"Подкуплено бойцов: {offer.Men.Count}, золота: {offer.Gold}."); return true;
    }
    private void Halt(SkirmishActor a)
    {
        a.Target = 0; a.Goal = null; a.ResumeGoal = null; a.ReplanTimer = 0; if (TakesOrders(a)) { a.Record.AsSpan(0x1c, 4).Clear(); WriteOrder(a, 0x40); } else a.Route.Clear();
    }
    /// <summary>The unit loses its target and looks for another one.</summary>
    private void Forget(SkirmishActor a) { if (a.Structure) { a.Target = 0; a.Record.AsSpan(0x1c, 4).Clear(); } else Halt(a); }

    /// <summary>The order «Атаковать» for a turncoat: he goes to the object as a friend and comes over when it is in reach.</summary>
    private void Stalk(SkirmishActor man, SkirmishActor foe) { Halt(man); man.TurncoatAim = foe.Id; Approach(man, foe); }
    private void Approach(SkirmishActor man, SkirmishActor foe)
    {
        man.TurncoatAimCell = foe.Cell; man.Goal = foe.Cell; man.ReplanTimer = 0;
        if (TakesOrders(man)) { man.Record[0x22] = (byte)foe.Cell.X; man.Record[0x23] = (byte)foe.Cell.Y; WriteOrder(man, 0x48); } else Plan(man, foe.Cell);
    }
    /// <summary>He is a man of the player for everybody now.</summary>
    private bool ComeOver(SkirmishActor man)
    {
        byte former = man.Record[3]; if (!HandOver(man, (byte)Rules.PlayerSlot)) return false;
        man.Record[0x1b] = 0; man.FormerOwner = former; man.Surprise = BribeSurprise; return true;
    }
    /// <summary>Once in an update, before the objects.</summary>
    private void StepTurncoats(double dt)
    {
        if (!Rules.Bribes || _bribes == null) return;
        List<SkirmishActor>? men = null; foreach (var a in Actors) { if (a.Turncoat && a.Alive) (men ??= []).Add(a); if (a.Surprise > 0) a.Surprise = Math.Max(0, a.Surprise - dt); }
        if (men == null) return;
        var ids = men.Select(a => a.Id).ToHashSet(); foreach (var a in Actors) if (a.Target != 0 && ids.Contains(a.Target) && Befriends(a.Record[3])) Forget(a);   // an order from before the bribe
        var alone = men.Select(a => a.Record[3]).Distinct().Where(slot => !Actors.Any(a => a.Record[3] == slot && a is { Alive: true, Structure: false, Worker: false, Turncoat: false, Scenery: false })).ToHashSet();
        var castles = Actors.Where(a => a is { Team: 0, Standing: true, ConstructionRemaining: <= 0, Source.TemplateName: "Замок" or "Ворота" }).ToList(); int home = 0, left = 0;
        foreach (var man in men)
        {
            var at = man.Record; OriginalVisibilityRules.Reveal(FogMap, (byte)Map.Width, (byte)Map.Height, (byte)Rules.PlayerSlot, BinaryPrimitives.ReadUInt32LittleEndian(at.AsSpan(4)), BinaryPrimitives.ReadUInt32LittleEndian(at.AsSpan(8)), man.Parameters[0x47], at[0x16]);
            if (man.Target != 0 && Find(man.Target) is { } mark && Befriends(mark.Record[3])) Halt(man);
            var foe = man.TurncoatAim != 0 ? Find(man.TurncoatAim) : null;
            if (man.TurncoatAim != 0 && (foe is not { Standing: true } || IsHidden(foe) || !Attackable(foe))) { man.TurncoatAim = 0; foe = null; Halt(man); }
            if (foe != null)
            {
                if (CellsTo(man, foe) > Math.Max(1, (int)man.Parameters[0x72])) { if (foe.Cell != man.TurncoatAimCell || UpdatesRun % 18 == 0 && !man.Stepping && (man.Record[0x14] & 0x47) == 0) Approach(man, foe); continue; }
                if (!ComeOver(man)) continue;
                man.Target = foe.Id; man.Goal = null; if (BrainLed(man)) { BinaryPrimitives.WriteUInt32LittleEndian(man.Record.AsSpan(0x1c), foe.Id); WriteOrder(man, 0x50); }
                continue;
            }
            if (castles.Exists(c => CellsTo(man, c) <= (c.Source.TemplateName == "Замок" ? BribeHome : BribeGate))) { if (ComeOver(man)) home++; }
            else if (alone.Contains(man.Record[3]) && ComeOver(man)) left++;
        }
        if (home > 0) Log($"Оборотни пришли к вам открыто: {home}."); if (left > 0) Log($"Оборотни раскрылись, у их народа не осталось других бойцов: {left}.");
    }

    /// <summary>Asked for by the user, 28.12: the allies of the player leave his turncoats alone, and these leave them. An order of the journal, so that it also works in the maps begun before it.</summary>
    [field: ImageDefault] public bool AlliesSpare { get; private set; }
    public void SetAlliesSpare(bool on) { if (AlliesSpare == on) return; LogOrder("AlliesSpare", null, on ? 1 : 0); AlliesSpare = on; }
    /// <summary>The people know the turncoats for friends: the player's own and, with <see cref="AlliesSpare"/>, his allies (the relation 3 both ways).</summary>
    private bool Befriends(int slot) => slot == Rules.PlayerSlot || AlliesSpare && slot < Diplomacy.Count && Diplomacy.Relations[slot, Rules.PlayerSlot] == 3 && Diplomacy.Relations[Rules.PlayerSlot, slot] == 3;
    /// <summary>The search of <paramref name="owner"/> passes the object by: the player's people do not strike turncoats, a turncoat does not strike them, and the comrades have not understood yet who has just come over.</summary>
    private bool Overlooked(byte owner, SkirmishActor? seeker, SkirmishActor found) => _bribes != null
        && (found.Turncoat && Befriends(owner) || seeker is { Turncoat: true } && Befriends(found.Record[3]) || found.Surprise > 0 && found.FormerOwner == owner);
    /// <summary>The war mask of a step (7C63) without the war between the player's people and the turncoats: they do not ride each other down.</summary>
    private uint StepMask(SkirmishActor actor, uint mask, int left, int top)
    {
        if (_bribes == null) return mask;
        if (actor.Turncoat) { for (int slot = 0; slot < Diplomacy.Count; slot++) if (Befriends(slot)) mask &= ~(1u << slot); return mask; }
        if (!Befriends(actor.Record[3])) return mask;
        int plane = (actor.Record[0x0d] & 3) * Occupancy.Width * Occupancy.Height;
        for (int y = Math.Max(0, top); y < Math.Min(Occupancy.Height, top + actor.Parameters[4]); y++) for (int x = Math.Max(0, left); x < Math.Min(Occupancy.Width, left + actor.Parameters[3]); x++)
            if (Occupancy.Cells[plane + y * Occupancy.Width + x] is not 0 and var id && Find(id) is { Turncoat: true } friend) mask &= ~(1u << friend.Record[3]);
        return mask;
    }
}
