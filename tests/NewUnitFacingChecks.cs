using System.Text.Json;
using Godot;
using Northwind;

public partial class TestRunner
{
    /// <summary>The direction and the frame of a new unit (tests/fixtures/new-unit-facing.json: the real A758 with the scripts, tools/verify_new_unit_facing.py) and what the castle, the barracks, a machine and a mage of the skirmish make.</summary>
    private void NewUnitFacingChecks()
    {
        using var fixture = GameData.Read<JsonDocument>("res://tests/fixtures/new-unit-facing.json"); using var b = CreateFundedSkirmish(); b.AiEnabled = false; double dt = 1 / b.Rules.TicksPerSecond;
        var templates = GameData.Read<TemplatesData>("res://assets/imported/templates.json"); byte[] Dat(int army, int index) => Convert.FromHexString(templates.Armies[$"ARMY__0{army}.DAT"].Templates[index].RawRecordHex);
        var free = b.PlayerCastle.Cell + new Vector2I(7, 7); int same = 0; var wrong = new List<string>();
        foreach (var c in fixture.RootElement.GetProperty("created").EnumerateArray())
        {
            int army = c.GetProperty("army").GetInt32(), template = c.GetProperty("template").GetInt32(); uint pushed = c.GetProperty("pushed").GetUInt32(); if (army == 3) continue;   // the phantoms: SummonPhantom below
            var x86 = Convert.FromHexString(c.GetProperty("record").GetString()!); var unit = b.SpawnForTest(template, free, 0, $"ARMY__0{army}.DAT", (byte)pushed); var r = unit.Record;
            bool worker = Convert.ToUInt32(BitConverter.ToUInt16(Dat(army, template), 0x40) & 0xf00) == 0x300;   // their +0F is written by OriginalWorkerDelivery.InitializeEmpty at the release
            // Every byte of the record but the place, the length (+10), the random byte (+2E) and the cursor of the route +28: A758 leaves 0 there, the port "no route"; 70E4..70EF writes the same FFFFFFFF at the first step before anything reads it.
            var bad = Enumerable.Range(0, Math.Min(r.Length, x86.Length)).Where(k => k is not (>= 4 and < 0xe) and not (>= 0x10 and < 0x14) and not (>= 0x28 and < 0x2c) and not 0x2e && (k != 0xf || !worker) && r[k] != x86[k]).ToArray(); if (bad.Length == 0) same++; else wrong.Add($"{army}:{template}/{pushed:X} [{string.Join(",", bad.Select(k => $"{k:X}:{r[k]:X}/{x86[k]:X}"))}]");
            b.Occupancy.ClearReference(unit.Id); b.Actors.Remove(unit);
        }
        Check(same == 170 && wrong.Count == 0, $"The new units of both armies have the direction and the frame of A758 ({same}; {string.Join(" ", wrong.Where((_, k) => k % 10 == 0))})");
        int makers = 0;
        foreach (var c in fixture.RootElement.GetProperty("recruits").EnumerateArray())
        {
            var x86 = Convert.FromHexString(c.GetProperty("record").GetString()!); if ((Dat(c.GetProperty("army").GetInt32(), c.GetProperty("producer").GetInt32())[0x70] & 7) == x86[0x25]) makers++;
        }
        Check(makers == fixture.RootElement.GetProperty("recruits").GetArrayLength() && makers == 75, $"A98B: DAT[70] of the producer is the direction of the recruit ({makers})");
        // The castle of the enemy lets a worker out (22F76 writes the order): he looks in the direction 3. The player's recruits begin to step aside in the same update (RecruitStepsAway, an adapter).
        var castle = b.Actors.First(a => a.Team == 1 && a.Alive && a.Source.TemplateIndex == 2 && a.Structure); var known = b.Actors.Select(a => a.Id).ToHashSet(); castle.Record[0x22] = 10; castle.Record[0x14] = (byte)(castle.Record[0x14] & 7 | 0x60);
        SkirmishActor? born = null; for (int t = 0; t < 3000 && born == null; t++) { b.Advance(dt); born = b.Actors.FirstOrDefault(a => !known.Contains(a.Id) && a.Worker); }
        Check(born != null && (born.Record[0x25] & 7) == 3 && BitConverter.ToUInt16(born.Record, 1) == 0x496 + 3 * 11, $"The worker of the castle looks in the direction 3 ({born?.Record[0x25] & 7}, frame {(born == null ? 0 : BitConverter.ToUInt16(born.Record, 1)):X})");
        // The player's castle: 3 as well, with the adapter that sends the recruit aside switched off, and the first step of the adapter is what turns him.
        b.GrantPeople(20); b.FlowAdapters = false; known = b.Actors.Select(a => a.Id).ToHashSet(); bool ordered = b.QueueWorker(); born = null;
        for (int t = 0; t < 3000 && born == null; t++) { b.Advance(dt); born = b.Actors.FirstOrDefault(a => !known.Contains(a.Id) && a.Worker && a.Team == 0); }
        Check(ordered && born != null && (born.Record[0x25] & 7) == 3 && BitConverter.ToUInt16(born.Record, 1) == 0x496 + 3 * 11, $"The worker of the player's castle looks in the direction 3 ({born?.Record[0x25] & 7})");
        var barracks = b.BuildBarracks(Enumerable.Range(0, 900).Select(k => b.PlayerCastle.Cell + new Vector2I(k % 30 - 15, k / 30 - 15)).First(c => (c - b.PlayerCastle.Cell).Length() > 7 && b.ProbeBarracks(c).Status == ConstructionPlacementStatus.Clear))!; for (int t = 0; t < 4000 && barracks.ConstructionRemaining > 0; t++) b.Advance(dt);
        known = b.Actors.Select(a => a.Id).ToHashSet(); ordered = b.QueueBarracksMilitia(barracks); born = null;
        for (int t = 0; t < 3000 && born == null; t++) { b.Advance(dt); born = b.Actors.FirstOrDefault(a => !known.Contains(a.Id) && a.Team == 0 && a.Source.TemplateIndex == 0); }
        Check(ordered && born != null && (born.Record[0x25] & 7) == 4, $"The soldier of the barracks looks in the direction 4 ({ordered}, {born?.Record[0x25] & 7})"); b.FlowAdapters = true;
        // 894B..8953 and 2EF3..2EFB: back at the machine, back at the mage.
        int Side(SkirmishActor from, SkirmishActor to) { var d = to.Position - from.Position; int x = Math.Sign((int)d.X), y = Math.Sign((int)d.Y); return Enumerable.Range(0, 8).First(k => OriginalSpotFinder.Directions[2 * k] == x && OriginalSpotFinder.Directions[2 * k + 1] == y); }
        var mage = b.SpawnForTest(11, free, 0); int looked = 0; for (int k = 0; k < 6; k++) if (b.SummonPhantom(mage) is { } phantom && (phantom.Record[0x25] & 7) == (Side(mage, phantom) + 4 & 7) && BitConverter.ToUInt16(phantom.Record, 1) == BitConverter.ToUInt16(phantom.Parameters, 0x48) + (phantom.Record[0x25] & 7) * phantom.Parameters[0x4a]) looked++;
        Check(looked == 6, $"The phantom looks back at the mage ({looked} of 6)");
        var engine = b.SpawnForTest(16, b.PlayerCastle.Cell + new Vector2I(-8, 9), 0); engine.Record[0x31] = 0; engine.Record[0x19] = (byte)(engine.Parameters[0x45] / 2 - 1); known = b.Actors.Select(a => a.Id).ToHashSet(); b.Advance(dt);
        var crew = b.Actors.FirstOrDefault(a => !known.Contains(a.Id) && a.Source.TemplateIndex == 0); Check(crew != null && (crew.Record[0x25] & 7) == (Side(engine, crew) + 4 & 7), $"The crew looks back at the machine ({crew?.Record[0x25] & 7})");
        // 9B2..9BE: a carrier that is hit is a worker again and goes on looking where it looked (BL = +25).
        var carrier = b.SpawnForTest(8, free + new Vector2I(3, 0), 0, "ARMY__02.DAT", 5); carrier.Record[0x17] |= 1; carrier.Record[0x31] = 1; for (int t = 0; t < 4 && carrier.Record[0xe] == 8; t++) b.Advance(dt);
        Check(carrier.Record[0xe] == 10 && (carrier.Record[0x25] & 7) == 5 && BitConverter.ToUInt16(carrier.Record, 1) == 0x496 + 5 * 11, $"The carrier becomes a worker with the frame of its direction (template {carrier.Record[0xe]}, {carrier.Record[0x25] & 7}, frame {BitConverter.ToUInt16(carrier.Record, 1):X})");
        b.Rules.NorthRecruits = true; var old = b.SpawnForTest(0, free + new Vector2I(3, 3), 0, "ARMY__02.DAT", 5); Check((old.Record[0x25] & 7) == 0, "A journal before the version 12: the unit looks north"); b.Rules.NorthRecruits = false;
    }
}
