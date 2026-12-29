using Godot;
namespace Northwind.Remake;

/// <summary>The floating window «Рабочие» at the right edge and the idle workers counter on the upper plank (docs/remake.md, G191): counts by job (лес, золото, металл, стройка, ремонт, без дела) with «+» and «−» buttons that issue ordinary journaled orders. The battle goes on meanwhile.</summary>
public partial class RemakePanel
{
    private static readonly (WorkerRole Role, string Title)[] WorkerRows =
    [
        (WorkerRole.Timber, "Лес"),
        (WorkerRole.Gold, "Золото"),
        (WorkerRole.Metal, "Металл"),
        (WorkerRole.Build, "Стройка"),
        (WorkerRole.Repair, "Ремонт"),
        (WorkerRole.Idle, "Без дела"),
    ];

    public bool WorkersOpen { get; set; }
    private bool HasWorkersPanel => game.Battle is { WorkerPanel: true, HasPlayer: true };
    private bool WorkersShown => WorkersOpen && HasWorkersPanel && !overlay.WindowOpen;
    public Rect2 WorkersRect => new(Wide - 492, 98, 480, 482);
    /// <summary>Idle workers counter on the upper plank (inside GoodsRect): click opens «Рабочие».</summary>
    public Rect2 IdleTopRect => new(GoodsRect.End.X - 82, 8, 74, 34);
    public Rect2 WorkerRow(int row) => new(WorkersRect.Position + new Vector2(16, 84 + row * 56), new Vector2(448, 48));
    public Rect2 WorkerMinusRect(int row) { var r = WorkerRow(row); return new(r.End.X - 114, r.Position.Y + 6, 48, 36); }
    public Rect2 WorkerPlusRect(int row) { var r = WorkerRow(row); return new(r.End.X - 58, r.Position.Y + 6, 48, 36); }
    public Rect2 WorkerFindIdleRect { get { var r = WorkerRow(5); return new(r.End.X - 114, r.Position.Y + 6, 104, 36); } }

    public WorkerCounts WorkerSummary() => game.Battle.PlayerWorkerCounts();
    private bool CoversWorkers(Vector2 p) => HasWorkersPanel && (IdleTopRect.HasPoint(p) || WorkersShown && WorkersRect.HasPoint(p));

    /// <summary>«+» button for a work role: picks nearest idle worker (or one from the largest other role) and sends them to the nearest forest, mine, planned site bush or damaged siege machine via standard journaled orders.</summary>
    public bool AssignWorker(WorkerRole role)
    {
        var b = game.Battle;
        if (!HasWorkersPanel || b.Paused || b.Outcome != "") return false;
        if (overlay.Alarm.On) { overlay.Tell("Идёт тревога: снимите тревогу, чтобы распределять рабочих"); return false; }

        switch (role)
        {
            case WorkerRole.Timber:
            {
                if (b.NearestExploredTree(game.Explored) is not { } tree) { overlay.Tell("Нет разведанного леса рядом"); return false; }
                var worker = b.PickWorkerFor(role, (Vector2)tree * 32 + Vector2.One * 16);
                if (worker == null) { overlay.Tell("Нет свободных рабочих для перевода"); return false; }
                if (worker.Record[0x1b] != 0) b.LeaveSquad([worker.Id]);
                if (b.GatherTimber([worker.Id], tree) <= 0) { overlay.Tell("Рабочий не может дойти до леса"); return false; }
                game.InterfaceSound(SkirmishMain.OrderSound);
                return true;
            }
            case WorkerRole.Gold or WorkerRole.Metal:
            {
                byte ore = role == WorkerRole.Gold ? (byte)1 : (byte)2;
                var mine = b.NearestPlayerMine(ore, Foreman.Crowd);
                if (mine == null) { overlay.Tell(ore == 1 ? "Нет готовой золотой шахты с рудой" : "Нет готовой железной шахты с рудой"); return false; }
                var worker = b.PickWorkerFor(role, mine.Position);
                if (worker == null) { overlay.Tell("Нет свободных рабочих для перевода"); return false; }
                if (worker.Record[0x1b] != 0) b.LeaveSquad([worker.Id]);
                if (!b.WorkMine([worker.Id], mine.Id)) { overlay.Tell("Не удалось отправить рабочего в шахту"); return false; }
                game.InterfaceSound(SkirmishMain.OrderSound);
                return true;
            }
            case WorkerRole.Build:
            {
                var site = overlay.Plans.Places.Select(p => (Plan: p, Bushes: overlay.Plans.Bushes(p))).FirstOrDefault(x => x.Bushes.Count > 0);
                if (site.Bushes is not { Count: > 0 } bushes) { overlay.Tell("Нет строек, требующих расчистки"); return false; }
                var bush = bushes[0];
                var worker = b.PickWorkerFor(role, (Vector2)bush * 32 + Vector2.One * 16);
                if (worker == null) { overlay.Tell("Нет свободных рабочих для расчистки"); return false; }
                if (worker.Record[0x1b] != 0) b.LeaveSquad([worker.Id]);
                if (b.GatherTimber([worker.Id], bush) <= 0) { overlay.Tell("Рабочий не может дойти до места стройки"); return false; }
                game.InterfaceSound(SkirmishMain.OrderSound);
                return true;
            }
            case WorkerRole.Repair:
            {
                var machine = b.NearestDamagedMachine();
                if (machine == null) { overlay.Tell("Нет повреждённых машин или не изучена «Полевая починка»"); return false; }
                var worker = b.PickWorkerFor(role, machine.Position);
                if (worker == null) { overlay.Tell("Нет свободных рабочих для ремонта"); return false; }
                if (worker.Record[0x1b] != 0) b.LeaveSquad([worker.Id]);
                if (b.UseSkill([worker.Id], SkillKind.FieldRepair, machine.Cell, machine.Id) <= 0) { overlay.Tell("Не удалось отправить рабочего на починку"); return false; }
                game.InterfaceSound(SkirmishMain.OrderSound);
                return true;
            }
            default:
                return false;
        }
    }

    /// <summary>«−» button for a work role: stops one worker in that role so they remain waiting for an order.</summary>
    public bool UnassignWorker(WorkerRole role)
    {
        var b = game.Battle;
        if (!HasWorkersPanel || b.Paused || b.Outcome != "") return false;
        if (!b.UnassignWorkerRole(role)) return false;
        game.InterfaceSound(SkirmishMain.OrderSound);
        return true;
    }

    private bool PressWorkers(Vector2 p, MouseButton button)
    {
        if (!CoversWorkers(p)) return false;
        if (button != MouseButton.Left) return true;
        if (IdleTopRect.HasPoint(p))
        {
            WorkersOpen = !WorkersOpen;
            if (WorkersOpen) HousesOpen = NeighboursOpen = false;
            return true;
        }
        if (!WorkersShown || !WorkersRect.HasPoint(p)) return false;
        for (int row = 0; row < WorkerRows.Length; row++)
        {
            if (!WorkerRow(row).HasPoint(p)) continue;
            var role = WorkerRows[row].Role;
            if (role == WorkerRole.Idle)
            {
                if (WorkerFindIdleRect.HasPoint(p) || WorkerRow(row).HasPoint(p)) overlay.NextIdleWorker();
                return true;
            }
            if (WorkerMinusRect(row).HasPoint(p)) { UnassignWorker(role); return true; }
            if (WorkerPlusRect(row).HasPoint(p)) { AssignWorker(role); return true; }
            var list = game.Battle.PlayerWorkersIn(role);
            if (list.Count > 0) { game.SelectOne(list[0].Id); game.FocusWorld(list[0].Position); }
            return true;
        }
        return true;
    }

    private void DrawIdleTop()
    {
        if (!HasWorkersPanel) return;
        var counts = WorkerSummary();
        int idle = overlay.Alarm.On ? 0 : counts.Idle;
        bool over = IdleTopRect.HasPoint(Mouse);
        var border = WorkersOpen || over ? Gold : idle > 0 ? RemakeSettings.Warn : Edge;
        Box(IdleTopRect, WorkersOpen ? new Color("5a3416") : idle > 0 ? new Color("3c210b") : Well, border, WorkersOpen || idle > 0 ? 2 : 1.5f);
        string text = $"Раб. {idle}";
        float size = Fit(_bold, text, 18, IdleTopRect.Size.X - 10);
        Write(text, new(IdleTopRect.GetCenter().X - TextWidth(_bold, text, size) / 2, IdleTopRect.Position.Y + 5), size, idle > 0 ? Gold : Dim, true);
    }

    private void DrawWorkers()
    {
        if (!HasWorkersPanel) return;
        var counts = WorkerSummary();
        if (overlay.MapActive && !overlay.WindowOpen && IdleTopRect.HasPoint(Mouse))
        {
            string tip = $"Простаивают: {(overlay.Alarm.On ? 0 : counts.Idle)} из {counts.Total} ({KeySettings.Name("workers")} — распределение)";
            float w = TextWidth(_bold, tip, 18) + 20;
            var plate = new Rect2(Math.Min(IdleTopRect.End.X - w, Wide - w - 8), GoodsRect.End.Y + 6, w, 30);
            Box(plate, new Color("160a05f0"), Bronze, 1.5f);
            Write(tip, plate.Position + new Vector2(10, 4), 18, Ink, true);
        }
        if (!WorkersShown || !overlay.MapActive) return;

        float u = Unit;
        var box = S(WorkersRect);
        DrawTextureRectRegion(Picture("wood"), box, new Rect2(0, 0, 480, 482), new Color(.7f, .7f, .7f));
        DrawRect(box, Dark, false, 9 * u);
        DrawRect(box, Bronze, false, 4 * u);
        var at = WorkersRect.Position;
        Write("Рабочие", at + new Vector2(16, 10), 25, Gold, true);
        Write(KeySettings.Name("workers"), new(WorkersRect.End.X - 16, at.Y + 13), 20, Dim, false, true);
        string summary = overlay.Alarm.On
            ? $"Всего рабочих: {counts.Total} (идёт тревога)"
            : $"Всего рабочих: {counts.Total}, без дела: {counts.Idle}";
        Write(summary, at + new Vector2(16, 48), 18, counts.Idle > 0 && !overlay.Alarm.On ? RemakeSettings.Warn : Dim);

        for (int row = 0; row < WorkerRows.Length; row++)
        {
            var (role, title) = WorkerRows[row];
            int count = counts.Of(role);
            var r = WorkerRow(row);
            bool over = r.HasPoint(Mouse);
            Box(r, Well, over ? Gold : Edge, 1.5f);
            Write(title, r.Position + new Vector2(16, 11), 21, role == WorkerRole.Idle && count > 0 ? Gold : Ink, true);
            string num = count.ToString();
            Write(num, new(r.End.X - 140, r.Position.Y + 10), 23, count > 0 ? Gold : Dim, true, true);

            if (role == WorkerRole.Idle)
            {
                var find = WorkerFindIdleRect;
                bool canFind = count > 0 && !overlay.Alarm.On;
                Box(find, canFind ? new Color("5a3416") : Well, canFind && find.HasPoint(Mouse) ? Gold : canFind ? Bronze : Edge, canFind ? 2 : 1.5f);
                Write("Выбрать", new(find.GetCenter().X - TextWidth(_bold, "Выбрать", 17) / 2, find.Position.Y + 6), 17, canFind ? Ink : Dim, true);
                continue;
            }

            var minus = WorkerMinusRect(row);
            bool canMinus = count > 0;
            Box(minus, canMinus ? new Color("4a2310") : Well, canMinus && minus.HasPoint(Mouse) ? Gold : canMinus ? Bronze : Edge, canMinus ? 2 : 1.5f);
            Write("−", new(minus.GetCenter().X - TextWidth(_bold, "−", 24) / 2, minus.Position.Y + 1), 24, canMinus ? Ink : Dim, true);

            var plus = WorkerPlusRect(row);
            bool canPlus = counts.Total > 0 && !overlay.Alarm.On;
            Box(plus, canPlus ? new Color("5a3416") : Well, canPlus && plus.HasPoint(Mouse) ? Gold : canPlus ? Bronze : Edge, canPlus ? 2 : 1.5f);
            Write("+", new(plus.GetCenter().X - TextWidth(_bold, "+", 24) / 2, plus.Position.Y + 1), 24, canPlus ? Gold : Dim, true);
        }

        string foot = "«+» берёт свободного или с самого занятого дела; «−» оставляет ждать приказа";
        Write(foot, new(at.X + 16, WorkersRect.End.Y - 46), Fit(_font, foot, 16, 448), Dim);
        string foot2 = "Щелчок по строке выбирает рабочего этого дела";
        Write(foot2, new(at.X + 16, WorkersRect.End.Y - 24), Fit(_font, foot2, 16, 448), Dim);
    }
}
