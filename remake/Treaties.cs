using Godot;
namespace Northwind.Remake;

/// <summary>The page «Дары и мир» of the window of the talks (docs/remake.md): the demand of a neighbour, the gifts that make the peace longer and the price of the end of a war. The badge of a demand under the stores.</summary>
public partial class RemakePanel
{
    /// <summary>The gifts the player can send, in gold.</summary>
    public static readonly uint[] Presents = [100, 200, 500, 1000, 2000];
    public Rect2 TalkTabRect(int k) => new(ReturnBox.Position + new Vector2(ReturnBox.Size.X - 460 + k * 178, 12), new Vector2(170, 36));
    public Rect2 TreatyRect(int k) => BribeShareRect(k);
    public Rect2 DemandRect => new(Wide - 680, 96, 226, 34);
    /// <summary>The demands of the player (docs/remake.md, «Ультиматумы игрока»).</summary>
    public Rect2 AskRect(int k) => new(ReturnBox.Position + new Vector2(270 + k * 124, 384), new Vector2(116, 42));
    private int? Demanding => game.Battle.Demanding.Where(s => overlay.Journal.Peoples.Contains(s)).Cast<int?>().FirstOrDefault();
    private bool PressTalkTabs(Vector2 p)
    {
        if (!game.Battle.Rules.Bribes || !game.Battle.Treaties) return false;
        for (int k = 0; k < 2; k++) if (TalkTabRect(k).HasPoint(p)) { overlay.GiftsTab = k == 1; return true; }
        return false;
    }
    private void DrawTalkTabs()
    {
        if (!game.Battle.Rules.Bribes || !game.Battle.Treaties) return;
        Choice(TalkTabRect(0), "Подкуп", !overlay.GiftsTab); Choice(TalkTabRect(1), "Дары и мир", overlay.GiftsTab);
    }
    private static string Minutes(double seconds) => seconds >= 60 ? $"{(int)seconds / 60} мин {(int)seconds % 60:00} с" : $"{Math.Ceiling(seconds):0} с";
    private void PressGifts(Vector2 p)
    {
        var peoples = overlay.BribePeoples; for (int k = 0; k < peoples.Count; k++) if (BribePeopleRect(k).HasPoint(p)) { overlay.BribePeople = peoples[k]; return; }
        var b = game.Battle; int who = overlay.BribePeople; if (!peoples.Contains(who)) return;
        if (b.Demand(who) is not null) { if (TreatyRect(0).HasPoint(p)) overlay.PayDemand(who); return; }
        if (b.Diplomacy.AtWar(b.Rules.PlayerSlot, who)) { if (TreatyRect(0).HasPoint(p)) overlay.BuyPeace(who); return; }
        for (int k = 0; k < Presents.Length; k++) if (TreatyRect(k).HasPoint(p)) { overlay.Present(who, Presents[k]); return; }
        for (int k = 0; k < Skirmish.Asks.Length; k++) if (AskRect(k).HasPoint(p)) { overlay.Ultimatum(who, Skirmish.Asks[k]); return; }
    }
    private void DrawGifts()
    {
        var b = game.Battle; var at = ReturnBox.Position; Write("Дары и мир", at + new Vector2(24, 14), 27, Gold, true);
        var peoples = overlay.BribePeoples; if (peoples.Count == 0) { Write("Вы пока ни с кем не познакомились", at + new Vector2(24, 70), 20, Dim); return; }
        int who = overlay.BribePeople;
        for (int k = 0; k < peoples.Count; k++)
        {
            var r = BribePeopleRect(k); bool on = peoples[k] == who; Box(r, on ? new Color("5a3416") : Well, on || r.HasPoint(Mouse) ? Gold : Edge, on ? 2.5f : 1.5f);
            int sprite = b.ParticipantRecord(peoples[k])[0xb8]; if (sprite <= 31) Cut("hero_portraits", _heroes.Region(0xc3 + sprite - _heroes.FirstSprite), new Rect2(r.Position + new Vector2(5, 5), new Vector2(46, 46)), .92f, Colors.White);
            string name = overlay.Journal.NameOf(peoples[k]); Write(name, r.Position + new Vector2(60, 5), Fit(_bold, name, 20, 160), on ? Gold : Ink, true);
            bool war = b.Diplomacy.AtWar(b.Rules.PlayerSlot, peoples[k]); string state = b.Demand(peoples[k]) is not null ? "требует золота" : war ? "война" : "мир";
            Write(state, r.Position + new Vector2(60, 29), 17, war || state != "мир" ? new Color("ff8f6a") : Dim);
        }
        if (!peoples.Contains(who)) return; float x = at.X + 270, y = at.Y + 62; string them = overlay.Journal.NameOf(who);
        void Line(string text, Color color) { Write(text, new(x, y), 19, color); y += 26; }
        if (b.Demand(who) is { } demand)
        {
            Line($"{them} требует {demand.Gold} золота, иначе война.", Ink); Line($"Осталось: {Minutes(demand.Left)}. Заплатив, вы начинаете мир заново.", Dim);
            bool can = b.Gold >= demand.Gold; var r = TreatyRect(0); Box(r, Well, r.HasPoint(Mouse) ? Gold : Edge, 1.5f);
            Write(can ? $"Заплатить {demand.Gold} золота" : $"Не хватает золота: нужно {demand.Gold}", r.Position + new Vector2(12, 9), 20, can ? Gold : Dim, true);
            return;
        }
        if (b.Diplomacy.AtWar(b.Rules.PlayerSlot, who))
        {
            uint price = b.PeacePrice(who); Line($"С народом «{them}» идёт война.", Ink);
            if (b.RestLeft(who) > 0) Line($"После проигранного похода копит силы ещё {Minutes(b.RestLeft(who))}.", Dim);
            bool can = b.Gold >= price; var r = TreatyRect(0); Box(r, Well, r.HasPoint(Mouse) ? Gold : Edge, 1.5f);
            Write(can ? $"Купить мир за {price} золота" : $"Мир стоит {price} золота, у вас меньше", r.Position + new Vector2(12, 9), 20, can ? Gold : Dim, true);
            Write("Цена растёт с силой его войска.", new(x, TreatyRect(1).Position.Y + 10), 18, Dim); return;
        }
        Line(b.PeaceLeft(who) is { } left ? left > 0 ? $"Мир продлится ещё не меньше {Minutes(left)}." : "Срок мира прошёл: сосед может потребовать дань." : "Мир.", Ink);
        Line("Подарок отодвигает конец мира.", Dim);
        for (int k = 0; k < Presents.Length; k++)
        {
            var r = TreatyRect(k); bool can = b.Gold >= Presents[k]; Box(r, Well, r.HasPoint(Mouse) && can ? Gold : Edge, 1.5f);
            Write($"Подарить {Presents[k]} золота", r.Position + new Vector2(12, 9), 20, can ? Ink : Dim, true);
            Write($"мир +{Skirmish.PresentPeace(Presents[k]) / 60:0} мин", new(r.End.X - 12, r.Position.Y + 9), 19, can ? Gold : Dim, false, true);
        }
        Write("Потребовать: плати или война", new(x, at.Y + 352), 19, Dim, true);
        var asked = b.Asked(who); double wait = b.AskWait(who);
        for (int k = 0; k < Skirmish.Asks.Length; k++)
        {
            var r = AskRect(k); bool can = asked == null && wait <= 0; Box(r, asked?.Gold == Skirmish.Asks[k] ? new Color("5a3416") : Well, can && r.HasPoint(Mouse) ? Gold : Edge, 1.5f);
            string text = $"{Skirmish.Asks[k]} зол."; Write(text, new(r.GetCenter().X - TextWidth(_bold, text, 19) / 2, r.Position.Y + 10), 19, can ? Ink : Dim, true);
        }
        string answer = asked is { } now ? $"Ждём ответа: {Minutes(now.Left)}" : wait > 0 ? $"Снова потребовать можно через {Minutes(wait)}" : "Заплатит, если ваше войско сильнее. Откажет — будет война.";
        Write(answer, new(x, at.Y + 436), 18, asked != null ? Gold : Dim);
    }
    private void DrawDemand()
    {
        if (!overlay.MapActive || overlay.WindowOpen || Demanding is not { } who || game.Battle.Demand(who) is not { } demand) return; var r = DemandRect; bool flash = Time.GetTicksMsec() / 450 % 2 == 0;
        Box(r, new Color("160a05e0"), flash ? RemakeSettings.Bad.Lightened(.3f) : RemakeSettings.Bad, 2); string text = $"{overlay.Journal.NameOf(who)}: {demand.Gold} зол., {Minutes(demand.Left)}";
        Write(text, r.Position + new Vector2(12, 6), Fit(_bold, text, 18, r.Size.X - 20), Ink, true);
        if (r.HasPoint(Mouse)) { const string how = "Требует золота, иначе война. Щелчок: окно «Дары и мир»"; var hint = new Rect2(r.Position.X, r.End.Y + 6, TextWidth(_font, how, 18) + 28, 36); Box(hint, new Color("160a05f0"), Bronze, 2); Write(how, hint.Position + new Vector2(14, 6), 18, Ink); }
    }
    private bool PressDemand(Vector2 p) { if (Demanding is not { } who || !DemandRect.HasPoint(p)) return false; overlay.ShowGifts(who); return true; }
    private bool CoversDemand(Vector2 p) => Demanding is not null && DemandRect.HasPoint(p);
}
public partial class RemakeOverlay
{
    /// <summary>The window of the talks shows the page «Дары и мир».</summary>
    public bool GiftsTab { get; set; }
    public void ShowGifts(int people) { ShowBribe(true); if (!BribeOpen) return; GiftsTab = true; BribePeople = people; }
    public bool PayDemand(int people)
    {
        var b = game.Battle; if (b.Demand(people) is not { } demand) return false; if (b.Gold < demand.Gold) { Tell("Не хватает золота"); return false; }
        if (!b.PayDemand(people)) return false; game.InterfaceSound(SkirmishMain.OrderSound); Tell($"Заплачено {demand.Gold} золота: мир начат заново"); return true;
    }
    public bool BuyPeace(int people)
    {
        var b = game.Battle; uint price = b.PeacePrice(people); if (b.Gold < price) { Tell("Не хватает золота"); return false; }
        if (!b.BuyPeace(people)) return false; game.InterfaceSound(SkirmishMain.OrderSound); Tell($"Мир куплен за {price} золота"); return true;
    }
    public bool Ultimatum(int people, uint gold)
    {
        var b = game.Battle; if (b.Asked(people) != null || b.AskWait(people) > 0) { Tell("Ответа ещё ждём"); return false; }
        if (!b.Ultimatum(people, gold)) return false; game.InterfaceSound(SkirmishMain.OrderSound); Tell($"{Journal.NameOf(people)}: «Плати {gold} золота, или война». Ответ через {Skirmish.AnswerTime:0} с"); return true;
    }
    public bool Present(int people, uint gold)
    {
        var b = game.Battle; if (b.Gold < gold) { Tell("Не хватает золота"); return false; }
        if (!b.Present(people, gold)) return false; game.InterfaceSound(SkirmishMain.OrderSound); Tell($"Подарок отправлен: {gold} золота"); return true;
    }
    private Skirmish? _treatiesOf; private HashSet<int> _demands = []; private int[] _waves = [], _paid = [], _refused = [];
    /// <summary>A new demand and a lost march of a neighbour are told over the small map.</summary>
    private void TickTreaties()
    {
        var b = game.Battle; bool first = _treatiesOf != b; _treatiesOf = b;
        var now = b.Demanding.ToHashSet(); var waves = Enumerable.Range(0, 16).Select(b.WavesLost).ToArray(); var paid = Enumerable.Range(0, 16).Select(b.AskPaid).ToArray(); var refused = Enumerable.Range(0, 16).Select(b.AskRefused).ToArray();
        if (!first)
        {
            foreach (int slot in now.Except(_demands)) if (b.Demand(slot) is { } d) Alerts.Say($"{Journal.NameOf(slot)}: «Плати {d.Gold} золота, или война». Окно «Дары и мир»", HomeOf(slot), true);
            for (int s = 0; s < waves.Length && s < _waves.Length; s++) if (waves[s] > _waves[s]) Alerts.Say($"{Journal.NameOf(s)}: войско разбито, он копит силы", HomeOf(s), false);
            for (int s = 0; s < paid.Length && s < _paid.Length; s++) if (paid[s] > _paid[s]) Alerts.Say($"{Journal.NameOf(s)} заплатил по вашему требованию", HomeOf(s), false);
            for (int s = 0; s < refused.Length && s < _refused.Length; s++) if (refused[s] > _refused[s]) Alerts.Say($"{Journal.NameOf(s)} отказался платить: война", HomeOf(s), true);
        }
        _demands = now; _waves = waves; _paid = paid; _refused = refused;
    }
    private Vector2 HomeOf(int slot) => game.Battle.Actors.Where(a => a.Alive && a.Structure && a.Record[3] == slot).OrderBy(a => a.Source.TemplateName == "Замок" ? 0 : 1).ThenBy(a => a.Id).Select(a => a.Position).FirstOrDefault(game.Battle.PlayerCastle.Position);
}
public partial class RemakeOverlay
{
    /// <summary>A click on the badge of the discontent: the feast (docs/remake.md, «Праздник»).</summary>
    public bool Feast()
    {
        var b = game.Battle; if (!b.Feasts) return false;
        if (b.FeastWait > 0) { Tell($"Следующий праздник через {Math.Ceiling(b.FeastWait / 60):0} мин"); return false; }
        if (b.Gold < b.FeastPrice) { Tell($"На праздник нужно {b.FeastPrice} золота"); return false; }
        uint price = b.FeastPrice; if (!b.Feast()) return false; game.InterfaceSound(SkirmishMain.OrderSound); Tell($"Праздник: −{price} золота, недовольство меньше"); return true;
    }
}
