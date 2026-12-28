using Godot;
namespace Northwind.Remake;

/// <summary>A button of the row of skills over the command card: the men of the selection who have the skill, how many of them can use it now, the least of what is left to wait.</summary>
public sealed record SkillButton(SkillKind Kind, string Key, List<SkirmishActor> Men, bool Known, int Ready, int Working, double Wait, double Pause, bool Auto, bool Armed, bool Choice = false);

/// <summary>The skills of the troops in the remake (docs/remake.md, «Умения войск»): the buttons of the selected men and the page of the lessons in the house that trains them.</summary>
public sealed partial class RemakeCommands
{
    private const int LessonPage = 2;
    /// <summary>The skill whose place or machine the next click on the map shows.</summary>
    public SkillKind? Aiming { get => _aiming is { } kind && Skills().Exists(b => b.Kind == kind && b.Known) ? kind : null; set => _aiming = value; }
    private SkillKind? _aiming;

    private static string Wish(SkillKind kind) => kind switch { SkillKind.Shields or SkillKind.FieldRepair => "Q", SkillKind.Volley => "D", SkillKind.HeavyBlow => "X", SkillKind.BurningGround => "Z", SkillKind.Grapeshot => "Y", SkillKind.PiercingBolt => "O", >= SkillKind.Inspire => "Q", _ => "" };
    public List<SkillButton> Skills()
    {
        var b = game.Battle; var row = new List<SkillButton>(); if (!b.Rules.Skills) return row; var own = Own(); if (own.Count == 0) return row; HashSet<string>? taken = null;
        var leader = b.Rules.HeroSkills ? own.FindAll(a => a.Hero) : [];
        if (leader.Count > 0 && b.CanChooseGift) foreach (var gift in Skirmish.Gifts) row.Add(new(gift, "", leader, false, 1, 0, 0, 1, false, false, true));   // one of the three, for the whole campaign
        foreach (var kind in own.SelectMany(Skirmish.SkillsOf).Concat(leader.Count > 0 && b.Gift is { } chosen ? [chosen] : []).Distinct().Order())
        {
            var men = own.Where(a => Skirmish.HasSkill(a, kind)).ToList(); bool known = b.HasLearned(b.Rules.PlayerSlot, kind); string key = "";
            if (!Skirmish.SkillPassive(kind))
            {   // the letters of the card, of the whole game and those promised to other buttons stay theirs
                taken ??= [.. Card().Select(c => c.Key), KeySettings.Letter("F"), KeySettings.Letter("L"), KeySettings.Letter("T")];
                key = new[] { Wish(kind) }.Concat("QDXZYOJNHKV".Select(c => c.ToString())).FirstOrDefault(k => !taken.Contains(k) && KeySettings.Everywhere((Key)k[0]) == null) ?? ""; taken.Add(key);
            }
            var waiting = men.Where(a => a.SkillWait > 0).ToList(); int ready = men.Count(a => b.SkillReady(a, kind)); var next = waiting.MinBy(a => a.SkillWait);
            row.Add(new(kind, key, men, known, ready, men.Count(a => a.SkillLeft > 0), ready > 0 || next == null ? 0 : next.SkillWait, next == null ? 1 : Math.Max(1, game.Battle.SkillPause(kind, Skirmish.SkillRank(next))),
                Skirmish.SkillHasAuto(kind) && men.TrueForAll(a => !a.SkillByOrder), _aiming == kind || men.Exists(a => a.SkillAsked)));
        }
        return row;
    }
    /// <summary>The left button and the key use the skill, the right button leaves it to the men or takes it back.</summary>
    public bool PressSkill(SkillButton button, bool auto = false)
    {
        if (button.Choice) { if (auto || !game.Battle.ChooseGift(button.Kind)) return false; game.InterfaceSound(SkirmishMain.OrderSound); return true; }
        var ids = button.Men.Select(a => a.Id).ToArray(); if (!button.Known) return false;
        if (auto) { if (!game.Battle.SetSkillAuto(ids, button.Kind, !button.Auto)) return false; game.InterfaceSound(SkirmishMain.OrderSound); return true; }
        if (Skirmish.SkillPassive(button.Kind) || button.Ready == 0) return false;
        if (Skirmish.SkillAims(button.Kind)) { game.CancelOrder(); _aiming = _aiming == button.Kind ? null : button.Kind; return true; }
        if (game.Battle.UseSkill(ids, button.Kind) == 0) return false; game.InterfaceSound(SkirmishMain.OrderSound); return true;
    }
    /// <summary>The click after a skill that asks for a place: null when all went well, else what is wrong.</summary>
    public string? AimAt(Vector2I cell, SkirmishActor? under)
    {
        if (Aiming is not { } kind) return null; var ids = game.Selection.ToArray();
        if (kind == SkillKind.FieldRepair && (under == null || !Skirmish.Mendable(under))) return "Укажите свою повреждённую катапульту или баллисту";
        if (kind == SkillKind.BurningGround && !game.Explored(cell)) return "Это место ещё не разведано";
        _aiming = null; return game.Battle.UseSkill(ids, kind, cell, under?.Id ?? 0) > 0 ? null : "Сейчас некому: умение ещё не готово";
    }

    /// <summary>What the chosen house teaches, whether or not its people can use it yet.</summary>
    public static List<SkillKind> Lessons(SkirmishActor house) => [.. Enumerable.Range(0, Skirmish.SkillKinds).Select(k => (SkillKind)k).Where(k => Skirmish.Teaches(house, k) && (k != SkillKind.Rage || house.Source.TemplateFile == "ARMY__01.DAT"))];
    /// <summary>The way to the lessons, in the first free place but the eighth (the improvement of the house); on their page nothing else.</summary>
    private void AddLessons(List<RemakeCommand> card)
    {
        var b = game.Battle; if (!b.Rules.Skills || Single is not { Alive: true, Team: 0, Structure: true, ConstructionRemaining: <= 0 } house || Lessons(house) is not { Count: > 0 } kinds) return;
        if (_pageOf != house.Id) { _pageOf = house.Id; _page = 0; }
        if (_page != LessonPage)
        {
            int at = Enumerable.Range(0, Cells).Where(k => k is not (8 or 9 or 13 or 14)).FirstOrDefault(k => card.TrueForAll(c => c.Cell != k), -1); if (at < 0) return;
            card.Add(new(at, Grid[at].ToString(), Skirmish.LessonOf(house) is { } now ? $"Умения войск, изучается: {Skirmish.SkillName(now)}" : "Умения войск", null, null, true, house.LessonDone > 0 && Skirmish.LessonOf(house) != null, Page: LessonPage)); return;
        }
        card.Clear(); int me = b.Rules.PlayerSlot;
        for (int cell = 0; cell < kinds.Count; cell++)
        {
            var kind = kinds[cell]; bool here = Skirmish.LessonOf(house) == kind; string why = b.HasLearned(me, kind) ? "Изучено" : here ? "" : b.Learning(me, kind) ? "Уже изучается" : Skirmish.LessonOf(house) != null ? "Здесь уже идёт изучение"
                : !b.KnowsSkill(me, kind) ? $"Сначала {Skirmish.Gender(Skirmish.SkillOwner(kind), ("нужен", "нужна", "нужны"))} {Skirmish.SkillOwner(kind).ToLower()}" : b.MissingResources(Skirmish.SkillPrice(kind));
            card.Add(new(cell, Grid[cell].ToString(), here ? $"{Skirmish.SkillName(kind)}: изучается, нажмите для отмены" : Skirmish.SkillName(kind), null, null, why == "", here, Lesson: kind, Why: why));
        }
        card.Add(new(10, "Z", "Назад", null, null, true, false, Page: 0));
    }
    private bool PressLesson(SkillKind kind)
    {
        if (Single is not { } house || !(Skirmish.LessonOf(house) == kind ? game.Battle.CancelLesson(house) : game.Battle.Learn(house, kind))) return false; game.InterfaceSound(SkirmishMain.OrderSound); return true;
    }
}
