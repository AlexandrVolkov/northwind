using System.Buffers.Binary;
using Godot;
using Northwind;

public partial class TestRunner
{
    /// <summary>Moments of a fight that the comparison of whole passes with NORWIND.EXE found (docs/war-differences.md, 25.12): the shot at a target that dies during the swing, the state of a beast at rest that has seen an
    /// enemy, a unit that dies in its first turn, the cells of an open pit,
    /// the counter fs:[10] of the scripts of the effects and the rocks in the pass of their pool. The journals before the version 16 keep the old rules.</summary>
    private void BattleTurnChecks()
    {
        foreach (bool old in new[] { false, true })
        {
            string name = old ? "Before the version 16" : "Now"; Skirmish Fresh() { var b = CreateFundedSkirmish(); b.Rules.OldLostShot = b.Rules.OldBeastState = b.Rules.OldFirstTurn = b.Rules.OldPits = b.Rules.OldEffectPass = old; b.AiEnabled = false; b.LocalVictory = false; return b; }
            using (var battle = Fresh())
            {
                var (at, far) = OpenPlace(battle, 5);
                var archer = battle.SpawnForTest(1, at, 0, "ARMY__02.DAT"); var target = battle.SpawnForTest(1, far, 1, "ARMY__02.DAT"); byte me = archer.Record[3], foe = target.Record[3];
                battle.Diplomacy.Hostile[me] |= 1u << foe; battle.Diplomacy.Hostile[foe] |= 1u << me; battle.Attack([archer.Id], target.Id);
                int Arrows() => battle.Stones.Count(s => s[0] == 2 && s[1] == 0 && s[2] == me); int n = 0;
                while (n++ < 400 && !((archer.Record[0x2d] & 15) == 3 && archer.Record[0x24] == 1)) { target.Record[0x19] = 10; battle.Advance(1 / 18.2); }
                Check(n < 400 && Arrows() == 0, $"{name}: the archer swings at his target (+2D {archer.Record[0x2d]:X2}, +24 {archer.Record[0x24]:X2})");
                target.Record[0x19] = 0; int most = 0; for (int t = 0; t < 40; t++) { battle.Advance(1 / 18.2); most = Math.Max(most, Arrows()); }
                Check(!target.Alive && most == (old ? 0 : 1), $"{name}: the target died during the swing, {(old ? "the shot is lost" : "the arrow flies to the point of 93DF all the same")} ({most})");
            }
            using (var battle = Fresh())
            {
                // Two arrows end on one man in the same pass of the pool: the first kills him, the second (61F..64D) finds him standing without health and turns into a spark as well.
                var (at, _) = OpenPlace(battle, 3); var man = battle.SpawnForTest(1, at, 0, "ARMY__02.DAT"); battle.Advance(1 / 18.2); man.Record[0x19] = 1;
                foreach (int k in new[] { 0, 1 })
                {
                    var arrow = new byte[0x22]; arrow[0] = 2; arrow[2] = 9; arrow[5] = (byte)(man.Record[0x0d] & 3); arrow[0x12] = 1; arrow[0x17] = 4; man.Record.AsSpan(4, 4).CopyTo(arrow.AsSpan(7)); man.Record.AsSpan(8, 4).CopyTo(arrow.AsSpan(0xc)); battle.Stones.Add(arrow);
                }
                battle.Advance(1 / 18.2); int sparks = battle.Stones.Count(r => r[1] == 0 && r[0] == 4);
                Check(!man.Alive && sparks == (old ? 1 : 2), $"{name}: two arrows on one man, {(old ? "the second goes past the dead" : "both strike")} ({sparks} sparks)");
            }
            using (var battle = Fresh())
            {
                // A building worn out by its script counts down FFh..FAh and falls without the port's debris: an arrow that ends on it in that time does not make it a beaten one.
                var house = battle.Actors.First(a => a.Alive && a.Structure && a.Team == 1 && a.Source.TemplateName == "Ферма"); house.Record[0x19] = 0xff; house.Collapsing = true;
                var arrow = new byte[0x22]; arrow[0] = 2; arrow[2] = 9; arrow[5] = (byte)(house.Record[0x0d] & 3); arrow[0x12] = 1; arrow[0x17] = 4; house.Record.AsSpan(4, 4).CopyTo(arrow.AsSpan(7)); house.Record.AsSpan(8, 4).CopyTo(arrow.AsSpan(0xc)); battle.Stones.Add(arrow);
                battle.Advance(1 / 18.2);
                Check(!house.Struck && (old || arrow[0] is 4 or 5), $"{name}: an arrow on a building that falls apart {(old ? "goes past it" : "makes a spark and does not beat it down")} (effect {arrow[0]:X2}, struck {house.Struck})");
            }
            using (var battle = Fresh())
            {
                var (at, far) = OpenPlace(battle, 1);   // D9E1..D9F5: on the ground of the class 1 an enemy is seen from less than 30h
                var wolf = battle.SpawnForTest(4, at, 4, "ARMY__05.DAT"); var prey = battle.SpawnForTest(1, far, 0, "ARMY__02.DAT"); byte me = wolf.Record[3], foe = prey.Record[3];
                battle.Diplomacy.Hostile[me] |= 1u << foe; battle.Diplomacy.Hostile[foe] |= 1u << me; battle.Diplomacy.Relations[me, foe] = battle.Diplomacy.Relations[foe, me] = 1; int n = 0;
                while (n++ < 40 && BinaryPrimitives.ReadUInt32LittleEndian(wolf.Record.AsSpan(0x1c)) != prey.Id) battle.Advance(1 / 18.2);
                Check(n < 40 && (wolf.Record[0x14] & 7) == 0 && wolf.Record[0x15] == (old ? 1 : 0), $"{name}: the wolf at rest has seen the soldier: +14 {wolf.Record[0x14]:X2}, +15 {wolf.Record[0x15]:X2} (82C3 with BL = FFh of FS:129 takes the phase back to 0)");
            }
            using (var battle = Fresh())
            {
                var (at, _) = OpenPlace(battle, 3); var man = battle.SpawnForTest(1, at, 0, "ARMY__02.DAT"); man.Record[0x14] |= 0x80;
                var water = (from y in Enumerable.Range(2, battle.Map.Height - 4) from x in Enumerable.Range(2, battle.Map.Width - 4) let c = new Vector2I(x, y) where man.Parameters[0x58 + (battle.TerrainByte(c) & 7)] == 0
                    && Enumerable.Range(0, 3).All(p => battle.Occupancy.Cells[p * battle.Map.Width * battle.Map.Height + y * battle.Map.Width + x] == 0) select c).First();
                Teleport(battle, man, (uint)(water.X * 32 + 16), (uint)(water.Y * 32 + 16)); battle.Advance(1 / 18.2);
                Check(man.Record[0x19] == 0 && man.Record[0x14] == (old ? 0x80 : 0), $"{name}: the new soldier on ground he cannot stand on loses his health in his first turn (91FE), +14 {man.Record[0x14]:X2}");
            }
            {
                var rules = GameData.Read<SkirmishRules>("res://data/skirmish.json"); rules.Pits = rules.Fauna = true; rules.OldPits = rules.OldEffectPass = old;
                using var battle = new Skirmish(GameData.Read<MapData>("res://assets/imported/map.json"), GameData.Read<ScenarioData>("res://assets/imported/scenario.json"), GameData.Read<TemplatesData>("res://assets/imported/templates.json"), rules);
                battle.AiEnabled = false; var pit = battle.Pits[0]; int n = battle.Map.Width * battle.Map.Height; var victim = battle.Actors.First(a => a.Team == 1 && a.Alive && !a.Structure && !a.Worker);
                uint At(int o) => BinaryPrimitives.ReadUInt32LittleEndian(pit.AsSpan(o)); int corner = (int)(At(8) >> 5) * battle.Map.Width + (int)(At(4) >> 5);
                uint[] Walkers() => [.. new[] { 0, -1, -battle.Map.Width, -battle.Map.Width - 1 }.Select(d => battle.Occupancy.Cells[n + corner + d]).Where(v => v != 0).Distinct()];
                battle.Advance(1 / 18.2);   // the first pass puts the bridge under the pit on the planes (docs/siege.md)
                Teleport(battle, victim, At(4), At(8)); int t = 0; while (t++ < 300 && pit[0x15] != 2) battle.Advance(1 / 18.2);
                uint place = battle.LooseObjects.Where(l => ReferenceEquals(l.Record, pit)).Select(l => (uint)l.Place).First(); var open = Walkers(); var cells = Enumerable.Range(0, n).Count(k => battle.Occupancy.Cells[n + k] == place);
                Check(!victim.Alive && pit[0x15] == 2 && (old ? open.Length == 0 && cells == 0 : cells == 4), $"{name}: the open pit {(old ? "leaves its cells free, one can walk over the hole" : "holds its four cells on the plane of the walkers (87E)")} ({cells})");
                t = 0; while (t++ < 400 && pit[0x15] != 0) battle.Advance(1 / 18.2);
                Check(pit[0x15] == 0 && Enumerable.Range(0, n).All(k => battle.Occupancy.Cells[n + k] != place), $"{name}: the pit has closed and gives the cells back (after {t} updates)");
            }
            using (var battle = Fresh())
            {
                // Fx1012 (1052): the picture moves on when fs:[10] is even, in both steps of the update; a record of the pool goes on when its slot comes.
                var rock = new byte[0x22]; rock[0] = 0x18; rock[5] = 1; BinaryPrimitives.WriteUInt16LittleEndian(rock.AsSpan(3), 0x18c); BinaryPrimitives.WriteUInt32LittleEndian(rock.AsSpan(7), 320); BinaryPrimitives.WriteUInt32LittleEndian(rock.AsSpan(0xc), 320);
                BinaryPrimitives.WriteUInt32LittleEndian(rock.AsSpan(0x12), 400); BinaryPrimitives.WriteUInt32LittleEndian(rock.AsSpan(0x18), 0x100); rock[0x16] = 3; rock[0x17] = 5; battle.Stones.Add(rock);
                if (((battle.UpdateCounter + 1) & 1) != 0) battle.Advance(1 / 18.2); int start = BinaryPrimitives.ReadUInt16LittleEndian(rock.AsSpan(3)); var frames = new List<int>();
                for (int k = 0; k < 4; k++) { battle.Advance(1 / 18.2); frames.Add((BinaryPrimitives.ReadUInt16LittleEndian(rock.AsSpan(3)) - start + 10) % 5); }
                Check(frames.SequenceEqual(old ? [1, 2, 3, 4] : [2, 2, 4, 4]), $"{name}: the pictures of a falling rock ({string.Join(' ', frames)})");
            }
        }
    }
    /// <summary>Two cells of one row, <paramref name="apart"/> from each other, on open ground (the class 1: a wolf stands on no other), with nothing round them, away from the settlements.</summary>
    private static (Vector2I, Vector2I) OpenPlace(Skirmish battle, int apart)
    {
        var home = battle.Hero.Cell;
        return (from y in Enumerable.Range(12, battle.Map.Height - 24) from x in Enumerable.Range(12, battle.Map.Width - 24) let at = new Vector2I(x, y)
            where Math.Max(Math.Abs(x - home.X), Math.Abs(y - home.Y)) > 20 && battle.Actors.All(a => Math.Max(Math.Abs(a.Cell.X - x), Math.Abs(a.Cell.Y - y)) > 14)
                && Enumerable.Range(-1, apart + 3).All(d => Enumerable.Range(-1, 3).All(e => (battle.TerrainByte(at + new Vector2I(d, e)) & 7) == 1 && battle.CanStand(battle.Hero, at + new Vector2I(d, e)))) select (at, at + new Vector2I(apart, 0))).First();
    }
}
