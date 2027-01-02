using System.Linq;
using Godot;
using Northwind;

/// <summary>01.01.2027: the castle teaches the workers «Лёгкий шаг» (+50 % to the walk) and «Острые топоры» (a load of wood in half the swings) (docs/remake.md, «Ремёсла рабочих»).</summary>
public partial class TestRunner
{
    private (Skirmish Battle, SkirmishActor Worker, Vector2I Tree) CraftBattle(WorkerCraft craft)
    {
        var rules = GameData.Read<SkirmishRules>("res://data/skirmish.json");
        var b = new Skirmish(GameData.Read<MapData>("res://assets/imported/map.json"), GameData.Read<ScenarioData>("res://assets/imported/scenario.json"), GameData.Read<TemplatesData>("res://assets/imported/templates.json"), rules);
        b.GrantPeople(10); b.QueueWorker();
        for (int t = 0; t < (int)(60 * 18.2) && !b.Actors.Any(a => a.Team == 0 && a.Worker && a.Alive); t++) b.Advance(1 / 18.2);
        var w = b.Actors.First(a => a.Team == 0 && a.Worker && a.Alive);
        b.TakeWorkerCrafts(); if (craft != WorkerCraft.None) b.TeachCraftForTest(b.Rules.PlayerSlot, craft);
        Vector2I? tree = null;
        for (int y = 3; y < b.Map.Height - 3 && tree == null; y++)
            for (int x = 3; x < b.Map.Width - 3 && tree == null; x++)
            {
                var c = new Vector2I(x, y); if (b.Harvestable(c) && b.CanStand(w, c + Vector2I.Left) && Enumerable.Range(-1, 3).SelectMany(dy => Enumerable.Range(-1, 3).Select(dx => c + new Vector2I(dx, dy))).Count(b.Harvestable) >= 4) tree = c;
            }
        return (b, w, tree!.Value);
    }
    private static void PutAt(SkirmishActor w, Vector2I at)
    {
        System.Buffers.Binary.BinaryPrimitives.WriteUInt32LittleEndian(w.Record.AsSpan(4), (uint)(at.X * 32 + 16)); System.Buffers.Binary.BinaryPrimitives.WriteUInt32LittleEndian(w.Record.AsSpan(8), (uint)(at.Y * 32 + 16));
        w.Goal = null; w.Route.Clear(); w.Stepping = false;
    }
    private void RemakeCraftChecks()
    {
        // The lesson: paid at once, learned in its time, broken off with the gold back.
        var (b, worker, _) = CraftBattle(WorkerCraft.None); using var battle = b; b.Recording = true; b.TakeWorkerCrafts();
        var castle = b.PlayerCastle; var booked = new System.Collections.Generic.List<LedgerLine>(); b.Booked = l => booked.Add(l);
        Check(b.WorkerCrafts && b.Journal.Count(e => e.Op == "WorkerCrafts") <= 1 && Skirmish.IsCastle(castle), "The crafts are one order of the journal and the player's castle teaches them");
        Check(b.StartCraft(castle, WorkerCraft.Stride) && castle.CraftTopic == WorkerCraft.Stride && !b.StartCraft(castle, WorkerCraft.Axe), "The castle teaches one craft at a time");
        Check(booked.Any(l => l.Kind == LedgerKind.Research && l.Gold == -Skirmish.CraftGold), $"and it costs {Skirmish.CraftGold} gold at once");
        Check(b.CancelCraft(castle) && castle.CraftTopic == WorkerCraft.None && booked.Any(l => l.Kind == LedgerKind.Research && l.Gold == Skirmish.CraftGold), "A click breaks it off and gives the gold back");
        b.StartCraft(castle, WorkerCraft.Stride); for (int t = 0; t < (int)((Skirmish.CraftSeconds + 2) * 18.2) && !b.HasCraft(b.Rules.PlayerSlot, WorkerCraft.Stride); t++) b.Advance(1 / 18.2);
        Check(b.HasCraft(b.Rules.PlayerSlot, WorkerCraft.Stride) && castle.CraftTopic == WorkerCraft.None, "In its time the workers know it");
        var made = System.Convert.FromHexString(worker.Template.RawRecordHex);
        Check(Enumerable.Range(0x58, 8).All(k => made[k] == 0 || worker.Parameters[k] == System.Math.Min(255, made[k] + (made[k] + 1) / 2)) && Enumerable.Range(0x58, 8).Any(k => made[k] > 0),
            $"and walk half as fast again ({made[0x58]} -> {worker.Parameters[0x58]})");
        // «Лёгкий шаг»: the same walk takes a worker farther.
        int Walked(WorkerCraft craft)
        {
            var (w, man, tree) = CraftBattle(craft); using var _ = w; w.Advance(1 / 18.2); var from = man.Position; var to = man.Cell + new Vector2I(0, 14);
            for (int d = 0; d < 20 && !w.CanStand(man, to); d++) to += Vector2I.Right;
            w.Move([man.Id], to); for (int t = 0; t < (int)(6 * 18.2); t++) w.Advance(1 / 18.2); return (int)man.Position.DistanceTo(from);
        }
        int slow = Walked(WorkerCraft.None), fast = Walked(WorkerCraft.Stride);
        Check(fast >= slow * 13 / 10 && slow > 0, $"A worker with «Лёгкий шаг» walks farther in the same time ({slow} -> {fast} px)");
        // «Острые топоры»: the first load of wood comes in about half the time.
        int FirstLoad(WorkerCraft craft)
        {
            var (w, man, tree) = CraftBattle(craft); using var _ = w; PutAt(man, tree + Vector2I.Left); w.GatherTimber([man.Id], tree);
            for (int t = 0; t < (int)(120 * 18.2); t++) { w.Advance(1 / 18.2); if (man.Record[0x31] != 0) return t; }
            return int.MaxValue;
        }
        int plain = FirstLoad(WorkerCraft.None), sharp = FirstLoad(WorkerCraft.Axe);
        Check(plain < int.MaxValue && sharp < plain * 7 / 10, $"With «Острые топоры» a load of wood is cut in about half the time ({plain} -> {sharp} updates)");
    }
}
