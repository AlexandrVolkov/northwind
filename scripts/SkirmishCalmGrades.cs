namespace Northwind;

/// <summary>NOT the original, never on in the port (docs/remake.md, «Покой зданий», 01.01.2027, Alexandr: «зданиям 3 уровня при отсутствии повреждений в течении 5 минут давать бонус как за 4 и 5
/// уровень зданий вместе взятые. При получении повреждения сбрасывается до 3, потом опять по кругу»). A building of the player (not of the computer, my choice) of the last level that has lost no health for <see cref="CalmSeconds"/> works as one of the
/// level 5 (<see cref="SkirmishActor.Power"/>: the shares of the levels 4 and 5 go on by the step of the third, <see cref="GradeShare"/> 300 and 400 %, <see cref="TowerShare"/> 150 and 200 %); the first
/// wound takes it back to the third and the five minutes begin again. The level shown and its price stay the third. An order of the journal.</summary>
public sealed partial class Skirmish
{
    public const double CalmSeconds = 300;
    public const int CalmLevels = 2;
    [field: ImageDefault] public bool CalmGrades { get; private set; }
    public void TakeCalmGrades() { if (CalmGrades || !Rules.Grades) return; LogOrder("CalmGrades", null); CalmGrades = true; }
    private void Calm(SkirmishActor a, double dt)
    {
        if (a.Grade < MaxGrade || a.ConstructionRemaining > 0 || !a.Standing || a.Team != 0)   // the player's own buildings (my choice: the computer's calm towers of the fifth level would be much more dangerous)
        {
            if (a.CalmBonus != 0) { a.CalmBonus = 0; ApplyGrade(a); }
            a.CalmFor = 0; a.CalmHealth = a.Health; return;
        }
        if (a.Health < a.CalmHealth)
        {
            a.CalmFor = 0;
            if (a.CalmBonus != 0) { a.CalmBonus = 0; ApplyGrade(a); if (a.Team == 0) Log($"{a.Title}: повреждение, сила снова третьего уровня."); }
        }
        else if ((a.CalmFor += dt) >= CalmSeconds && a.CalmBonus == 0)
        {
            a.CalmBonus = CalmLevels; ApplyGrade(a); if (a.Team == 0) Log($"{a.Title}: пять минут без повреждений, сила уровней IV и V.");
        }
        a.CalmHealth = a.Health;
    }
    /// <summary>The seconds left to the calm's bonus; 0 while it lasts; null: the building is not of the last level.</summary>
    public double? CalmLeft(SkirmishActor a) => !CalmGrades || a.Grade < MaxGrade || a.Team != 0 ? null : a.CalmBonus != 0 ? 0 : Math.Max(0, CalmSeconds - a.CalmFor);
    internal void CalmNowForTest(SkirmishActor a) => a.CalmFor = CalmSeconds;
}
