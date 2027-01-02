using Godot;
namespace Northwind.Remake;

/// <summary>A button of the command card 5×3: the picture is a button of the original (<see cref="Slot"/>) or the portrait of what is made (<see cref="Item"/>).</summary>
public sealed record RemakeCommand(int Cell, string Key, string Label, InterfaceSlot? Slot, SkirmishMain.BuildItem? Item, bool Enabled, bool Armed, bool Mending = false, TowerKind Tower = TowerKind.Plain, bool Patrol = false, bool Repeat = false, bool Hold = false, bool Smithy = false, UpgradeKind? Upgrade = null, int Page = -1, string Why = "", UnitAct Act = UnitAct.None, byte? Research = null, GradeAct Grade = GradeAct.None, SkillKind? Lesson = null, WorkerCraft Craft = WorkerCraft.None);
/// <summary>What the remake itself does with the selected units.</summary>
public enum UnitAct { None, Heal, Veterans, Wounded, Trek, Together, Retreat, Form, LabPace, LabMore, LabLess, Stay, Walk, Home, Strike }

/// <summary>The command card of the selection: the same orders as on the panel of the port, laid out like in StarCraft II: units have a letter per order, buildings a grid of letters. Pressing a button gives the order of the port.</summary>
public sealed partial class RemakeCommands(SkirmishMain game, Producers producers)
{
    public const int Cells = 15;
    /// <summary>The letters of the grid by the cell.</summary>
    public const string Grid = "QWERTASDFGZXCVB";

    /// <summary>The next click on the map is the far end of a patrol: the tool of the port is «Идти».</summary>
    public bool PatrolArmed { get => _patrol && game.PendingOrder == 2; private set => _patrol = value; }
    private bool _patrol;
    /// <summary>The next click on the map is the place of the retreat or the front of the squad: the tool of the port is «Идти» again.</summary>
    public UnitAct Aim { get => game.PendingOrder == 2 ? _aim : UnitAct.None; private set => _aim = value; }
    private UnitAct _aim;
    /// <summary>The window «В поход».</summary>
    public Action? OpenTrek { get; set; }
    /// <summary>The line over the panel.</summary>
    public Action<string>? Tell { get; set; }
    /// <summary>The tool in the hand that places a building or a line, and the producer it belongs to: it is taken again after every building.</summary>
    public (Action Start, uint Producer)? LastPlacement { get; private set; }
    public void ForgetPlacement() => LastPlacement = null;

    private SkirmishActor? Single => game.Selection.Count == 1 ? game.Battle.Find(game.Selection.Single()) : null;
    private SkirmishActor? First => game.Battle.Actors.FirstOrDefault(a => game.Selection.Contains(a.Id));

    public List<RemakeCommand> Card()
    {
        var card = new List<RemakeCommand>(); if (Turncoats().Count > 0) return TurncoatCard();
        foreach (var slot in game.Hud.Commands())
            if (slot is { Present: true, Button: not null, Mode: not 7 } && !(slot.Label == "Ремонт" && Single is { } fence && game.Battle.Unmendable(fence)) && !(slot.Mode == 9 && Single is { } room && (room.Smithy || game.Battle.QuickLab)) && Place(slot) is { } at)   // 7 «Выбор» only opens the list, which the card shows at once
                card.Add(new(at.Cell, at.Key, slot.Label, slot, null, true, (game.PendingOrder, slot.Mode) is (2, 1) or (3, 2) or (4, 4) or (6, 6) or (8, 8) && !(slot.Mode == 1 && (PatrolArmed || Aim != UnitAct.None)) || slot.Mode == 5 && game.PlacingLeader));
        if (card.Find(c => c is { Key: "M", Slot.Mode: 1 }) is { } walk && card.Exists(c => c.Key == "A")) card.Add(walk with { Cell = 3, Key = "P", Label = "Патруль", Armed = PatrolArmed, Patrol = true });
        if (card.Find(c => c is { Key: "S", Slot: not null }) is { } stand && Soldiers() is { Count: > 0 } men) card.Add(stand with { Cell = 2, Key = "H", Label = "Держать позицию", Armed = men.TrueForAll(a => a.Holding), Hold = true });
        var own = Own(); void Extra(int at, string key, string label, UnitAct act, bool enabled, bool armed = false) { if (card.TrueForAll(c => c.Cell != at)) card.Add(new(at, key, label, null, null, enabled, armed, Act: act)); }
        if (own.Count > 0)
        {
            int hurt = own.Count(Hurt); if (game.Battle.PlayerCastle is { Alive: true }) Extra(8, "R", hurt > 0 ? $"Отвести раненых к замку: {hurt}" : "Отвести раненых: их нет", UnitAct.Heal, hurt > 0);
            if (game.Battle.CampaignPlace != null && game.Battle.Hero is { Alive: true }) Extra(14, "U", "В поход", UnitAct.Trek, true);
            if (game.Battle.Rules.PaceTogether && Soldiers() is { Count: > 1 } squad) { bool pace = InStep(squad); Extra(7, "L", pace ? "Идут вместе, шагом самого медленного" : "Идти вместе", UnitAct.Together, true, pace); }
            if (Soldiers().Count > 0 && card.Exists(c => c is { Key: "M", Slot.Mode: 1 })) { if (game.Battle.Rules.Retreats) Extra(9, "T", "Отступить: на удары не отвечать", UnitAct.Retreat, true, Aim == UnitAct.Retreat); if (own.Count > 1) Extra(6, "F", "Построиться лицом к месту щелчка", UnitAct.Form, true, Aim == UnitAct.Form); }
            if (own.Count > 1) { int old = own.Count(Veteran); Extra(12, "E", $"Выбрать опытных: {old}", UnitAct.Veterans, old > 0); Extra(13, "W", $"Выбрать раненых: {hurt}", UnitAct.Wounded, hurt > 0); }
        }
        if (Single is { Alive: true, ConstructionRemaining: <= 0 } producer && CanList(producer))
        {
            int cell = 0;
            foreach (var item in game.BuildItems().Take(10))
                card.Add(new(cell, Grid[cell++].ToString(), item.Template.Name, null, item, IsUnit(producer, item) || game.Battle.CanAfford(item.Template), game.PlacingTemplate?.TemplateIndex == item.TemplateIndex && !game.PlacingSmithy && (item.TemplateIndex != 13 || game.PlacingTower == TowerKind.Plain)));
            if (game.Battle.Rules.TowerKinds && Skirmish.IsFactory(producer))
                foreach (var kind in new[] { TowerKind.Catapult, TowerKind.Ballista, TowerKind.Scout })
                    if (cell < 10 && game.Battle.KnowsTower(kind, game.Battle.Rules.PlayerSlot))
                        card.Add(new(cell, Grid[cell++].ToString(), Skirmish.TowerName(kind), null, new(game.Battle.TowerTemplate, 13, () => game.BeginTowerPlacement(kind)), game.Battle.CanAfford(game.Battle.TowerPrice(kind)),
                            game.PlacingTemplate?.TemplateIndex == 13 && game.PlacingTower == kind, false, kind));
        }
        AddSmithy(card); AddResearch(card);
        if (Single is { } maker && RallyPoints.Produces(maker) && card.TrueForAll(c => c.Cell != 9) && (producers.Repeats(maker.Id) || Skirmish.QueueCount(maker) > 0))
            card.Add(new(9, "G", producers.Repeats(maker.Id) ? "Повтор заказов включён" : "Повторять заказы", null, null, true, producers.Repeats(maker.Id), Repeat: true));
        if (Single is { Team: 0, Structure: true, Alive: true, ConstructionRemaining: <= 0 } building && game.Battle.Rules.AutoRepair && !game.Battle.Unmendable(building))
            card.Add(new(13, "V", building.NoAutoRepair ? "Автопочинка выключена" : "Автопочинка включена", null, null, true, !building.NoAutoRepair, true, Why: building.Index02 == 13 ? "С половины прочности, башня при этом не стреляет" : "Начинается с половины прочности, до полной"));
        AddGrade(card); AddMove(card);
        AddCrafts(card); AddLessons(card);
        if (First is { Structure: false }) OwnLetters(card);
        return card;
    }
    /// <summary>The player's own letters. Soldiers and workers chosen together have orders of one place or of one letter: the later one goes to a free place and takes a free letter.</summary>
    private static void OwnLetters(List<RemakeCommand> card)
    {
        for (int k = 0; k < card.Count; k++)
        {
            var before = card.Take(k).ToList(); int cell = card[k].Cell; if (before.Exists(c => c.Cell == cell)) cell = Enumerable.Range(0, Cells).FirstOrDefault(n => card.TrueForAll(c => c.Cell != n), cell);
            string key = KeySettings.Letter(card[k].Key); bool Held(string letter) => before.Exists(c => c.Key == letter);
            if (Held(key)) key = "KXZQDY".Select(c => c.ToString()).Prepend(Grid[cell].ToString()).FirstOrDefault(n => !Held(n) && KeySettings.Everywhere((Key)n[0]) == null && !card.Skip(k + 1).Any(c => KeySettings.Letter(c.Key) == n)) ?? "";
            card[k] = card[k] with { Cell = cell, Key = key };
        }
    }
    private List<SkirmishActor> Soldiers() => game.Selection.Select(game.Battle.Find).OfType<SkirmishActor>().Where(a => a is { Team: 0, Alive: true, Structure: false, Worker: false }).ToList();
    private List<SkirmishActor> Own() => game.Selection.Select(game.Battle.Find).OfType<SkirmishActor>().Where(a => a is { Team: 0, Alive: true, Structure: false }).ToList();
    /// <summary>All of them march as one squad.</summary>
    private static bool InStep(List<SkirmishActor> men) => men[0].Together != 0 && men.TrueForAll(a => a.Together == men[0].Together);
    /// <summary>Less than half of the health.</summary>
    public static bool Hurt(SkirmishActor a) => a.Health * 2 < a.MaxHealth;
    /// <summary>The marks of the experience: 0 to 3 (the original heals a man by the same quarters of the 127).</summary>
    public static int Rank(SkirmishActor a) => Math.Min(3, (sbyte)a.Record[0x16] < 0 ? 0 : a.Record[0x16] >> 5);
    public static bool Veteran(SkirmishActor a) => Rank(a) > 0;
    /// <summary>The hurt ones of the selection go home and rest beside the castle, where they mend.</summary>
    private bool Do(UnitAct act)
    {
        if (act is UnitAct.LabPace or UnitAct.LabMore or UnitAct.LabLess) return SetLab(act);
        if (act >= UnitAct.Stay) return Lead(act);
        if (act == UnitAct.Trek) { OpenTrek?.Invoke(); return true; }
        if (act is UnitAct.Retreat or UnitAct.Form)
        {
            if (First is not { } unit || game.Hud.Commands().FirstOrDefault(s => s is { Present: true, Button: not null, Mode: 1 } && Place(s)?.Key == "M") is not { } walk) return false;
            game.OrderSlot(unit, walk); PatrolArmed = false; Aim = act; return true;
        }
        if (act == UnitAct.Together) { var men = Soldiers(); if (!game.Battle.WalkTogether(men.Select(a => a.Id), !InStep(men))) return false; game.InterfaceSound(SkirmishMain.OrderSound); return true; }
        var own = Own(); var some = act == UnitAct.Veterans ? own.Where(Veteran).ToList() : own.Where(Hurt).ToList(); if (some.Count == 0) return false;
        if (act is UnitAct.Veterans or UnitAct.Wounded) { ControlGroups.SelectUnits(game, [.. some.Select(a => a.Id)]); return true; }
        var castle = game.Battle.PlayerCastle; if (castle is not { Alive: true }) return false;
        AttackMove.LeaveSquads(game.Battle, some); var yard = castle.Cell + new Vector2I(0, castle.Parameters[4] / 2 + 3); if (!game.Battle.Retreat(some.Select(a => a.Id), yard) && game.Battle.Move(some.Select(a => a.Id), yard) == 0) return false;
        game.InterfaceSound(SkirmishMain.OrderSound); return true;
    }
    private bool CanList(SkirmishActor producer) => producer.Id == game.Battle.PlayerCastle.Id || game.SelectedProducer != null;
    /// <summary>The castle makes only the worker (10), the factory only its machines; everything else on their lists is placed on the map (<c>SkirmishMain.StartItem</c>).</summary>
    private bool IsUnit(SkirmishActor producer, SkirmishMain.BuildItem item) => producer.Id == game.Battle.PlayerCastle.Id ? item.TemplateIndex == 10 : item.TemplateIndex is not (5 or 7 or 13 or 14);

    private static (int Cell, string Key)? Place(InterfaceSlot slot) => (slot.Mode, slot.RawGroup) switch
    {
        (0, 1) => (1, "S"), (1, 2) => (0, "M"), (2, 3) => (4, "A"), (4, 4) => (5, "G"), (8, 7) => (6, "V"), (0, 5) => (7, "K"), (6, 6) => (5, "C"), (5, _) => (10, "B"), (11, _) => (11, "I"),
        (9, _) => (0, "Q"),
        _ => slot.Label switch
        {
            "Открыть" => (0, "Q"), "Закрыть" => (1, "W"), "Автомат" => (2, "E"),
            "Построить" => (10, "Z"), "Отмена" => (11, "X"), "Ремонт" => (12, "C"),
            "Разрушить" => (14, ""),   // no key: a slip must not pull the building down
            _ => null,
        },
    };

    public bool Press(RemakeCommand command, bool many = false)
    {
        if (!command.Enabled) { if (command.Why != "") Tell?.Invoke(command.Why); else if (command.Research != null) Tell?.Invoke(command.Label); return false; } _aiming = null;
        if (command.Mending) return Single is { } building && game.Battle.SetAutoRepair(building, building.NoAutoRepair);
        if (command.Hold) { var men = Soldiers(); AttackMove.LeaveSquads(game.Battle, men); game.CancelOrder(); if (!game.Battle.Hold(men.Select(a => a.Id))) return false; game.InterfaceSound(SkirmishMain.OrderSound); return true; }
        if (command.Act != UnitAct.None) return Do(command.Act);
        if (command.Grade != GradeAct.None) return Do(command.Grade, many);
        if (command.Repeat) return producers.ToggleRepeat();
        if (command.Slot is { } slot) { if (First is not { } unit) return false; game.OrderSlot(unit, slot); PatrolArmed = command.Patrol; Aim = UnitAct.None; return true; }
        if (command.Research is { } labTopic && game.Battle.LabLessons && Single is { } classroom && classroom.Record[0x15] == 0)   // 31.12
        { if (!(Skirmish.LabTopicOf(classroom) == labTopic ? game.Battle.CancelLabLesson(classroom) : game.Battle.StartLabLesson(classroom, labTopic))) return false; game.InterfaceSound(SkirmishMain.OrderSound); return true; }
        if (command.Research is { } topic) { if (Single is not { } lab || game.Battle.ResearchRows().FirstOrDefault(r => r.Id == topic) is not { } row || !game.Battle.StartResearch(lab, row)) return false; game.InterfaceSound(SkirmishMain.OrderSound); Tell?.Invoke($"{Topics[topic].Title}: {LabTime(lab)}"); return true; }
        if (command.Lesson is { } lesson) return PressLesson(lesson);
        if (command.Craft != WorkerCraft.None) return PressCraft(command.Craft);
        if (command.Page >= 0) { _page = command.Page; return true; }
        if (command.Upgrade is { } upgrade) { if (Single is not { } forge || !game.Battle.Forge(forge, upgrade)) return false; game.InterfaceSound(SkirmishMain.OrderSound); return true; }
        if (command.Item is not { } item || Single is not { } producer) return false;
        if (!IsUnit(producer, item)) { item.Start(); LastPlacement = (item.Start, producer.Id); return true; }
        bool taken = producers.Order(item.TemplateIndex); for (int k = 0; many && k < 4; k++) taken |= producers.Order(item.TemplateIndex);   // Shift: five
        if (!taken) return false;
        return true;
    }
    /// <summary>The button of a unit whose number the building can keep.</summary>
    public bool Keeps(RemakeCommand command) => command is { Item: { } item, Upgrade: null } && Single is { } producer && RallyPoints.Produces(producer) && IsUnit(producer, item);
    public bool PressKey(string letter, bool many) => Card().FirstOrDefault(c => c.Key == letter) is { } command ? Press(command, many) : Skills().Find(b => b.Key == letter) is { } skill && PressSkill(skill);
}
