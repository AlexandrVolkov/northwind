using Godot;
namespace Northwind.Remake;

/// <summary>The adviser (№ 64): one plain reason why the settlement does not grow, and what to do about it. A click puts this advice away till the end of the map; the page «Помощь» switches all of it off.</summary>
public partial class RemakePanel
{
    public sealed record Advice(string Id, string Title, string Why, string Do);
    private readonly HashSet<string> _putAway = []; private Skirmish? _advised; private (long Next, Advice? Now, string Id, double Since) _advice;
    private const uint FewGoods = 150; private const double Lasting = 6;
    public Rect2 AdviceRect => new(Wide - 268, Unrest() != null && !UnrestRect.HasPoint(Mouse) ? 98 : 58, 256, 34);
    /// <summary>The first thing that holds the settlement back; null when all is well.</summary>
    public Advice? Reason()
    {
        var b = game.Battle; if (!b.HasPlayer || b.PlayerCastle is not { Alive: true, Team: 0 } || b.Outcome != "") return null; var own = b.Actors.Where(a => a is { Team: 0, Alive: true }).ToList(); bool Stands(Func<SkirmishActor, bool> kind) => own.Any(a => a.Structure && a.ConstructionRemaining <= 0 && kind(a)); bool Begun(string name) => own.Any(a => a.Source.TemplateName == name);
        var people = b.Population; int workers = own.Count(a => a.Worker); var all = new List<Advice>();
        if (b.FreePeople == 0 && people.Used >= b.PeopleLimit) all.Add(new("room", "Поселению тесно", $"Занято {people.Used} мест из {b.PeopleLimit}, новые люди не придут.", "Постройте ферму (+10 мест) или ставьте здания шире."));
        else if (b.FreePeople == 0) { uint more = 32 - people.FarmSupport % 32; all.Add(new("people", "Нет свободных людей", $"Новый приходит раз в {OriginalPopulationRules.GrowthPeriod(people.FarmSupport) / (2.0 * b.Rules.TicksPerSecond):0} с.", people.FarmSupport < 96 ? $"Чаще станет, когда ферм будет больше на {(more + 9) / 10}." : "Быстрее уже не бывает, подождите.")); }
        if (workers == 0) all.Add(new("workers", "Нет рабочих", "Некому добывать руду и рубить лес.", "Закажите рабочих в замке."));
        else
        {
            foreach (var (ore, stock, word) in new[] { ((byte)2, b.Metal, "Металл"), ((byte)1, b.Gold, "Золото") })
            {
                if (stock >= FewGoods) continue; var mines = own.Where(a => a.Structure && a.ConstructionRemaining <= 0 && Skirmish.IsMine(a) && a.Record[0x23] == ore && Foreman.Stock(a) > 0).ToList();
                if (mines.Count == 0) { if (!own.Any(a => Skirmish.IsMine(a) && a.ConstructionRemaining > 0)) all.Add(new("mine" + ore, $"{word} не добывается", "Нет шахты, в которой осталась руда.", $"Постройте шахту там, где под ней {word.ToLower()}.")); }
                else if (mines.TrueForAll(m => Foreman.Hands(b, m) == 0)) all.Add(new("hands" + ore, $"{word} не добывается", "Шахта есть, но в ней никто не работает.", "Пошлите в неё рабочих правой кнопкой."));
            }
            if (b.Wood < FewGoods)
            {
                if (!Begun("Лесопилка")) all.Add(new("mill", "Дерево не добывается", "Лесопилки нет, рубить лес некуда.", "Постройте лесопилку рядом с лесом."));
                else if (Stands(a => a.Source.TemplateName == "Лесопилка") && !own.Any(a => a.Worker && a.LastJob is { Kind: WorkerJobKind.Timber } && !Foreman.Idle(a))) all.Add(new("timber", "Дерево не добывается", "Лесопилка есть, но никто не рубит лес.", "Пошлите рабочих в лес правой кнопкой."));
            }
        }
        return all.Find(a => !_putAway.Contains(a.Id));
    }
    /// <summary>What the badge shows: a reason that has lasted a few seconds.</summary>
    public Advice? Advised()
    {
        var b = game.Battle; if (_advised != b) { _advised = b; _putAway.Clear(); _advice = default; } if (!RemakeSettings.On("adviser")) return null;
        if (b.UpdatesRun >= _advice.Next || _advice.Now != null && _putAway.Contains(_advice.Now.Id)) { var now = Reason(); string id = now?.Id ?? ""; _advice = (b.UpdatesRun + 9, now, id, id == _advice.Id ? _advice.Since : b.Elapsed); }
        return _advice.Now != null && b.Elapsed - _advice.Since >= Lasting ? _advice.Now : null;
    }
    private bool PressAdvice(Vector2 p) { if (!AdviceRect.HasPoint(p) || Advised() is not { } advice) return false; _putAway.Add(advice.Id); overlay.Tell("Совет убран до конца карты"); return true; }
    private void DrawAdvice()
    {
        if (!overlay.MapActive || overlay.WindowOpen || Advised() is not { } advice) return; var r = AdviceRect; bool over = r.HasPoint(Mouse); Box(r, new Color("160a05e0"), over ? Gold : Bronze, 2); var c = ToScreen(r.Position + new Vector2(19, 15)); float u = Unit;
        DrawCircle(c, 8 * u, Gold, true, -1, true); DrawRect(new Rect2(c + new Vector2(-4, 8) * u, new Vector2(8, 5) * u), new Color("c9a877")); Write(advice.Title, r.Position + new Vector2(40, 6), Fit(_bold, advice.Title, 18, r.Size.X - 50), Ink, true); if (!over) return;
        const string how = "Щелчок: убрать совет"; float width = new[] { advice.Why, advice.Do, how }.Max(t => TextWidth(_font, t, 18)) + 28; var hint = new Rect2(Wide - 12 - width, r.End.Y + 6, width, 84);
        Box(hint, new Color("160a05f4"), Bronze, 2); Write(advice.Why, hint.Position + new Vector2(14, 6), 18, Ink); Write(advice.Do, hint.Position + new Vector2(14, 30), 18, Gold); Write(how, hint.Position + new Vector2(14, 55), 17, Dim);
    }
}
