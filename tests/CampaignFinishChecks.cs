using System;
using System.Collections.Generic;
using System.Linq;
using System.Threading.Tasks;
using Godot;
using Northwind;

/// <summary>The campaign to its end (docs/campaign-finish.md): the leader of every hero walks from his start over the border from map to map and through the cave of map 10 to its exit, by the orders of the player alone, and the
/// campaign is won (WRK 3A9, [1EC6] = 3). FINISH_HERO=0,1,2 FINISH_TEST=0 (without the test mode: the leader is mortal) FINISH_TALK=1 FINISH_CLICK=far FINISH_WAIT=300 (the first wait on the start map) FINISH_WAY="S S E E88 E": the sides of the maps he leaves by, with the row or the column of the edge he aims at.</summary>
public partial class TestRunner
{
    /// <summary>The ways without the guarded passages: the pits of Руфин and Кочет lie between the maps 1 and 2, the stone walls of the map 3 before the map 10, the stone faces between 4 and 5. The west of the map 9
    /// is two valleys: only the one below row 60 has the way to the map 10.</summary>
    private static readonly string[] FinishWays = ["S S E E88 E", "E E E", "E"];
    /// <summary>The tries of a mortal leader and the updates he waits longer before each next one.</summary>
    private const int FinishTries = 8, FinishPause = 100;
    private async Task CampaignFinishChecks()
    {
        string Env(string name) => System.Environment.GetEnvironmentVariable(name) ?? "";
        var heroes = Env("FINISH_HERO") is { Length: > 0 } list ? list.Split(',').Select(int.Parse).ToArray() : [0, 1, 2];
        bool test = Env("FINISH_TEST") != "0", talk = Env("FINISH_TALK") != "";
        var previous = (GameSession.Slot, GameSession.HeroName, GameSession.HeroRecord, GameSession.TestMode, GameSession.NewGame, GameSession.StartMap, GameSession.LoadPath, MapAssets.Current, GameSession.Ending, GameSession.VictoryTotals);
        string root = ProjectSettings.GlobalizePath("user://checks/campaign-finish-" + Guid.NewGuid().ToString("N")); System.IO.Directory.CreateDirectory(root);
        try
        {
            // Олег once more by single clicks far away: 73F5 leads him round on the map 8, the exception of docs/route-circles.md leads him out.
            var runs = heroes.Select(h => (Hero: h, Far: Env("FINISH_CLICK") == "far", Try: 0)).ToList(); if (Env("FINISH_CLICK") == "" && Env("FINISH_HERO") == "") runs.Add((0, true, 0));
            int firstWait = Env("FINISH_WAIT") is { Length: > 0 } w ? int.Parse(w) : 0;
            for (int run = 0; run < runs.Count; run++)
            {
                var (hero, far, tried) = runs[run];
                string who = new[] { "Олег", "Игорь", "Эйрик" }[hero];
                GameSession.Slot = 9810 + hero; GameSession.HeroName = who; GameSession.HeroRecord = hero; GameSession.TestMode = test; GameSession.NewGame = true; GameSession.LoadPath = null; GameSession.Ending = 0; MapAssets.Current = 1;
                var episode = CampaignEpisode.Load(); var start = episode.HeroPlace(hero); GameSession.StartMap = episode.MapAt(start.X, start.Y);
                var scene = GD.Load<PackedScene>("res://scenes/skirmish.tscn").Instantiate<SkirmishMain>(); scene.ProcessMode = ProcessModeEnum.Disabled; scene.CampaignSavePath = System.IO.Path.Combine(root, $"{hero}.sav");
                AddChild(scene); await ToSignal(GetTree(), SceneTree.SignalName.ProcessFrame);
                string path = $"{MapAssets.Current}", failed = ""; int updates = 0;
                async Task Step()
                {
                    var battle = scene.Battle; long before = battle.UpdatesRun;
                    for (int k = 0; k < 8 && scene.Battle == battle && battle.UpdatesRun == before; k++) scene._Process(1 / 36.4);
                    if (++updates % 16 == 0) await ToSignal(GetTree(), SceneTree.SignalName.ProcessFrame);
                }
                // The player's way: a click on the ground a dozen cells ahead, again and again (or one click at the far goal: FINISH_CLICK=far for all).
                async Task<bool> Walk(Func<bool> there, Vector2I goal, int limit)
                {
                    var battle = scene.Battle; int clicks = 0, still = 0; var last = battle.Hero.Cell; var ahead = goal;
                    // 8E0E: a unit struck with fear (+17 & 1Ah = 1Ah) runs to a random cell of the map and keeps that goal when the fear is over; the player clicks again.
                    bool Astray() => (battle.Hero.Record[0x17] & 0x1a) != 0x1a && (battle.Hero.Record[0x22], battle.Hero.Record[0x23]) != ((byte)ahead.X, (byte)ahead.Y);
                    for (int k = 0; k < limit && !there() && battle.Outcome == ""; k++)
                    {
                        bool walking = (battle.Hero.Record[0x2d] & 15) == 2;
                        if (battle.Hero.Alive && (k == 0 || k % 100 == 0 && !walking || k % 25 == 0 && Astray() || ahead != goal && battle.Hero.Cell.DistanceSquaredTo(ahead) <= 9))
                        {
                            ahead = far ? goal : FinishAhead(battle, goal, 14); battle.Move([battle.Hero.Id], ahead); clicks++;
                        }
                        await Step(); if (scene.Battle != battle) break;
                        if (k % 200 == 199) { still = battle.Hero.Cell == last ? still + 1 : 0; last = battle.Hero.Cell; if (still >= 6) break; }
                    }
                    if (talk) GD.Print($"FINISH {who} map {MapAssets.Current}: to {goal}, {clicks} clicks, update {updates}, {(there() ? "there" : $"NOT there: {(scene.Battle == battle ? $"{battle.Hero.Cell} health {(sbyte)battle.Hero.Record[0x19]} {battle.Outcome}" : "")}")}");
                    return there();
                }
                // The ordinary mode: a phantom of a hermit may set the leader on fire, and nothing puts it out (docs/hermit-turn.md). A leader who has died begins the campaign anew and starts out a little later: the random numbers are then others.
                for (int k = 0; k < firstWait + tried * FinishPause; k++) await Step();
                var sides = (Env("FINISH_WAY") is { Length: > 0 } given ? given : FinishWays[hero]).Split(' '); var passed = new Dictionary<int, int>();
                for (int leg = 0; leg < sides.Length; leg++)
                {
                    // The rules of the remake bring a fallen leader back to the castle of a map he has left: he goes on from there.
                    if (passed.TryGetValue(MapAssets.Current, out int again)) leg = again; else passed[MapAssets.Current] = leg;
                    string part = sides[leg]; char side = part[0]; int? row = part.Length > 1 ? int.Parse(part[1..]) : null;
                    if (MapAssets.Current == 10 || failed != "") break;
                    var battle = scene.Battle; int from = MapAssets.Current; var reach = FinishReach(battle);
                    var edge = reach.Where(c => OriginalCampaignExit.Direction(c.X, c.Y, battle.Map.Width, battle.Map.Height) == "NESW".IndexOf(side) * 2).OrderBy(c => row is { } r ? Math.Abs((side is 'E' or 'W' ? c.Y : c.X) - r) : c.DistanceSquaredTo(battle.Hero.Cell)).ToArray();
                    if (talk) GD.Print($"FINISH {who} map {from}: the leader at {battle.Hero.Cell}, {reach.Count} cells, {edge.Length} on the edge {side}");
                    for (int attempt = 0; attempt < 3 && edge.Length > 0 && scene.Battle == battle && battle.Outcome == ""; attempt++) await Walk(() => scene.Battle != battle, edge[attempt * (edge.Length - 1) / 3], 8000);
                    if (scene.Battle == battle) failed = $"map {from} is not left: {edge.Length} cells of the edge, the leader at {battle.Hero.Cell}, {battle.Outcome}"; else path += "→" + MapAssets.Current;
                }
                if (failed == "")
                {
                    var battle = scene.Battle; var reach = FinishReach(battle);
                    // WRK 3A9: any unit of the participants 0..2 in the 14 cells from the corner exit - 7 wins, looked at every 64 world steps.
                    var exits = battle.Exits.Select(r => new Vector2I(BitConverter.ToInt32(r, 4) >> 5, BitConverter.ToInt32(r, 8) >> 5)).ToArray();
                    bool In(Vector2I c, Vector2I exit) => c.X >= exit.X - 8 && c.X < exit.X + 8 && c.Y >= exit.Y - 8 && c.Y < exit.Y + 8;   // and the cell he steps from
                    bool Inside() => exits.Any(e => In(battle.Hero.Cell, e));
                    var exit = exits.OrderBy(e => e.DistanceSquaredTo(battle.Hero.Cell)).First(); var way = FinishWay(battle, exit);
                    if (talk) GD.Print($"FINISH {who} map 10: the leader at {battle.Hero.Cell}, {reach.Count} cells, the exits {string.Join(", ", exits)}, {way.Count} cells to {exit}");
                    int door = way.FindIndex(c => exits.Any(e => In(c, e)));
                    if (exits.Length != 2 || door < 6) failed = $"map 10: {exits.Length} exits, the door {door}";
                    else
                    {   // before the door he waits: nobody wins there
                        var before = way[door - 5]; await Walk(() => battle.Hero.Cell.DistanceSquaredTo(before) <= 4, before, 12000);
                        for (int k = 0; k < 140; k++) await Step();
                        if (battle.LoopState != 0 || GameSession.Ending != 0 || Inside()) failed = $"map 10: at {battle.Hero.Cell} before the exit the state is {battle.LoopState}, the end {GameSession.Ending}";
                        else
                        {
                            await Walk(() => GameSession.Ending == 3, way[^1], 12000);
                            if (GameSession.Ending != 3 || battle.LoopState != 3 || !Inside()) failed = $"map 10: the end {GameSession.Ending}, the state {battle.LoopState}, the leader at {battle.Hero.Cell}, {battle.Outcome}";
                        }
                    }
                }
                if (failed != "" && !test && !scene.Battle.Hero.Alive && tried + 1 < FinishTries) { GD.Print($"FINISH {who}: the try {tried + 1} ended on the map {MapAssets.Current}: {path}, {updates} updates ({failed})"); runs.Insert(run + 1, (hero, far, tried + 1)); }
                else Check(failed == "", $"The campaign of {who} to its end{(far ? " by far clicks" : "")}{(tried > 0 ? $", the try {tried + 1}" : "")}: {path}, {updates} updates ({failed})");
                RemoveChild(scene); scene.QueueFree(); await ToSignal(GetTree(), SceneTree.SignalName.ProcessFrame);
            }
        }
        finally
        {
            (GameSession.Slot, GameSession.HeroName, GameSession.HeroRecord, GameSession.TestMode, GameSession.NewGame, GameSession.StartMap, GameSession.LoadPath, MapAssets.Current, GameSession.Ending, GameSession.VictoryTotals) = previous;
            System.IO.Directory.Delete(root, true);
        }
    }
    /// <summary>The cells the leader can walk to: other units do not count as walls.</summary>
    private static HashSet<Vector2I> FinishReach(Skirmish battle)
    {
        var hero = battle.Hero; var seen = new HashSet<Vector2I> { hero.Cell }; var queue = new Queue<Vector2I>(seen); int area = battle.Map.Width * battle.Map.Height;
        bool Open(Vector2I c) => battle.Inside(c) && (battle.CanStand(hero, c) || battle.ActorOf(battle.Occupancy.Cells[area + c.Y * battle.Map.Width + c.X]) is { Structure: false, Scenery: false });
        while (queue.Count > 0) { var c = queue.Dequeue(); for (int dy = -1; dy <= 1; dy++) for (int dx = -1; dx <= 1; dx++) { var n = c + new Vector2I(dx, dy); if (!seen.Contains(n) && Open(n)) { seen.Add(n); queue.Enqueue(n); } } }
        return seen;
    }
    /// <summary>The shortest way of the leader to the cell nearest to the goal (other units do not count as walls).</summary>
    private static List<Vector2I> FinishWay(Skirmish battle, Vector2I goal)
    {
        var hero = battle.Hero; var from = new Dictionary<Vector2I, Vector2I> { [hero.Cell] = hero.Cell }; var queue = new Queue<Vector2I>([hero.Cell]); var reach = FinishReach(battle);
        while (queue.Count > 0)
        {
            var c = queue.Dequeue();
            foreach (var (dx, dy) in OriginalCampaignExit.Steps) { var n = c + new Vector2I(dx, dy); if (reach.Contains(n) && from.TryAdd(n, c)) queue.Enqueue(n); }
        }
        var way = new List<Vector2I>(); var at = reach.OrderBy(c => c.DistanceSquaredTo(goal)).ThenBy(c => c.Y).ThenBy(c => c.X).First();
        for (; at != hero.Cell; at = from[at]) way.Add(at);
        way.Reverse(); return way.Count > 0 ? way : [hero.Cell];
    }
    private static Vector2I FinishAhead(Skirmish battle, Vector2I goal, int cells) { var way = FinishWay(battle, goal); return way.Count > cells ? way[cells] : goal; }
}
