using System.Linq;
using Godot;
using Northwind;

/// <summary>01.01.2027: a building of the third level works as one of the fifth after five minutes without a wound, and back to the third at the first one (docs/remake.md, «Покой зданий»).</summary>
public partial class TestRunner
{
    private void RemakeCalmChecks()
    {
        var rules = GameData.Read<SkirmishRules>("res://data/skirmish.json"); rules.Grades = true;
        using var b = new Skirmish(GameData.Read<MapData>("res://assets/imported/map.json"), GameData.Read<ScenarioData>("res://assets/imported/scenario.json"), GameData.Read<TemplatesData>("res://assets/imported/templates.json"), rules);
        b.Recording = true; void Run(double seconds) { for (int k = 0; k < seconds * 18.2; k++) b.Advance(1 / b.Rules.TicksPerSecond); }
        var castle = b.PlayerCastle; b.SetGradeForTest(castle, 3); Run(1);
        int tough = b.Toughness(castle); float reach = b.ReachOf(castle); double build = b.BuildSpeed(b.Rules.PlayerSlot);
        b.CalmNowForTest(castle); Run(1);
        Check(castle.CalmBonus == 0 && b.Toughness(castle) == tough && b.CalmLeft(castle) == null, "Without the order of the journal nothing changes");
        castle.CalmFor = 0; b.TakeCalmGrades(); b.TakeCalmGrades(); Run(1);
        Check(b.CalmGrades && b.Journal.Count(e => e.Op == "CalmGrades") == 1 && b.CalmLeft(castle) is > 0 and <= Skirmish.CalmSeconds, $"The order is taken once and the five minutes begin ({b.CalmLeft(castle):0} s left)");
        b.CalmNowForTest(castle); Run(1);
        Check(castle.CalmBonus == Skirmish.CalmLevels && castle.Power == 5 && castle.Grade == 3 && b.CalmLeft(castle) == 0, "After five minutes without a wound the castle works as one of the fifth level, still shown as the third");
        Check(tough == 300 && b.Toughness(castle) == 500 && b.ReachOf(castle) > reach && b.BuildSpeed(b.Rules.PlayerSlot) > build, $"Its walls, border and building speed grow as by the levels 4 and 5 ({tough} -> {b.Toughness(castle)}, {build:0.##} -> {b.BuildSpeed(b.Rules.PlayerSlot):0.##})");
        castle.Health -= 3; Run(1);
        Check(castle.CalmBonus == 0 && castle.Power == 3 && b.Toughness(castle) == tough && b.CalmLeft(castle) > Skirmish.CalmSeconds - 5, "The first wound takes it back to the third level and the five minutes begin again");
        Run(20); Check(castle.CalmFor is > 15 and < 25 && castle.CalmBonus == 0, $"The calm is counted in the seconds of the game ({castle.CalmFor:0.#} s)");
        castle.Health += 3; Run(1); Check(castle.CalmFor > 15, "A repair is no wound");
        b.SetGradeForTest(castle, 2); Run(1); b.CalmNowForTest(castle); Run(1); Check(castle.CalmBonus == 0 && b.CalmLeft(castle) == null, "A building below the third level has no calm");
        var theirs = b.Actors.First(a => a.Structure && a.Alive && a.Team != 0 && Skirmish.Gradable(a)); b.SetGradeForTest(theirs, 3); Run(1); b.CalmNowForTest(theirs); Run(1);
        Check(theirs.CalmBonus == Skirmish.CalmLevels && b.CalmLeft(theirs) == 0, "The buildings of the computer have their calm too (02.01.2027: «Да, и соседям»)");
    }
}
