using Godot;
namespace Northwind.Remake;

/// <summary>01.01.2027 (Alexandr: «сделать апгрейд в замке рабочим на увеличение скорости ходьбы +50% и на ускорение вырубки леса на 100%»): the castle's two crafts for the workers, like the skills
/// of a house: paid at once, learned in their time, a click on the one being learned breaks it off.</summary>
public sealed partial class RemakeCommands
{
    private static readonly int[] CraftCells = [5, 6, 7, 11, 12, 1, 2, 3, 4];
    private void AddCrafts(List<RemakeCommand> card)
    {
        var b = game.Battle; if (!b.WorkerCrafts || Single is not { Alive: true, Team: 0, Structure: true, ConstructionRemaining: <= 0 } castle || !Skirmish.IsCastle(castle)) return;
        int me = b.Rules.PlayerSlot;
        foreach (var craft in Skirmish.Crafts)
        {
            int at = CraftCells.FirstOrDefault(k => card.TrueForAll(c => c.Cell != k), -1); if (at < 0) return;
            bool here = castle.CraftTopic == craft, known = b.HasCraft(me, craft);
            string why = known ? "" : here ? CraftTime(castle) : castle.CraftTopic != WorkerCraft.None ? "Замок уже учит другому" : b.CraftLearning(me, craft) ? "Уже изучается" : b.MissingResources(new ResourceQuad(0, 0, Skirmish.CraftGold, 0));
            string label = known ? $"{Skirmish.CraftName(craft)}: изучено. {Skirmish.CraftText(craft)}" : here ? $"{Skirmish.CraftName(craft)}: изучается, нажмите для отмены"
                : $"Научить рабочих: {Skirmish.CraftName(craft)}. {Skirmish.CraftText(craft)}";
            if (!known && !here && why == "") why = $"{Skirmish.CraftGold} золота сразу, {Skirmish.CraftSeconds} с. {Skirmish.CraftText(craft)}";
            bool open = !known && !here && castle.CraftTopic == WorkerCraft.None && !b.CraftLearning(me, craft) && b.Resources.Third >= Skirmish.CraftGold;
            card.Add(new(at, Grid[at].ToString(), label, null, null, open || here, here, Why: why, Craft: craft));
        }
    }
    public string CraftTime(SkirmishActor castle)
    {
        double speed = game.Battle.Rules.Grades ? game.Battle.WorkSpeed(castle) : 1; double seconds = Math.Max(0, (Skirmish.CraftSeconds - castle.CraftDone) / Math.Max(.01, speed));
        return seconds < 60 ? $"осталось {Math.Ceiling(seconds):0} с" : $"осталось {(int)seconds / 60} мин {(int)seconds % 60:00} с";
    }
    private bool PressCraft(WorkerCraft craft)
    {
        if (Single is not { } castle || !(castle.CraftTopic == craft ? game.Battle.CancelCraft(castle) : game.Battle.StartCraft(castle, craft))) return false;
        game.InterfaceSound(SkirmishMain.OrderSound); return true;
    }
}

public partial class RemakePanel
{
    /// <summary>The worker's portrait, a boot or an axe over it, the lesson's bar, a tick when learned.</summary>
    private void CraftPicture(RemakeCommand command, Rect2 r, Color light)
    {
        bool done = game.Battle.HasCraft(game.Battle.Rules.PlayerSlot, command.Craft); Kind(10, r, done || command.Armed ? Colors.White : light);
        var c = ToScreen(r.Position + new Vector2(r.Size.X - 20, 18)); float u = Unit; var ink = new Color("ffd36b") * (done || command.Armed ? Colors.White : light);
        if (command.Craft == WorkerCraft.Stride)
        {   // two strokes of speed
            for (int k = 0; k < 3; k++) { var y = new Vector2(0, (k - 1) * 6) * u; DrawLine(c + new Vector2(-12, 0) * u + y, c + new Vector2(8, 0) * u + y, new Color(0, 0, 0, .8f), 5 * u, true); DrawLine(c + new Vector2(-12, 0) * u + y, c + new Vector2(8, 0) * u + y, ink, 2.5f * u, true); }
        }
        else
        {   // an axe
            DrawLine(c + new Vector2(-9, 10) * u, c + new Vector2(6, -8) * u, new Color(0, 0, 0, .8f), 6 * u, true); DrawLine(c + new Vector2(-9, 10) * u, c + new Vector2(6, -8) * u, new Color("b07a44"), 3 * u, true);
            DrawColoredPolygon([c + new Vector2(2, -12) * u, c + new Vector2(12, -6) * u, c + new Vector2(6, 2) * u], ink);
        }
        if (command.Armed && game.Battle.Find(game.Selection.Single()) is { CraftTopic: not WorkerCraft.None } castle)
            Bar(new Rect2(r.Position.X + 3, r.End.Y - 9, r.Size.X - 6, 6), (float)(castle.CraftDone / Skirmish.CraftSeconds), new Color("e0a63c"));
        if (!done) return;
        var t = ToScreen(r.End - new Vector2(18, 16)); Vector2[] tick = [t + new Vector2(-9, 0) * u, t + new Vector2(-3, 7) * u, t + new Vector2(9, -8) * u];
        DrawPolyline(tick, new Color(0, 0, 0, .85f), 8 * u, true); DrawPolyline(tick, new Color("8fe05a"), 4 * u, true);
    }
}
