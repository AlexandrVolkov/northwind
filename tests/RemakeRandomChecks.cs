using Godot;
using Northwind;

public partial class TestRunner
{
    private static string RemakeOrder(Skirmish b, int key, int tick)
    {
        var rng = new Random(key);
        if (tick % 50 != 0 || b.CurrentDialog() != null) return RandomOrder(b, key, false);
        var own = b.Actors.Where(a => a.Team == 0 && a.Standing && !a.Removed).ToArray();
        var men = own.Where(a => !a.Structure && !a.Worker).Select(a => a.Id).ToArray();
        var home = b.PlayerCastle.Standing ? b.PlayerCastle.Cell : b.Hero.Cell;
        var cell = new Vector2I(Math.Clamp(home.X + rng.Next(-8, 9), 1, b.Map.Width-2),
            Math.Clamp(home.Y + rng.Next(-8, 9), 1, b.Map.Height-2));
        switch (rng.Next(10))
        {
            case 0: return $"tribute {b.CollectTribute()}";
            case 1: return $"retreat {cell} {b.Retreat(men, cell)}";
            case 2: return $"group {cell} {b.Move(men, cell)}";
            case 3:
                int slot = rng.Next(b.ParticipantCount);
                if (slot == b.Rules.PlayerSlot) break;
                int percent = rng.Next(1, 6)*10;
                return $"bribe {slot} {percent} {b.Bribe(slot, percent)}";
            case 4:
                var ids = b.Turncoats.Select(a => a.Id).ToArray();
                if (ids.Length > 0) return $"turncoat {cell} {b.Move(ids, cell)}";
                break;
            case 5:
                var tower = (TowerKind)rng.Next(1,4);
                return $"tower {tower} {cell} {b.BuildTower(tower, cell) != null}";
            case 6:
                var smith = own.FirstOrDefault(Skirmish.IsSmithy);
                if (smith == null) return $"smithy {cell} {b.BuildSmithy(cell) != null}";
                var upgrade = Enum.GetValues<UpgradeKind>()[rng.Next(Enum.GetValues<UpgradeKind>().Length)];
                return $"forge {smith.Id} {upgrade} {b.Forge(smith, upgrade)}";
            case 7:
                var lesson = (SkillKind)rng.Next(Skirmish.SkillKinds);
                foreach (var h in own.Where(a => a.Structure))
                    if (b.Learn(h, lesson)) return $"learn {h.Id} {lesson} True";
                return $"learn {lesson} False";
            case 8:
                var skill = (SkillKind)rng.Next(Skirmish.SkillKinds);
                return $"skill {skill} {cell} {b.UseSkill(men, skill, cell)}";
        }
        return RandomOrder(b, key, false);
    }

    private static void CheckRemakeActors(Skirmish b)
    {
        foreach (var a in b.Actors)
        {
            if (!a.Alive && (Skirmish.LessonOf(a) != null || a.Forge?.Any(k => k != 0xff) == true))
                throw new InvalidOperationException($"dead building queue {a.Id}");
            if (a.Alive && (!double.IsFinite(a.SkillWait) || a.SkillWait is < 0 or > 140))
                throw new InvalidOperationException($"skill timer {a.Id} {a.SkillWait}");
        }
    }
}
