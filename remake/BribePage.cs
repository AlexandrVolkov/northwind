using Godot;
namespace Northwind.Remake;

/// <summary>The window «Подкуп» (docs/remake.md): the people, the share of its army, who goes over and for how much; the masks and the icon of the turncoats.</summary>
public partial class RemakePanel
{
    /// <summary>The shares a people is offered.</summary>
    public static readonly int[] BribeShares = [10, 20, 30, 40, 50];
    /// <summary>«Подкупить» under «Дипломатия» while the windows of the talks are open.</summary>
    public Rect2 BribeButton => new(118, 54, 170, 42);
    /// <summary>The same way in from the page «Народы» of the journal.</summary>
    public Rect2 BribeEntry => new(ReturnBox.Position + new Vector2(204, 506), new Vector2(150, 38));
    public bool BribeOffered => game.ReadyToPlay && game.Battle.Rules.Bribes && !game.Battle.Paused && !game.Hud.MenuOpen && !game.CampaignMapOpen && game.Messages is { Open: true } && !overlay.WindowOpen;
    public Rect2 BribePeopleRect(int k) => new(ReturnBox.Position + new Vector2(24, 62 + k * 62), new Vector2(228, 56));
    public Rect2 BribeShareRect(int k) => new(ReturnBox.Position + new Vector2(270, 90 + k * 50), new Vector2(490, 44));
    public Rect2 PayRect => new(ReturnBox.End - new Vector2(224, 60), new Vector2(200, 42));
    /// <summary>The icon of the turncoats over the alarm.</summary>
    public Rect2 TurncoatRect => new(8, 530, 66, 50);
    private bool HasTurncoats => game.Battle.Turncoats.Any();

    private void PressBribe(Vector2 p)
    {
        if (PressTalkTabs(p)) return; if (overlay.GiftsTab || !game.Battle.Rules.Bribes) { PressGifts(p); return; }
        var peoples = overlay.BribePeoples; for (int k = 0; k < peoples.Count; k++) if (BribePeopleRect(k).HasPoint(p)) { overlay.BribePeople = peoples[k]; return; }
        for (int k = 0; k < BribeShares.Length; k++) if (BribeShareRect(k).HasPoint(p)) { overlay.BribeShare = BribeShares[k]; return; }
        if (PayRect.HasPoint(p)) overlay.Pay();
    }
    private static string Men(int n) => (n % 10, n % 100) switch { (1, not 11) => $"{n} боец", (>= 2 and <= 4, < 12 or > 14) => $"{n} бойца", _ => $"{n} бойцов" };
    private void DrawBribe()
    {
        if (BribeOffered) { Box(BribeButton, new Color("2c1408"), Bronze, 3); Choice(BribeButton, "Подкупить", false); }
        if (!overlay.BribeOpen || !overlay.MapActive) return;
        if (overlay.GiftsTab || !game.Battle.Rules.Bribes) { DrawBox(); DrawTalkTabs(); DrawGifts(); Write("Esc", new(ReturnBox.End.X - 24, ReturnBox.Position.Y + 18), 20, Dim, false, true); return; }
        DrawBox(); DrawTalkTabs(); var b = game.Battle; var at = ReturnBox.Position; Write("Подкуп", at + new Vector2(24, 14), 27, Gold, true); Write("Esc", new(ReturnBox.End.X - 24, at.Y + 18), 20, Dim, false, true);
        var peoples = overlay.BribePeoples; if (peoples.Count == 0) { Write("Вы пока ни с кем не познакомились", at + new Vector2(24, 70), 20, Dim); return; }
        int who = overlay.BribePeople;
        for (int k = 0; k < peoples.Count; k++)
        {
            var r = BribePeopleRect(k); bool on = peoples[k] == who; int army = b.ArmyOf(peoples[k]).Count; Box(r, on ? new Color("5a3416") : Well, on || r.HasPoint(Mouse) ? Gold : Edge, on ? 2.5f : 1.5f);
            int sprite = b.ParticipantRecord(peoples[k])[0xb8]; if (sprite <= 31) Cut("hero_portraits", _heroes.Region(0xc3 + sprite - _heroes.FirstSprite), new Rect2(r.Position + new Vector2(5, 5), new Vector2(46, 46)), .92f, Colors.White);
            string name = overlay.Journal.NameOf(peoples[k]); Write(name, r.Position + new Vector2(60, 5), Fit(_bold, name, 20, 160), on ? Gold : Ink, true); Write(army == 0 ? "войска нет" : Men(army), r.Position + new Vector2(60, 29), 17, Dim);
        }
        var men = b.ArmyOf(who); int bought = men.Count(a => a.Turncoat); float x = at.X + 270; Write("Доля", new(x + 12, at.Y + 62), 18, Dim); Write("Кто перейдёт", new(x + 90, at.Y + 62), 18, Dim); Write("Цена, золото", new(x + 478, at.Y + 62), 18, Dim, false, true);
        var chosen = b.OfferBribe(who, overlay.BribeShare); int most = 0;
        for (int k = 0; k < BribeShares.Length; k++)
        {
            var r = BribeShareRect(k); var offer = b.OfferBribe(who, BribeShares[k]); bool on = BribeShares[k] == overlay.BribeShare, some = offer.Men.Count > most, dear = offer.Gold > b.Gold; most = Math.Max(most, offer.Men.Count);
            Box(r, on ? new Color("5a3416") : Well, on || r.HasPoint(Mouse) ? Gold : Edge, on ? 2.5f : 1.5f); Write($"{BribeShares[k]} %", r.Position + new Vector2(12, 8), 21, on ? Gold : some ? Ink : Dim, true);
            string kinds = offer.Men.Count == 0 ? "никого" : string.Join(", ", offer.Men.GroupBy(a => a.Source.TemplateName).OrderByDescending(g => g.Count()).Select(g => $"{g.Key.ToLowerInvariant()} {g.Count()}")); Write(kinds, r.Position + new Vector2(90, 9), Fit(_font, kinds, 19, 290), some ? Ink : Dim);
            if (offer.Men.Count > 0) Write(offer.Gold.ToString("N0", Numbers), new(r.End.X - 12, r.Position.Y + 8), 21, dear ? new Color("ff8f6a") : Gold, true, true);
        }
        // Why it costs so much.
        float y = at.Y + 348; void Reason(string text, int share, bool each = true) { Write(text, new(x, y), 18, Ink); Write($"{(share > 0 ? "+" : "−")}{Math.Abs(share)} %{(each ? " каждый" : "")}", new(x + 478, y), 18, share > 0 ? new Color("ff8f6a") : new Color("a9dc7a"), true, true); y += 24; }
        Write("Почему такая цена", new(x, y), 19, Dim, true); y += 26;
        if (chosen.Men.Count == 0) Write(men.Count == 0 ? "Подкупать некого." : bought > 0 ? "Больше половины войска подкупить нельзя." : "Войско слишком мало.", new(x, y), 18, Ink);
        else
        {
            Write("Основа: тройная цена найма бойца", new(x, y), 18, Ink); y += 24;
            if (b.CannotPay(who)) Reason("Народу нечем платить жалованье", Skirmish.BribeUnpaid, false); if (b.BribesOf(who) is > 0 and var times) Reason($"Вы уже подкупали этот народ: {times}", Skirmish.BribeAgain * times, false);
            if (chosen.Men.Count(b.Watched) is > 0 and var near) Reason($"Рядом предводитель или замок: {Men(near)}", Skirmish.BribeWatched); if (chosen.Men.Count(a => a.Health * 2 < a.MaxHealth) is > 0 and var hurt) Reason($"Ранены больше чем наполовину: {Men(hurt)}", Skirmish.BribeHurt);
        }
        if (bought > 0) Write($"Уже подкуплено: {Men(bought)}", new(at.X + 24, ReturnBox.End.Y - 72), 18, Gold); Write("Их предводитель об этом не узнает.", new(at.X + 24, ReturnBox.End.Y - 46), 18, Dim);
        bool can = chosen.Men.Count > 0 && chosen.Gold <= b.Gold; Choice(PayRect, chosen.Men.Count == 0 ? "Некого" : can ? "Заплатить" : "Мало золота", can);
    }
    private void DrawTurncoats()
    {
        var men = game.Battle.Turncoats.ToList(); if (men.Count == 0) return; bool on = game.Selection.Count > 0 && game.Selection.All(id => game.Battle.Find(id) is { Turncoat: true }), over = TurncoatRect.HasPoint(Mouse);
        Box(TurncoatRect, on ? new Color("5a3416") : Well, on || over ? Gold : Bronze, on ? 3 : 2); RemakeOverlay.DrawMask(this, ToScreen(TurncoatRect.GetCenter() - new Vector2(0, 5)), 40 * Unit); Write(men.Count.ToString(), TurncoatRect.End - new Vector2(5, 25), 20, Gold, true, true, true);
        if (over) Write(on ? "Оборотни: показать на карте" : "Оборотни: выбрать всех", new(152, TurncoatRect.Position.Y + 12), 19, Ink, true, false, true);
    }
}
public partial class RemakeOverlay
{
    /// <summary>The window «Подкуп» is open.</summary>
    public bool BribeOpen { get; private set; }
    public int BribePeople { get; set; } = -1;
    public int BribeShare { get; set; } = 10;
    private bool _leaveTalks;
    /// <summary>The peoples the player knows, those with an army first; as many as the window holds.</summary>
    public List<int> BribePeoples => [.. Journal.Peoples.OrderBy(p => game.Battle.ArmyOf(p).Count == 0).Take(7)];
    public void ShowBribe(bool open)
    {
        SettingsPage = null; ReturnList = null; JournalPage = null; TrekOpen = false; BribeOpen = open && (game.Battle.Rules.Bribes || game.Battle.Treaties); if (!BribeOpen) return; if (!game.Battle.Rules.Bribes) GiftsTab = true;
        if (game.Messages is { Open: true }) _leaveTalks = true;   // the windows of the talks close as by Esc
        var peoples = BribePeoples; if (!peoples.Contains(BribePeople)) BribePeople = peoples.Count > 0 ? peoples[0] : -1;
    }
    private void LeaveTalks() { if (!_leaveTalks) return; if (game.Messages is { Open: true }) game.HeldKey = 1; else { game.HeldKey = 0; _leaveTalks = false; } }
    public bool Pay()
    {
        var offer = game.Battle.OfferBribe(BribePeople, BribeShare); if (offer.Men.Count == 0 || offer.Gold > game.Battle.Gold) { Tell(offer.Men.Count == 0 ? "Подкупать некого" : "Не хватает золота"); return false; }
        if (!game.Battle.Bribe(BribePeople, BribeShare)) return false;
        ShowBribe(false); game.InterfaceSound(SkirmishMain.OrderSound); Tell($"Подкуплено бойцов: {offer.Men.Count}. Враг ничего не знает"); return true;
    }
    /// <summary>The turncoats become the selection. They are no squad: the numbers of the squads on them belong to their people.</summary>
    public bool SelectTurncoats(IEnumerable<uint>? some = null)
    {
        var ids = (some ?? game.Battle.Turncoats.Select(a => a.Id)).ToList(); if (ids.Count == 0) return false;
        game.CancelOrder(); game.SelectOne(ids[0]); game.Selection.UnionWith(ids); return true;
    }
    private uint _shownTurncoat;
    /// <summary>The icon: selects them all, then shows one after another.</summary>
    public void PressTurncoats()
    {
        var men = game.Battle.Turncoats.ToList(); if (men.Count == 0) return;
        if (!game.Selection.SetEquals(men.Select(a => a.Id))) { SelectTurncoats(); _shownTurncoat = 0; return; }
        var next = men[(men.FindIndex(a => a.Id == _shownTurncoat) + 1) % men.Count]; _shownTurncoat = next.Id; game.FocusWorld(next.Position);
    }
    private void DrawMasks(Rect2 view) { foreach (var a in game.Battle.Turncoats) if (view.HasPoint(a.Position)) DrawMask(this, a.Position + Motion.Of(a) - new Vector2(0, 32), 17); }
    /// <summary>A half mask with two eyes, <paramref name="wide"/> from side to side.</summary>
    public static void DrawMask(CanvasItem on, Vector2 at, float wide)
    {
        float u = wide / 20; Vector2[] face = [.. new[] { new Vector2(-10, -4), new(-6, -5.5f), new(0, -3.5f), new(6, -5.5f), new(10, -4), new(9, 1), new(6, 4.5f), new(3, 4), new(0, 1.5f), new(-3, 4), new(-6, 4.5f), new(-9, 1) }.Select(v => at + v * u)];
        on.DrawPolyline([.. face, face[0]], new Color(0, 0, 0, .85f), 3.4f * u, true); on.DrawColoredPolygon(face, new Color("7a2fa0")); on.DrawPolyline([.. face, face[0]], new Color("ffd36b"), 1.2f * u, true);
        foreach (int side in new[] { -1, 1 }) on.DrawColoredPolygon([.. new[] { new Vector2(1.6f, -.2f), new(4.6f, -2.4f), new(7.2f, -1.4f), new(4.6f, 1.2f) }.Select(v => at + new Vector2(v.X * side, v.Y) * u)], new Color("fff3cf"));
    }
}
