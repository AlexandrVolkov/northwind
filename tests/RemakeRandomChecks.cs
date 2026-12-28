using Godot;
using Northwind;

public partial class TestRunner
{
    private static string RemakePreparationOrder(Skirmish b)
    {
        b.SetAutoGrades(false);
        var own = b.Actors.Where(a => a.Team == 0 && a.Alive && !a.Removed).ToArray();
        if (!b.PlayerCastle.Standing) return "wait castle";
        string Build(int kind, string name, Func<Vector2I, SkirmishActor?> create, ResourceQuad price)
        {
            if (!b.CanAfford(price))
            {
                // Sell a surplus through the ordinary market, while retaining materials for construction.
                if (b.Gold < price.Third && b.Metal >= price.First + 200 && b.Metal > 400)
                    return $"prepare-trade metal {b.Trade(false, false, 1)}";
                if (b.Gold < price.Third && b.Wood >= price.Second + 200 && b.Wood > 400)
                    return $"prepare-trade wood {b.Trade(true, false, 1)}";
                return $"wait {name} wallet={b.Resources}";
            }
            var home = b.PlayerCastle.Cell;
            for (int r = 6; r <= 18; r++)
                for (int x = -r; x <= r; x++)
                    for (int y = -r; y <= r; y++)
                    {
                        if (Math.Max(Math.Abs(x), Math.Abs(y)) != r) continue;
                        var cell = home + new Vector2I(x,y);
                        if (cell.X < 1 || cell.Y < 1 || cell.X >= b.Map.Width-1 || cell.Y >= b.Map.Height-1) continue;
                        if (own.Any(a => a.Structure && a.Cell.DistanceSquaredTo(cell) < 36)) continue;
                        if (b.ProbeIndex(kind, cell).Status == ConstructionPlacementStatus.Clear)
                            return $"prepare-{name} {cell} {create(cell) != null}";
                    }
            return $"wait {name} site";
        }
        if (own.Count(a => a.Index02 == 9) < 2)
            return Build(9, "farm", b.BuildFarm, Skirmish.Price(b.FarmTemplate));
        var barracks = own.FirstOrDefault(a => a.Index02 == 3);
        if (barracks == null) return Build(3, "barracks", b.BuildBarracks, Skirmish.Price(b.BarracksTemplate));
        if (barracks.ConstructionRemaining > 0) return "wait barracks";
        var smithy = own.FirstOrDefault(a => a.Smithy);
        if (smithy == null) return Build(12, "smithy", b.BuildSmithy, Skirmish.SmithyPrice);
        if (!Skirmish.IsSmithy(smithy)) return "wait smithy";
        if (b.UpgradeLevel(b.Rules.PlayerSlot, UpgradeKind.FootAttack) == 0)
        {
            if (b.Forging(b.Rules.PlayerSlot, UpgradeKind.FootAttack)) return "wait forge";
            return $"prepare-forge {b.Forge(smithy, UpgradeKind.FootAttack)}";
        }
        if (!b.HasLearned(b.Rules.PlayerSlot, SkillKind.Shields))
        {
            if (b.Learning(b.Rules.PlayerSlot, SkillKind.Shields)) return "wait lesson";
            return $"prepare-learn {b.Learn(barracks, SkillKind.Shields)}";
        }
        if (own.Any(a => !a.Structure && b.SkillReady(a, SkillKind.Shields)))
            return $"prepare-skill {b.UseSkill(own.Where(a => !a.Structure).Select(a => a.Id), SkillKind.Shields)}";
        var lab = own.FirstOrDefault(a => a.Index02 == 12 && !a.Smithy);
        if (lab == null) return Build(12, "laboratory", c => b.BuildIndex(12, c), Skirmish.Price(b.TemplateOf(12)));
        if (!Skirmish.IsPlayerLab(lab)) return "wait laboratory";
        if (lab.Record[0x22] == 0) return $"prepare-staff {b.StaffLab(lab, 1)}";
        b.SetLabPace(lab, true);
        if (lab.Record[0x15] != 0)
        {
            if (b.Gold < Skirmish.LabPayment(lab) && b.Metal > 400) return $"prepare-trade metal {b.Trade(false, false, 1)}";
            if (b.Gold < Skirmish.LabPayment(lab) && b.Wood > 400) return $"prepare-trade wood {b.Trade(true, false, 1)}";
            return "wait research";
        }
        var row = b.ResearchRows().OrderBy(r => r.Cost).FirstOrDefault();
        return row == null ? "wait research tree" : $"prepare-research {row.Id} {b.StartResearch(lab, row)}";
    }

    private static string RemakeOrder(Skirmish b, int key, int tick)
    {
        var rng = new Random(key);
        if (tick % 50 != 0 || b.CurrentDialog() != null) return RandomOrder(b, key, false);
        var own = b.Actors.Where(a => a.Team == 0 && a.Standing && !a.Removed).ToArray();
        var men = own.Where(a => !a.Structure && !a.Worker).Select(a => a.Id).ToArray();
        var home = b.PlayerCastle.Standing ? b.PlayerCastle.Cell : b.Hero.Cell;
        var cell = new Vector2I(Math.Clamp(home.X + rng.Next(-8, 9), 1, b.Map.Width-2),
            Math.Clamp(home.Y + rng.Next(-8, 9), 1, b.Map.Height-2));
        Vector2I Site(int kind)
        {
            for (int i = 0; i < 64; i++)
            {
                var spot = new Vector2I(Math.Clamp(home.X + rng.Next(-12, 13), 1, b.Map.Width - 2),
                    Math.Clamp(home.Y + rng.Next(-12, 13), 1, b.Map.Height - 2));
                if (b.ProbeIndex(kind, spot).Status == ConstructionPlacementStatus.Clear) return spot;
            }
            return cell;
        }
        switch (rng.Next(17))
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
                cell = Site(13);
                return $"tower {tower} {cell} {b.BuildTower(tower, cell) != null}";
            case 6:
                var smith = own.FirstOrDefault(Skirmish.IsSmithy);
                if (!b.KnowsSmithy(b.Rules.PlayerSlot))
                {
                    if (own.Any(a => a.Index02 == 3)) return "wait barracks";
                    return $"barracks {b.BuildBarracks(Site(3)) != null}";
                }
                if (smith == null)
                {
                    cell = Site(12);
                    return $"smithy {cell} {b.BuildSmithy(cell) != null}";
                }
                var upgrade = Enum.GetValues<UpgradeKind>()[rng.Next(Enum.GetValues<UpgradeKind>().Length)];
                return $"forge {smith.Id} {upgrade} {b.Forge(smith, upgrade)}";
            case 7:
                var lesson = (SkillKind)rng.Next(Skirmish.SkillKinds);
                foreach (var h in own.Where(a => a.Structure))
                    if (b.Learn(h, lesson)) return $"learn {h.Id} {lesson} True";
                return $"learn {lesson} False";
            case 8:
                var skill = (SkillKind)rng.Next(Enum.GetValues<SkillKind>().Length);
                return $"skill {skill} {cell} {b.UseSkill(men, skill, cell)}";
            case 9 when b.PlayerCastle.Standing && own.Count(a => a.Index02 == 9) < 4:
                return $"farm {b.BuildFarm(Site(9)) != null}";
            case 10:
                var house = own.FirstOrDefault(a => a.Index02 == 3 && a.ConstructionRemaining <= 0);
                if (house == null) return $"barracks {b.BuildBarracks(Site(3)) != null}";
                return $"hire-foot {b.OrderUnit(house, 0) && b.StartProduction(house)}";
            case 11 when own.FirstOrDefault(a => a.Structure) is {} building:
                var upgradeHouse = own.Where(a => a.Structure).ToArray();
                building = upgradeHouse[rng.Next(upgradeHouse.Length)];
                return $"improve {building.Id} {b.Improve(building)}";
            case 12:
                bool wood = rng.Next(2) == 0, buy = rng.Next(2) == 0;
                int loads = rng.Next(1, 3);
                return $"trade {wood} {buy} {loads} {b.Trade(wood, buy, loads)}";
            case 13:
                var gift = Skirmish.Gifts[rng.Next(Skirmish.Gifts.Length)];
                return $"gift {gift} {b.ChooseGift(gift)}";
            case 14:
                bool auto = rng.Next(2) == 0;
                b.SetAutoGrades(auto);
                return $"autogrades {auto}";
            case 15:
                var lab = own.FirstOrDefault(Skirmish.IsPlayerLab);
                if (lab == null) return $"laboratory {b.BuildIndex(12, Site(12)) != null}";
                var rows = b.ResearchRows();
                if (rows.Count == 0) return "wait research";
                var row = rows[rng.Next(rows.Count)];
                return $"research {lab.Id} {row.Id} {b.StartResearch(lab, row)}";
            case 16:
                var staffed = own.FirstOrDefault(Skirmish.IsPlayerLab);
                if (staffed == null) break;
                bool full = rng.Next(2) == 0;
                bool pace = b.SetLabPace(staffed, full);
                int change = rng.Next(2) == 0 ? 1 : -1;
                return $"staff {staffed.Id} {full} {change} {pace && b.StaffLab(staffed, change)}";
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
