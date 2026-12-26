using Godot;
using Northwind;

public partial class TestRunner
{
    /// <summary>The wolves and bears of slots 6/7 (docs/fauna.md): neutral team at war with everyone, roam, bite, a bear's death opens the ballista research.</summary>

    /// <summary>The player declares war on Rufin (a repeated attack order) and the forest — his allies — goes to war with him too.</summary>
    private static void DeclareWarOnRufin(Skirmish battle)
    {
        var mage = battle.SceneryObjects.First(Skirmish.IsMage); var hero = battle.Hero;
        battle.Attack([hero.Id], mage.Id); battle.Attack([hero.Id], mage.Id);
        for (int t = 0; t < 20; t++) battle.Advance(1 / 18.2);
        battle.Stop([hero.Id]);   // the order would lead him to Rufin: a wolf strikes the point where the hero stands (1481, 982B), a walking hero is missed
    }
    private void FaunaChecks()
    {
        var rules = GameData.Read<SkirmishRules>("res://data/skirmish.json"); rules.Fauna = true;
        using var battle = new Skirmish(GameData.Read<MapData>("res://assets/imported/map.json"), GameData.Read<ScenarioData>("res://assets/imported/scenario.json"),
            GameData.Read<TemplatesData>("res://assets/imported/templates.json"), rules);
        void Run(double seconds) { for (int t = 0; t < (int)(seconds * 18.2); t++) battle.Advance(1 / 18.2); }
        var wolves = battle.Animals.Count(a => a.Source.TemplateName == "Волк"); var bears = battle.Animals.Count(a => a.Source.TemplateName == "Медведь");
        Check(wolves == 39 && bears == 7, $"39 wolves and 7 bears load from slots 6 and 7 ({wolves}, {bears})");
        Check(battle.Animals.All(a => a.Team == 4 && !a.Structure && !a.Worker), "The animals are units of team 4");
        var wolf = battle.Animals.First(a => a.Source.TemplateName == "Волк");
        var hero = battle.Hero; int before = hero.Health;
        Check(!battle.Diplomacy.AtWar(7, 0) && !battle.Diplomacy.AtWar(6, 0), "The beasts are at peace with the player at the start");
        // In peace a wolf next to a worker (who does not fight) leaves him alone; after the war on Rufin it bites.
        battle.GrantPeople(5); battle.QueueWorker();
        for (int t = 0; t < (int)(60 * 18.2); t++) battle.Advance(1 / 18.2);
        var worker = battle.Actors.First(x => x.Team == 0 && x.Worker && x.Alive); int workerBefore = worker.Health;
        // At the wolf's own place, away from the soldiers who would strike a wolf in peace too (the beasts bear the DAT flag of a target for all).
        var wolfCell = wolf.Cell; var cell = wolfCell + new Vector2I(-1, 0);
        void Place(SkirmishActor a, Vector2I c) { battle.Occupancy.WriteFootprint(a.Parameters[3], a.Parameters[4], a.Record[0x0d], System.Buffers.Binary.BinaryPrimitives.ReadUInt32LittleEndian(a.Record.AsSpan(4)), System.Buffers.Binary.BinaryPrimitives.ReadUInt32LittleEndian(a.Record.AsSpan(8)), 0); System.Buffers.Binary.BinaryPrimitives.WriteUInt32LittleEndian(a.Record.AsSpan(4), (uint)(c.X * 32 + 16)); System.Buffers.Binary.BinaryPrimitives.WriteUInt32LittleEndian(a.Record.AsSpan(8), (uint)(c.Y * 32 + 16)); battle.Occupancy.WriteFootprint(a.Parameters[3], a.Parameters[4], a.Record[0x0d], (uint)(c.X * 32 + 16), (uint)(c.Y * 32 + 16), a.Id); }
        Place(worker, cell); worker.Goal = null; worker.Route.Clear();
        Run(20);
        Check(worker.Health == workerBefore && wolf.Alive, "In peace the wolf does not bite");
        // In peace the hero does not strike a wolf that stands beside him either (the wolves 4 are Rufin's, their script 2F7 does not hunt).
        Vector2I? spot = null;
        for (int r = 6; r < 16 && spot == null; r++)
            for (int dx = -r; dx <= r && spot == null; dx++) { var c = battle.PlayerCastle.Cell + new Vector2I(dx, r); if (battle.Inside(c + Vector2I.Right) && battle.CanStand(hero, c) && battle.CanStand(wolf, c + Vector2I.Right)) spot = c; }
        Check(spot != null, "A free place for the hero and a wolf beside him");
        Place(hero, spot!.Value); Place(wolf, spot.Value + Vector2I.Right); hero.Goal = null; hero.Route.Clear(); hero.Target = 0;
        int heroBefore = hero.Health; bool struck = false;
        for (int t = 0; t < 30 * 18; t++) { battle.Advance(1 / 18.2); struck |= hero.Target == wolf.Id || wolf.Target == hero.Id; }
        Check(!struck && wolf.Alive && hero.Health == heroBefore, "In peace the hero and the wolf beside him leave each other alone");
        DeclareWarOnRufin(battle);
        Check(wolf.Record[3] == 6 && wolf.Source.TemplateIndex == 4 && battle.Diplomacy.AtWar(6, 0) && !battle.Diplomacy.AtWar(7, 0), "War on Rufin is war with his own wolves (template 4, slot 6), not with the forest (21459 joins the two of the message)");
        for (int t = 0; t < 60 && (hero.Stepping || (hero.Record[0x14] & 0x47) != 0); t++) battle.Advance(1 / 18.2);   // the step after «Стоять» ends first: a wolf put beside a hero who leaves is left alone
        Check(!hero.Stepping && (hero.Record[0x14] & 0x47) == 0, "The hero stands before the wolf is put beside him");
        foreach (var d in new[] { Vector2I.Right, Vector2I.Left, Vector2I.Down, Vector2I.Up }) if (battle.CanStand(wolf, hero.Cell + d)) { Place(wolf, hero.Cell + d); break; }
        wolf.Goal = null; wolf.Route.Clear(); wolf.Stepping = false;
        Run(40);
        Check(hero.Health < before || !wolf.Alive, $"A wolf and the hero fight (hero {before} → {hero.Health}, wolf alive {wolf.Alive})");
        var bear = battle.Animals.First(a => a.Source.TemplateName == "Медведь");
        var tree = battle.DevelopmentTree(3);
        int ballista = OriginalTechRules.Find(tree, 0, 26);
        Check(ballista >= 0 && !OriginalTechRules.Researchable(tree).Contains(ballista), "The ballista cannot be researched before a bear is found");
        var near = battle.Actors.First(a => a.Team == 1 && a.Alive && !a.Structure && !a.Worker);
        System.Buffers.Binary.BinaryPrimitives.WriteUInt32LittleEndian(bear.Record.AsSpan(4), (uint)near.Position.X); System.Buffers.Binary.BinaryPrimitives.WriteUInt32LittleEndian(bear.Record.AsSpan(8), (uint)near.Position.Y);
        bear.Record[0x19] = 0;
        battle.Advance(1 / 18.2);   // 90EF at the next turn finds the health 0
        Check(OriginalTechRules.Researchable(tree).Contains(ballista), "A bear's death near the enemy opens the research of the ballista (event 200, kind 3)");
        var moved = battle.Animals.Count(a => a.Alive && a.Cell != new Vector2I((int)(a.Source.RawX >> 5), (int)(a.Source.RawY >> 5)));
        Check(moved > 2, $"The beasts roam: every 2048 steps of the world the garrison 209B0 of their participant sends some to a random cell ({moved} moved; docs/hermit-turn.md)");
        // A444 draws the random table [19EB] (256 bytes, 8-bit index) once every 256 updates of an animal (the key pointer + [19EA]): with a steady use of the stream per update every animal meets the same byte each
        // time, so whether a voice is heard in a run depends on the other consumers. The check therefore asks that the scripts reach A444 and that A444 plays the voice once the key and the random byte allow it.
        battle.Sounds.Clear(); int calls = battle.FaunaVoiceCalls; Run(30);
        battle.Sounds.Clear();   // the list holds 64 sounds and only the game screen empties it: the axes of 30 s fill it
        var voiced = battle.Animals.First(a => a.Alive && a.Source.TemplateName is "Волк" or "Медведь");
        for (int i = 0; i < 256 && !battle.Sounds.Any(s => s.Bank == "ARMY__05.FX"); i++) battle.FaunaVoice(voiced, 2, 0x700);   // BL = 0: the key always allows, BH = 7 as the script
        Check(battle.FaunaVoiceCalls > calls && battle.Sounds.Any(s => s.Bank == "ARMY__05.FX"), $"The animals' scripts reach A444 ({battle.FaunaVoiceCalls - calls} calls in 30 s) and an animal voice is heard (ARMY__05.FX)");
    }
}

public partial class TestRunner
{
    /// <summary>Animals in the forest go for units that come near; soldiers answer animals; a walking unit that is struck stops, fights, then goes on.</summary>
    private void FaunaBehaviourChecks()
    {
        var rules = GameData.Read<SkirmishRules>("res://data/skirmish.json"); rules.Fauna = true;
        using var battle = new Skirmish(GameData.Read<MapData>("res://assets/imported/map.json"), GameData.Read<ScenarioData>("res://assets/imported/scenario.json"),
            GameData.Read<TemplatesData>("res://assets/imported/templates.json"), rules);
        void Run(double seconds) { for (int t = 0; t < (int)(seconds * 18.2); t++) battle.Advance(1 / 18.2); }
        var hero = battle.Hero;
        DeclareWarOnRufin(battle);
        { var mage = battle.SceneryObjects.First(Skirmish.IsMage); System.Buffers.Binary.BinaryPrimitives.WriteUInt32LittleEndian(mage.Record.AsSpan(4), 48); System.Buffers.Binary.BinaryPrimitives.WriteUInt32LittleEndian(mage.Record.AsSpan(8), 48); }   // the wolves are the subject here: Rufin's lightning stays away
        // The nearest wolf in the forest, hero placed 8 cells from it on a standable cell.
        var wolf = battle.Animals.First(a => a.Source.TemplateName == "Волк" && battle.InForest(a));
        Vector2I? spot = null;
        int near0 = battle.IsBrainLed(wolf) ? 2 : 6, near1 = battle.IsBrainLed(wolf) ? 3 : 9;   // under the brain the wolf sees as far as its DAT[47] (3 cells), the adapter's forest rule reaches 12
        for (int r = near0; r <= near1 && spot == null; r++)
            for (int dx = -r; dx <= r && spot == null; dx++)
                { var c = wolf.Cell + new Vector2I(dx, r); if (battle.Inside(c) && battle.CanStand(hero, c) && !battle.InForestCell(c)) spot = c; }
        Check(spot != null, "A free cell 6..9 cells from a forest wolf exists");
        Teleport(battle, hero, (uint)(spot!.Value.X * 32 + 16), (uint)(spot.Value.Y * 32 + 16));
        Run(10);
        Check(wolf.Target == hero.Id || !wolf.Alive || wolf.Cell != new Vector2I((int)(wolf.Source.RawX >> 5), (int)(wolf.Source.RawY >> 5)), "A forest wolf goes for a unit that comes near");
        // A walking hero that is struck stops, fights the wolf, then resumes the walk.
        var goal = hero.Cell + new Vector2I(10, 0);
        if (!battle.CanStand(hero, goal)) goal = hero.Cell + new Vector2I(-10, 0);
        battle.Move([hero.Id], goal);
        Run(0.6);
        var biter = battle.Animals.First(a => a.Alive && a.Source.TemplateName == "Волк");
        var next = hero.Cell + new Vector2I(0, 1);
        System.Buffers.Binary.BinaryPrimitives.WriteUInt32LittleEndian(biter.Record.AsSpan(4), (uint)(next.X * 32 + 16)); System.Buffers.Binary.BinaryPrimitives.WriteUInt32LittleEndian(biter.Record.AsSpan(8), (uint)(next.Y * 32 + 16));
        biter.Target = hero.Id;
        int engaged = 0; for (int t = 0; t < 40 * 18; t++) { battle.Advance(1 / 18.2); if (hero.Target == biter.Id) engaged++; }
        Check(engaged > 0 || !biter.Alive, $"The struck hero engages the animal (target for {engaged} ticks)");
        Run(60);
        Check(Math.Max(Math.Abs(hero.Cell.X - goal.X), Math.Abs(hero.Cell.Y - goal.Y)) <= 3 || hero.ResumeGoal != null || hero.Goal != null, $"After the fight the hero goes on to {goal} (now {hero.Cell})");
    }
}

public partial class TestRunner
{
    /// <summary>The bird generators of the first map keep up to four birds each; the birds fly about and are neutral.</summary>
    private void BirdChecks()
    {
        var rules = GameData.Read<SkirmishRules>("res://data/skirmish.json"); rules.Fauna = true;
        using var battle = new Skirmish(GameData.Read<MapData>("res://assets/imported/map.json"), GameData.Read<ScenarioData>("res://assets/imported/scenario.json"),
            GameData.Read<TemplatesData>("res://assets/imported/templates.json"), rules);
        Check(battle.Generators.Count == 6 && battle.Birds.Count == 1, $"Six generators and one bird load ({battle.Generators.Count}, {battle.Birds.Count})");
        for (int t = 0; t < (int)(600 * 18.2); t++) battle.Advance(1 / 18.2);
        int alive = battle.Birds.Count(b => b.Alive);
        Check(alive > 1 && alive <= 24, $"The generators make birds, at most four per generator ({alive})");
        Check(battle.Birds.All(b => b.Record[3] == 7 && b.Team == 4 && Skirmish.IsBird(b) && !Skirmish.IsHiddenAnimal(b)), "Birds keep the owner of their generator (slot 7, as in the original) and are drawn");
        var bird = battle.Birds.First(b => b.Alive); var start = bird.Cell;
        for (int t = 0; t < 30 * 18; t++) battle.Advance(1 / 18.2);
        Check(battle.Birds.Any(b => b.Alive && (b.Stepping || b.Goal != null || b.Cell != new Vector2I((int)(b.Source.RawX >> 5), (int)(b.Source.RawY >> 5)))), "Birds fly about");
        var flown = battle.Birds.Where(b => b.Alive && battle.IsBrainLed(b)).ToList();
        long steps = Skirmish.OriginalBrainSteps; var cells = flown.Select(b => b.Cell).ToList();
        for (int t = 0; t < 60 * 18; t++) battle.Advance(1 / 18.2);
        if (battle.BirdBrain) Check(flown.Count > 0 && Skirmish.OriginalBrainSteps > steps && flown.Where((b, i) => b.Alive && b.Cell != cells[i]).Count() >= 1, $"The birds fly by the original services 12B29/12AE1 under the brain ({flown.Count} birds, {Skirmish.OriginalBrainSteps - steps} steps)");
        Check(!battle.Actors.Any(a => a.Team == 0 && a.Alive && a.Target != 0 && battle.Find(a.Target) is { } t && Skirmish.IsBird(t)), "Nobody attacks the birds");
    }
}

public partial class TestRunner
{
    /// <summary>The decorations of slots 6 and 7 load as neutral scenery and survive a few minutes.</summary>
    private void SceneryChecks()
    {
        var rules = GameData.Read<SkirmishRules>("res://data/skirmish.json"); rules.Fauna = true;
        using var battle = new Skirmish(GameData.Read<MapData>("res://assets/imported/map.json"), GameData.Read<ScenarioData>("res://assets/imported/scenario.json"),
            GameData.Read<TemplatesData>("res://assets/imported/templates.json"), rules);
        Check(battle.SceneryObjects.Count == 7, $"Seven decorations load: jugs, a chest, a manuscript, the mage ({battle.SceneryObjects.Count})");
        Check(battle.SceneryObjects.All(a => a.Scenery && a.Alive && a.Record[3] == 6), "The decorations keep the owner of their record (slot 6, the mage's too)");
        for (int t = 0; t < (int)(120 * 18.2); t++) battle.Advance(1 / 18.2);
        Check(battle.SceneryObjects.All(a => a.Alive), "The decorations stay standing");
    }
}

public partial class TestRunner
{
    /// <summary>The rockfall trap drops rocks on a unit below it and strikes the cell.</summary>
    private void RockfallChecks()
    {
        var rules = GameData.Read<SkirmishRules>("res://data/skirmish.json"); rules.Pits = true; rules.Fauna = true;
        using var battle = new Skirmish(GameData.Read<MapData>("res://assets/imported/map.json"), GameData.Read<ScenarioData>("res://assets/imported/scenario.json"),
            GameData.Read<TemplatesData>("res://assets/imported/templates.json"), rules);
        Check(battle.Rockfalls.Count == 1, $"The rockfall of the first map loads ({battle.Rockfalls.Count})");
        for (int t = 0; t < 100; t++) battle.Advance(1 / 18.2);
        Check(battle.Rocks.Count == 0, "Without anyone below, no rock falls");
        var fall = battle.Rockfalls[0]; var hero = battle.Hero;
        var below = new Vector2I((int)(System.Buffers.Binary.BinaryPrimitives.ReadUInt32LittleEndian(fall.AsSpan(4)) >> 5), (int)(System.Buffers.Binary.BinaryPrimitives.ReadUInt32LittleEndian(fall.AsSpan(8)) >> 5) + 2);
        Teleport(battle, hero, (uint)(below.X * 32 + 16), (uint)(below.Y * 32 + 16));   // the trap looks at the occupancy planes (FS:14B), not at the record
        int before = hero.Health, rocks = 0;
        for (int t = 0; t < 40 * 18; t++) { battle.Advance(1 / 18.2); rocks = Math.Max(rocks, battle.Rocks.Count); }
        Check(rocks > 0, $"Rocks fall on a unit below (up to {rocks} in the air)");
        for (int t = 0; t < 40 * 18 && battle.Rocks.Count > 0; t++) { battle.Advance(1 / 18.2); }
        // CF41 / CF77 (D0D5, the tile class 6 under a castle): the catalog of the first map has no such tile, so nothing is stamped; with a class-6 tile added the rectangle is blended
        var stampMap = GameData.Read<MapData>("res://assets/imported/map.json");
        var stampProperties = Convert.FromHexString(stampMap.SegmentPropertiesHex);
        var stampConstants = GameData.Read<OriginalTerrainData>("res://data/original_terrain.json");
        Check(new OriginalTerrainCatalog(stampProperties, stampConstants).FindTile(6, 0) == -1, "No tile of class 6 in the catalog of the first map (D0D5 stamps nothing there)");
        var extended = stampProperties.Concat(new byte[] { 6, 0, 0x11, 0x11, 0, 0, 0, 0 }).ToArray();
        var stampCatalog = new OriginalTerrainCatalog(extended, stampConstants);
        Check(stampCatalog.FindTile(6, 0) == stampProperties.Length / 8, "FindTile finds the first class-6 tile with equal turned bytes 2 and 3");
        var stampCells = (uint[])stampMap.Cells.Clone();
        int stamped = stampCatalog.StampClass(stampCells, (byte)stampMap.Width, (byte)stampMap.Height, 6, 0, 20, 20, 3, 3);
        // the synthetic catalog has no variants for the neighbours' blends, so CD72 fails and (as in the original) nothing is committed
        Check(stamped == 0 && stampCells.SequenceEqual(stampMap.Cells), $"A blend without variants commits nothing ({stamped} cells)");
        // D740: a blow of strength 10 on a living object with defence 3 takes 7 health and sets the flags (kind 1 << 3) | 3; a dead one is left alone
        var target = new byte[0x40]; var template = new byte[0x80]; target[0x19] = 20; template[0x44] = 3;
        OriginalCatapultRules.Blow(target, template, 10, 1);
        Check(target[0x19] == 13 && (target[0x17] & 0x1f) == 0x0b, $"The blow D740 wounds by strength minus defence ({target[0x19]}, {target[0x17]:x})");
        target[0x19] = 5; OriginalCatapultRules.Blow(target, template, 10, 2); Check(target[0x19] == 0, "A blow that overkills leaves no health below zero");
        target[0x19] = 0; target[0x17] = 0; OriginalCatapultRules.Blow(target, template, 10, 1); Check(target[0x17] == 0, "The blow spares the dead");
    }
}

public partial class TestRunner
{
    /// <summary>The stone faces of map 5 (ARMY__03 4, WRK 2B9): loaded as decorations that run their ported script; with another unit below stones fall, with an object of participant 6 (outside the mask +22) the face opens (frames from 140h).</summary>
    private void StoneFaceChecks()
    {
        var rules = GameData.Read<SkirmishRules>("res://data/skirmish.json"); rules.Pits = true; rules.Fauna = true;
        using var battle = new Skirmish(GameData.Read<MapData>(MapAssets.Dir(5) + "/map.json"), GameData.Read<ScenarioData>(MapAssets.Dir(5) + "/scenario.json"),
            GameData.Read<TemplatesData>("res://assets/imported/templates.json"), rules);
        var faces = battle.SceneryObjects.Where(a => a.Source.TemplateFile == "ARMY__03.DAT" && a.Source.TemplateIndex == 4).ToList();
        Check(faces.Count == 2 && faces.All(f => battle.Rockfalls.Any(r => ReferenceEquals(r, f.Record))), $"The two stone faces of map 5 load and run as traps ({faces.Count})");
        for (int t = 0; t < 100; t++) battle.Advance(1 / 18.2);
        var face = faces[0];
        Check(battle.Rocks.Count == 0 && face.Record[0x15] == 0, "Without anyone below, the face sleeps");
        uint fx = System.Buffers.Binary.BinaryPrimitives.ReadUInt32LittleEndian(face.Record.AsSpan(4)) >> 5, fy = System.Buffers.Binary.BinaryPrimitives.ReadUInt32LittleEndian(face.Record.AsSpan(8)) >> 5;
        var victim = battle.Actors.First(a => a.Team == 1 && a.Alive && !a.Structure && !a.Worker);
        var below = Enumerable.Range(0, 16).Select(i => new Vector2I((int)fx - 2 + i % 4, (int)fy + i / 4)).First(c => battle.CanStand(victim, c));
        Teleport(battle, victim, (uint)below.X * 32 + 16, (uint)below.Y * 32 + 16);   // in the 4×4 cells from two cells left of the face (FS:14B)
        int rocks = 0; ushort frame = 0;
        for (int t = 0; t < 40 * 18; t++) { battle.Advance(1 / 18.2); rocks = Math.Max(rocks, battle.Rocks.Count); frame = Math.Max(frame, System.Buffers.Binary.BinaryPrimitives.ReadUInt16LittleEndian(face.Record.AsSpan(1))); }
        Check(rocks > 0 && frame == 0x140, $"A unit at peace with the face below it: stones fall, the face stays shut (rocks {rocks}, frame up to {frame:X})");
        Teleport(battle, victim, 16, 16);
        // an object of participant 6 (the mask +22 = FFFFFFBF leaves it out, FS:14B counts it in EBX) that can stand below the face
        var cells = Enumerable.Range(0, 16).Select(i => new Vector2I((int)fx - 2 + i % 4, (int)fy + i / 4)).Where(c => c != below).ToList();
        var pair = battle.Actors.Where(a => a.Alive && !a.Structure && a.Record[3] == 6 && a.Parameters[3] == 1 && (a.Record[0x0d] & 3) == 1).SelectMany(a => cells.Where(c => battle.CanStand(a, c)).Select(c => (a, c))).FirstOrDefault();
        Check(pair.a != null, $"An object of participant 6 can stand below the face ({string.Join(",", battle.Actors.Where(a => a.Alive && a.Record[3] == 6).Select(a => a.Source.TemplateName).Distinct())})");
        if (pair.a == null) return;
        var (own, spot) = pair;
        Teleport(battle, own, (uint)spot.X * 32 + 16, (uint)spot.Y * 32 + 16);
        rocks = 0; frame = 0;
        for (int t = 0; t < 40 * 18; t++) { battle.Advance(1 / 18.2); rocks = Math.Max(rocks, battle.Rocks.Count); frame = Math.Max(frame, System.Buffers.Binary.BinaryPrimitives.ReadUInt16LittleEndian(face.Record.AsSpan(1))); }
        Check(frame > 0x140, $"A beast of participant 6 below wakes the face: it opens (frame up to {frame:X})");
    }
}

public partial class TestRunner
{
    /// <summary>The living firs (ARMY__03 7, WRK 624) of map 5: decorations that run their ported script; somebody within the 5×5 cells makes a fir sway (frames 1ABh..1B6h) and strike (FS:69 = BD0F at 1B3h).</summary>
    private void LivingFirChecks()
    {
        var rules = GameData.Read<SkirmishRules>("res://data/skirmish.json"); rules.Pits = true; rules.Fauna = true;
        using var battle = new Skirmish(GameData.Read<MapData>(MapAssets.Dir(5) + "/map.json"), GameData.Read<ScenarioData>(MapAssets.Dir(5) + "/scenario.json"),
            GameData.Read<TemplatesData>("res://assets/imported/templates.json"), rules);
        var firs = battle.SceneryObjects.Where(a => a.Source.TemplateFile == "ARMY__03.DAT" && a.Source.TemplateIndex == 7).ToList();
        Check(firs.Count == 8 && firs.All(f => battle.Rockfalls.Any(r => ReferenceEquals(r, f.Record))), $"The eight living firs of map 5 load and run their script ({firs.Count})");
        var victim = battle.Actors.First(a => a.Team == 1 && a.Alive && !a.Structure && !a.Worker);
        // a fir with a free cell the soldier can stand on, both in the square it looks at (from −3, 5×5 cells) and in the square it strikes (BD0F clips 5×5 round the fir: −2..+2)
        var pair = firs.SelectMany(f => Enumerable.Range(0, 16).Select(i => (f, c: f.Cell + new Vector2I(-2 + i % 4, -2 + i / 4)))).FirstOrDefault(p => p.c != p.f.Cell && battle.CanStand(victim, p.c));
        Check(pair.f != null, "A soldier can stand by a fir");
        if (pair.f == null) return;
        var fir = pair.f; int before = victim.Health;
        Teleport(battle, victim, (uint)pair.c.X * 32 + 16, (uint)pair.c.Y * 32 + 16);
        ushort frame = 0; bool struck = false;
        for (int t = 0; t < 20 * 18; t++)
        {
            battle.Advance(1 / 18.2); frame = Math.Max(frame, System.Buffers.Binary.BinaryPrimitives.ReadUInt16LittleEndian(fir.Record.AsSpan(1)));
            struck |= victim.Health < before || !victim.Alive;
        }
        Check(frame >= 0x1b3, $"A soldier near the fir makes it sway (frame up to {frame:X})");
        Check(struck, $"The fir strikes the soldier beside it at its frame 1B3h (FS:69 = BD0F; {pair.c}, fir {fir.Cell}, health {before} → {victim.Health})");
    }
}

public partial class TestRunner
{
    /// <summary>The stone walls of map 9 (ARMY__03 5, WRK 3F8): decorations that run their ported script; an object of participant 6 within the 6×6 cells (outside the mask +22) makes a wall sink
    /// (+2A to 0, its cells freed by D2D1), and when it is gone the wall rises again and claims its 2×2 cells in the plane above its own.</summary>
    /// <summary>The ravens of map 4 (ARMY__03 8) fly as birds under the brain, and the two generators (ARMY__03 28, WRK 29F1) make new ones beside themselves while the chain of participant 6 holds fewer
    /// ravens than four per generator.</summary>
    private void RavenChecks()
    {
        var rules = GameData.Read<SkirmishRules>("res://data/skirmish.json"); rules.Pits = true; rules.Fauna = true;
        using var battle = new Skirmish(GameData.Read<MapData>(MapAssets.Dir(4) + "/map.json"), GameData.Read<ScenarioData>(MapAssets.Dir(4) + "/scenario.json"),
            GameData.Read<TemplatesData>("res://assets/imported/templates.json"), rules);
        var ravens = battle.Birds.Where(Skirmish.IsRaven).ToList();
        Check(ravens.Count == 3 && battle.RavenGenerators.Count == 2 && ravens.All(r => Skirmish.IsBird(r) && r.Record[3] == 6 && (r.Record[0x0d] & 3) == 2),
            $"The three ravens and two raven generators of map 4 load; the ravens fly in plane 2 ({ravens.Count}, {battle.RavenGenerators.Count})");
        var cells = ravens.Select(r => r.Cell).ToList();
        for (int t = 0; t < (int)(120 * 18.2); t++) battle.Advance(1 / 18.2);
        var now = battle.Birds.Where(b => Skirmish.IsRaven(b) && b.Alive).ToList();
        Check(now.Count > 3 && now.Count <= 8 && now.All(r => r.Record[3] == 6 && r.PoolRecord != -1), $"The generators make ravens in the chain of participant 6, at most four per generator ({now.Count})");
        Check(ravens.Where((r, i) => r.Alive && r.Cell != cells[i]).Any() && battle.IsBrainLed(ravens[0]), "The ravens fly by the bird's services under the brain");
    }

    /// <summary>The raven of Eirik (ARMY__03 8 in slot 2 of map 9, the rival of the scenario) loads with his settlement and flies for participant 2 (+3 of its record).</summary>
    private void RivalRavenChecks()
    {
        var rules = GameData.Read<SkirmishRules>("res://data/skirmish.json"); rules.Pits = true; rules.Fauna = true; rules.HordeSlot = 4;
        var scenario = GameData.Read<ScenarioData>(MapAssets.Dir(9) + "/scenario.json");
        rules.RivalSlot = Skirmish.ScenarioRivalSlot(scenario, rules.PlayerSlot, rules.EnemySlot, rules.HordeSlot);
        using var battle = new Skirmish(GameData.Read<MapData>(MapAssets.Dir(9) + "/map.json"), scenario, GameData.Read<TemplatesData>("res://assets/imported/templates.json"), rules);
        var ravens = battle.Birds.Where(b => Skirmish.IsRaven(b) && b.Record[3] == 2).ToList();
        Check(rules.RivalSlot == 2 && battle.ScenarioRival && ravens.Count == 1 && (ravens[0].Record[0x0d] & 3) == 2, $"The raven of Eirik's slot 2 loads with the rival of map 9 and flies in plane 2 ({rules.RivalSlot}, {ravens.Count})");
        if (ravens.Count != 1) return;
        var cell = ravens[0].Cell;
        for (int t = 0; t < (int)(60 * 18.2); t++) battle.Advance(1 / 18.2);
        Check(ravens[0].Alive && ravens[0].Record[3] == 2 && ravens[0].Cell != cell && battle.IsBrainLed(ravens[0]), "It flies by the bird's services under the brain and stays Eirik's");
    }

    /// <summary>The chests with the birds of map 4 (ARMY__03 29, WRK 2A6B): a wounded chest opens frame by frame and, with somebody near it (FS:1BF), lets ten ravens fly up for the participant DAT[3] of its template;
    /// opened it loses health every 50 updates and leaves (FS:15).</summary>
    private void BirdChestChecks()
    {
        var rules = GameData.Read<SkirmishRules>("res://data/skirmish.json"); rules.Pits = true; rules.Fauna = true;
        using var battle = new Skirmish(GameData.Read<MapData>(MapAssets.Dir(4) + "/map.json"), GameData.Read<ScenarioData>(MapAssets.Dir(4) + "/scenario.json"),
            GameData.Read<TemplatesData>("res://assets/imported/templates.json"), rules);
        var chests = battle.SceneryObjects.Where(a => a.Source.TemplateFile == "ARMY__03.DAT" && a.Source.TemplateIndex == 29).ToList();
        Check(chests.Count == 2 && chests.All(c => battle.Rockfalls.Any(r => ReferenceEquals(r, c.Record)) && c.Record[0x19] == 0x64 && c.Record[0x31] == 0x22),
            $"The two chests with the birds of map 4 run their script (AH = 0: health 64h, +31 = 22h) ({chests.Count})");
        for (int t = 0; t < 60; t++) battle.Advance(1 / 18.2);
        Check(chests.All(c => c.Record[0x14] == 0 && System.BitConverter.ToUInt16(c.Record, 1) == 0x3c8), "A whole chest stays shut");
        // a ground unit on an open cell within the 5×5 square round a chest (FS:1BF with EDX = 505h)
        var pick = chests.SelectMany(c => Enumerable.Range(0, 25).Select(i => (c, cell: c.Cell + new Vector2I(-2 + i % 5, -2 + i / 5)))).Where(p => p.cell != p.c.Cell && !battle.InForestCell(p.cell))
            .SelectMany(p => battle.Actors.Where(a => a.Alive && !a.Structure && !a.Scenery && !Skirmish.IsBird(a) && a.Parameters[3] == 1 && (a.Record[0x0d] & 3) == 1 && battle.CanStand(a, p.cell)).Select(a => (p.c, p.cell, a))).FirstOrDefault();
        Check(pick.a != null, "A unit can stand on an open cell by a chest with the birds");
        if (pick.a == null) return;
        var (chest, spot, guest) = pick;
        Teleport(battle, guest, (uint)spot.X * 32 + 16, (uint)spot.Y * 32 + 16);
        guest.Goal = null; guest.Route.Clear();
        int before = battle.Birds.Count(b => Skirmish.IsRaven(b) && b.Alive && b.Record[3] == 1);
        chest.Record[0x19] = 0x63;
        bool opened = false;
        for (int t = 0; t < 30 * 18 && !opened; t++) { battle.Advance(1 / 18.2); opened = chest.Record[0x14] == 3; }
        int after = battle.Birds.Count(b => Skirmish.IsRaven(b) && b.Alive && b.Record[3] == 1);
        Check(opened && System.BitConverter.ToUInt16(chest.Record, 1) == 0x3c8 + 0x0a && chest.Record[0x31] == 0, $"The wounded chest opens to its last frame (state {chest.Record[0x14]}, frame {System.BitConverter.ToUInt16(chest.Record, 1):X})");
        Check(after - before is > 0 and <= 10 && battle.Birds.Where(b => Skirmish.IsRaven(b) && b.Record[3] == 1).All(b => (b.Record[0x0d] & 3) == 2 && b.PoolRecord >= 0),
            $"With somebody near, ravens of participant 1 (DAT[3]) fly up from it, at most ten ({after - before})");
        chest.Record[0x19] = 1;
        for (int t = 0; t < 30 * 18 && battle.SceneryObjects.Contains(chest); t++) battle.Advance(1 / 18.2);
        Check(!battle.SceneryObjects.Contains(chest) && !battle.Actors.Contains(chest) && !battle.Rockfalls.Any(r => ReferenceEquals(r, chest.Record)), "The opened chest wears out and leaves (FS:15)");
    }

    /// <summary>The talking object of map 5 (ARMY__03 34, WRK 2D08): every 64th update it asks FS:1BF who is near; somebody there makes it say its sound DAT[A3] (4) once, and it speaks again only after the place emptied.</summary>
    private void TalkingChecks()
    {
        var rules = GameData.Read<SkirmishRules>("res://data/skirmish.json"); rules.Pits = true; rules.Fauna = true;
        using var battle = new Skirmish(GameData.Read<MapData>(MapAssets.Dir(5) + "/map.json"), GameData.Read<ScenarioData>(MapAssets.Dir(5) + "/scenario.json"),
            GameData.Read<TemplatesData>("res://assets/imported/templates.json"), rules);
        // DAT+40 = C807Ch: 80000h keeps it off the sprite list (1D227), 40000h off the occupancy (43E5) — a record of the trap world, as the rockfall
        var source = GameData.Read<ScenarioData>(MapAssets.Dir(5) + "/scenario.json").Slots.SelectMany(s => s.Objects).Single(o => o.TemplateFile == "ARMY__03.DAT" && o.TemplateIndex == 34);
        var talkerRecord = battle.Rockfalls.SingleOrDefault(r => r[0x0e] == 34 && System.BitConverter.ToUInt32(r, 4) == source.RawX && System.BitConverter.ToUInt32(r, 8) == source.RawY);
        Check(talkerRecord != null && !battle.SceneryObjects.Any(a => a.Source.TemplateIndex == 34 && a.Source.TemplateFile == "ARMY__03.DAT"), "The talking object of map 5 runs its script as a record (not drawn, no footprint)");
        if (talkerRecord == null) return;
        var talker = (Record: talkerRecord, Cell: new Vector2I((int)(source.RawX >> 5), (int)(source.RawY >> 5)));
        int Spoken() => battle.Sounds.Count(e => e.Bank == "ARMY__03.FX" && e.Id == 4);
        // nobody can be near it at the start? then it stays silent; a ground unit on an open cell within the 5×5 square makes it speak
        var pick = Enumerable.Range(0, 25).Select(i => talker.Cell + new Vector2I(-2 + i % 5, -2 + i / 5)).Where(c => c != talker.Cell && !battle.InForestCell(c))
            .SelectMany(c => battle.Actors.Where(a => a.Alive && !a.Structure && !a.Scenery && !Skirmish.IsBird(a) && a.Parameters[3] == 1 && (a.Record[0x0d] & 3) == 1 && battle.CanStand(a, c)).Select(a => (c, a))).FirstOrDefault();
        Check(pick.a != null, "A unit can stand by the talking object");
        if (pick.a == null) return;
        var (spot, guest) = pick; var home = guest.Cell;
        battle.Sounds.Clear();
        Teleport(battle, guest, (uint)spot.X * 32 + 16, (uint)spot.Y * 32 + 16); guest.Goal = null; guest.Route.Clear();
        bool spoke = false;
        for (int t = 0; t < 10 * 18 && !spoke; t++) { battle.Advance(1 / 18.2); spoke = talker.Record[0x15] == 1 && Spoken() > 0; battle.Sounds.RemoveAll(e => e.Bank != "ARMY__03.FX"); }
        Check(spoke, $"Somebody near makes it say its sound DAT[A3] (+15 = {talker.Record[0x15]}, {Spoken()} times)");
        int said = Spoken();
        for (int t = 0; t < 8 * 18; t++) { battle.Advance(1 / 18.2); guest.Goal = null; battle.Sounds.RemoveAll(e => e.Bank != "ARMY__03.FX"); }
        Check(Spoken() == said, $"It says it once while the guest stays ({Spoken() - said} more)");
        Teleport(battle, guest, 16 * 32 + 16, 16 * 32 + 16); guest.Goal = null; guest.Route.Clear();
        bool quiet = false;
        for (int t = 0; t < 10 * 18 && !quiet; t++) { battle.Advance(1 / 18.2); quiet = talker.Record[0x15] == 0; battle.Sounds.RemoveAll(e => e.Bank != "ARMY__03.FX"); }
        Check(quiet, "When the place empties it is ready to speak again (+15 = 0)");
    }

    /// <summary>Map 3: the ARMY__03 objects of Teymur's slot (4) — fifteen multi-pits (31, WRK 2B74) and four raven generators (28) — are played as those of the neutral slots; the generators fill the chain
    /// of participant 4 by the count of its own records whose +0E is 8 or 1Ch (FS:6D reads only +0E).</summary>
    private void HordeSlotObjectChecks()
    {
        var rules = GameData.Read<SkirmishRules>("res://data/skirmish.json"); rules.Pits = true; rules.Fauna = true; rules.HordeSlot = 4;
        using var battle = new Skirmish(GameData.Read<MapData>(MapAssets.Dir(3) + "/map.json"), GameData.Read<ScenarioData>(MapAssets.Dir(3) + "/scenario.json"),
            GameData.Read<TemplatesData>("res://assets/imported/templates.json"), rules);
        int hordePits = battle.Pits.Count(p => p[3] == 4 && p[0x0e] == 31);
        Check(hordePits == 15 && battle.RavenGenerators.Count(g => g[3] == 4) == 4, $"The fifteen multi-pits and four raven generators of slot 4 of map 3 load ({hordePits}, {battle.RavenGenerators.Count(g => g[3] == 4)})");
        for (int t = 0; t < (int)(90 * 18.2); t++) battle.Advance(1 / 18.2);
        Check(battle.Pits.Count(p => p[3] == 4) == 15, "The pits of the horde stay in play for 90 s");
        uint expected = battle.AiStrength(4) > 0x7cf ? battle.Diplomacy.Hostile[4] : 0;
        Check(battle.Pits.Where(p => p[3] == 4 && p[0x0e] == 31).All(p => System.Buffers.Binary.BinaryPrimitives.ReadUInt32LittleEndian(p.AsSpan(0x22)) == expected),
            $"The wrapper 2B74 gives each multi-pit the war mask of its owner as +22 while the owner's AI strength is above 7CFh, else 0 ({battle.AiStrength(4):X}, {expected:X})");
    }

    /// <summary>The census 1E87A runs for every participant (1E7F7): the multi-pits of slot 6 of map 4 read the strength 7D0h of their owner and take its war mask as +22 (8 once a phantom of Miron has met the participant 3: update 1056 with most random streams, 2208 or 3615 with others).</summary>
    private void MultiPitCensusChecks()
    {
        var rules = GameData.Read<SkirmishRules>("res://data/skirmish.json"); rules.Pits = true; rules.Fauna = true;
        using var battle = new Skirmish(GameData.Read<MapData>(MapAssets.Dir(4) + "/map.json"), GameData.Read<ScenarioData>(MapAssets.Dir(4) + "/scenario.json"),
            GameData.Read<TemplatesData>("res://assets/imported/templates.json"), rules);
        int met = 0; while (battle.Diplomacy.Hostile[6] == 0 && met < 600 * 18) { battle.Advance(1 / 18.2); met++; }
        for (int t = 0; t < 32; t++) battle.Advance(1 / 18.2);
        var pits = battle.Pits.Where(p => p[3] == 6 && p[0x0e] == 31).ToList();
        Check(pits.Count == 6 && battle.AiStrength(6) == 0x7d0 && battle.Diplomacy.Hostile[6] == 8
            && pits.All(p => System.Buffers.Binary.BinaryPrimitives.ReadUInt32LittleEndian(p.AsSpan(0x22)) == 8),
            $"The census of participant 6 gives it the strength 7D0h, and its six multi-pits of map 4 take its war mask 8 as +22 ({pits.Count}, {battle.AiStrength(6):X}, {battle.Diplomacy.Hostile[6]:X}; at war after {met} updates)");
    }

    /// <summary>The dragon's fire (ARMY__03 effect 10h, 324C) in the pool: on its frame 330h it throws ten fragments (effect 12h, 336E) and asks 9727 for small fires (army 0 type 13h, CE3) over a 6×6 field; it ends on 33Fh.</summary>
    private void DragonFireChecks()
    {
        var rules = GameData.Read<SkirmishRules>("res://data/skirmish.json");
        using var battle = new Skirmish(GameData.Read<MapData>(MapAssets.Dir(10) + "/map.json"), GameData.Read<ScenarioData>(MapAssets.Dir(10) + "/scenario.json"),
            GameData.Read<TemplatesData>("res://assets/imported/templates.json"), rules);
        uint x = (uint)battle.Map.Width * 16, y = (uint)battle.Map.Height * 16;
        int fires0 = battle.Stones.Count(r => r[0] == 0x13 && r[1] == 0);
        Check(battle.Fx.Create(3, 0x10, 1, x, y, new byte[0x50], 0) && battle.PoolEffects(3, 0x10)!.Count == 1, "The pool makes the dragon's fire (army 3, type 10h)");
        int fragments = 0, fires = 0; bool frame = true, gone = false;
        for (int t = 0; t < 60 && !gone; t++)
        {
            battle.Advance(1 / 18.2);
            var fire = battle.PoolEffects(3, 0x10)!;
            if (fire.Count == 1) frame &= System.Buffers.Binary.BinaryPrimitives.ReadUInt16LittleEndian(fire[0].AsSpan(3)) is >= 0x32b and < 0x33f; else gone = true;
            fragments = Math.Max(fragments, battle.PoolEffects(3, 0x12)!.Count);
            fires = Math.Max(fires, battle.Stones.Count(r => r[0] == 0x13 && r[1] == 0) - fires0);
        }
        Check(gone && frame, "The fire runs its frames 32Bh..33Eh and ends");
        Check(fragments == 10, $"On the frame 330h it throws ten fragments 336E ({fragments})");
        Check(fires > 0, $"and lights small fires (army 0 type 13h) in its field ({fires})");
        for (int t = 0; t < 400 && battle.PoolEffects(3, 0x12)!.Count > 0; t++) battle.Advance(1 / 18.2);
        Check(battle.PoolEffects(3, 0x12)!.Count == 0, "The fragments land and go");
        Check(battle.Fx.Create(3, 0x11, 1, x, y, new byte[0x50], 0) && battle.PoolEffects(3, 0x11)!.Count == 1, "The pool makes the dragon's fall (type 11h, 333A)");
    }

    /// <summary>The dragon (ARMY__03 27, WRK, <see cref="OriginalObjectScripts.Dragon"/>) of map 21: it hides, rises when somebody comes into its 5×4 field, breathes its fire (effect 10h) at anybody in the 10×11 field,
    /// can be hurt by an attack; at +19 ≤ 0Ah it falls back and hides (292B: the war mask of its owner cleared), at +19 ≤ 0 it lies dying down to FAh, leaves the fall (effect 11h) and goes.</summary>
    private void DragonChecks()
    {
        var rules = GameData.Read<SkirmishRules>("res://data/skirmish.json"); rules.Pits = true; rules.Fauna = true;
        Skirmish Load() => new(GameData.Read<MapData>(MapAssets.Dir(21) + "/map.json"), GameData.Read<ScenarioData>(MapAssets.Dir(21) + "/scenario.json"), GameData.Read<TemplatesData>("res://assets/imported/templates.json"), rules);
        static ushort Frame(SkirmishActor a) => System.Buffers.Binary.BinaryPrimitives.ReadUInt16LittleEndian(a.Record.AsSpan(1));
        using (var battle = Load())
        {
            var dragon = battle.SceneryObjects.Single(Skirmish.IsDragon);
            Check(Frame(dragon) == 0x2e5 && dragon.Cell == new Vector2I(103, 35), $"The dragon of map 21 loads as the scenario has it, without a second AH = 0 ({Frame(dragon):X}, {dragon.Cell})");
            for (int t = 0; t < 36; t++) battle.Advance(1 / 18.2);
            Check(Frame(dragon) == 0x2bd && (dragon.Record[0x17] & 0x80) != 0 && Skirmish.HiddenDragon(dragon), "With nobody near it hides (+17 bit 80h, the frame 2BDh): 1D227 does not draw it");
            var men = battle.Actors.Where(a => a.Alive && !a.Scenery && a.Team == 0).ToList(); var man = men[0];
            Teleport(battle, man, (uint)(dragon.Cell.X - 4) * 32 + 16, (uint)(dragon.Cell.Y + 3) * 32 + 16);
            int risen = -1, fire = -1;
            for (int t = 0; t < 18 * 12 && fire < 0; t++)
            {
                battle.Advance(1 / 18.2);
                if (risen < 0 && dragon.Record[0x15] == 2) risen = t;
                if (fire < 0 && battle.PoolEffects(3, 0x10)!.Count > 0) fire = t;
            }
            Check(risen > 0 && fire > risen && !Skirmish.HiddenDragon(dragon), $"A man in its field wakes it: it rises (state 2) and breathes its fire, the effect 10h ({risen}, {fire})");
            Check((sbyte)dragon.Record[0x19] < 100 && System.BitConverter.ToUInt32(man.Record, 0x1c) == dragon.Id,
                $"It can be attacked: the man beside it takes it for his target (+1C) and his blows lower its health ({(sbyte)dragon.Record[0x19]})");
            Check(battle.Diplomacy.Hostile[6] != 0, "Its owner is at war while it stands");
            dragon.Record[0x19] = 0x0a;
            for (int t = 0; t < 18 * 20 && dragon.Record[0x15] != 5; t++) battle.Advance(1 / 18.2);
            Check(dragon.Record[0x15] == 5 && Skirmish.HiddenDragon(dragon) && battle.Actors.Contains(dragon), $"At +19 ≤ 0Ah it falls back to 2BDh and hides (state {dragon.Record[0x15]})");
            Check(battle.Diplomacy.Hostile[6] == 0, "and 292B clears the war mask of its owner (+12h of the participant)");
        }
        using (var battle = Load())
        {
            var dragon = battle.SceneryObjects.Single(Skirmish.IsDragon);
            battle.Advance(1 / 18.2);
            dragon.Record[0x19] = 0;
            int fall = -1;
            for (int t = 0; t < 18 * 6 && battle.Actors.Contains(dragon); t++) { battle.Advance(1 / 18.2); if (fall < 0 && battle.PoolEffects(3, 0x11)!.Count > 0) fall = t; }
            Check(!battle.Actors.Contains(dragon) && fall >= 0 && !battle.Rockfalls.Contains(dragon.Record), $"At +19 ≤ 0 it lies dying (32Ah) down to FAh, leaves its fall (effect 11h) and goes ({fall})");
        }
    }

    /// <summary>The fall of the dragon (292B) switches off the living firs (7) and the pits (0Ch) of its owner: FS:14F gives the very records the skirmish ticks.</summary>
    private void DragonSideChecks()
    {
        var rules = GameData.Read<SkirmishRules>("res://data/skirmish.json"); rules.Pits = true; rules.Fauna = true;
        using var battle = new Skirmish(GameData.Read<MapData>(MapAssets.Dir(10) + "/map.json"), GameData.Read<ScenarioData>(MapAssets.Dir(10) + "/scenario.json"), GameData.Read<TemplatesData>("res://assets/imported/templates.json"), rules);
        var dragon = battle.SceneryObjects.Single(Skirmish.IsDragon);
        var firs = battle.Rockfalls.Where(r => r[3] == 6 && r[0x0e] == 7).ToList(); var pits = battle.Pits.Where(p => p[3] == 6 && p[0x0e] == 0x0c).ToList();
        battle.Advance(1 / 18.2);
        Check(firs.Count > 0 && pits.Count > 0 && firs.All(f => f[0x22] != 0) && pits.All(p => p[0x22] != 0), $"Map 10 has firs and pits of the dragon's owner, armed ({firs.Count}, {pits.Count})");
        dragon.Record[0x15] = 2; dragon.Record[0x19] = 5;   // as if it stood risen and beaten down to 5
        for (int t = 0; t < 4; t++) battle.Advance(1 / 18.2);
        Check(dragon.Record[0x15] >= 4 && firs.All(f => System.BitConverter.ToUInt32(f, 0x22) == 0) && pits.All(p => System.BitConverter.ToUInt32(p, 0x22) == 0),
            $"Its fall sets +22 = 0 on every fir and pit the skirmish ticks (state {dragon.Record[0x15]})");
    }

    /// <summary>Farih (ARMY__03 22) and Zakir (23) of map 3 stand in the horde's slot 4 and run the first mage's script (ARMY__03.WRK 0, <see cref="OriginalMage0"/>): they are fighting mages of the horde.</summary>
    private void HordeMageChecks()
    {
        var rules = GameData.Read<SkirmishRules>("res://data/skirmish.json"); rules.Pits = true; rules.Fauna = true; rules.HordeSlot = 4;
        using var battle = new Skirmish(GameData.Read<MapData>(MapAssets.Dir(3) + "/map.json"), GameData.Read<ScenarioData>(MapAssets.Dir(3) + "/scenario.json"),
            GameData.Read<TemplatesData>("res://assets/imported/templates.json"), rules);
        var mages = battle.SceneryObjects.Where(Skirmish.IsFirstMage).OrderBy(m => m.Source.TemplateIndex).ToList();
        Check(mages.Select(m => m.Source.TemplateIndex).SequenceEqual([22, 23]) && mages.All(m => m.Team == 3 && m.Record[3] == 4 && Skirmish.IsMageUnit(m) && Skirmish.IsMage(m) && !Skirmish.IsHermit(m)),
            $"Farih and Zakir load as fighting mages of the horde (team 3, owner 4), not as hermits ({mages.Count})");
        var zakir = mages[1]; int health = (sbyte)zakir.Record[0x19];
        for (int t = 0; t < 18 * 120; t++) battle.Advance(1 / 18.2);
        Check(mages.All(m => m.Alive) && battle.MageFights(zakir) && (sbyte)zakir.Record[0x19] > health,
            $"Their script runs 120 s without a refused service; at war with the player, Zakir heals by the vitals of the standard step ({health} → {(sbyte)zakir.Record[0x19]})");
    }

    /// <summary>The exits of map 10 (ARMY__00 24 in slot 6, WRK 3A9, <see cref="OriginalObjectScripts.Exit"/>): every 64 updates FS:14B looks at 15×15 cells around with the mask +22 = 7 (participants 0..2);
    /// somebody there makes FS:1A3 = 11D2E set [1EC6] = 3 — the campaign is won (docs/campaign-loop.md).</summary>
    private void LevelExitChecks()
    {
        string path = System.IO.Path.Combine(System.IO.Path.GetTempPath(), $"nw-exit-{System.Environment.ProcessId}.sav"); if (System.IO.File.Exists(path)) System.IO.File.Delete(path);
        var templates = GameData.Read<TemplatesData>("res://assets/imported/templates.json");
        var rules = GameData.Read<SkirmishRules>("res://data/skirmish.json"); rules.Pits = true; rules.Fauna = true;
        using var battle = new Skirmish(GameData.Read<MapData>(MapAssets.Dir(10) + "/map.json"), GameData.Read<ScenarioData>(MapAssets.Dir(10) + "/scenario.json"), templates, rules);
        var exits = battle.Exits.ToList();
        Check(exits.Count == 2 && exits.All(e => e[0x22] == 7), $"The two exits of map 10 load with their mask +22 = 7 ({exits.Count})");
        for (int t = 0; t < 200; t++) battle.Advance(1 / 18.2);
        Check(battle.LoopState == 0 && battle.Outcome == "", $"Nobody of the participants 0..2 near an exit: the level goes on ([1EC6] = {battle.LoopState})");
        // the leader of the first map arrives beside the exit at (18, 18) (the transition of the campaign, as CampaignCarryChecks)
        using (var first = new Skirmish(GameData.Read<MapData>(MapAssets.Dir(1) + "/map.json"), GameData.Read<ScenarioData>(MapAssets.Dir(1) + "/scenario.json"), templates, GameData.Read<SkirmishRules>("res://data/skirmish.json")))
        { var dos = new FileSaveDos(path); first.SendToMap(first.Hero, 1, 0, 21 * 32 + 16, 18 * 32 + 16, dos); dos.Close(); }
        var dos2 = new FileSaveDos(path); var arrived = battle.ReceiveFromMap(1, 0, dos2); dos2.Close(); System.IO.File.Delete(path);
        Check(arrived.Any(a => a.Hero && a.Alive), $"The leader arrives on map 10 ({arrived.Count})");
        for (int t = 0; t < 70 && battle.LoopState == 0; t++) battle.Advance(1 / 18.2);
        Check(battle.LoopState == 3 && battle.Outcome.StartsWith("Победа"), $"The leader beside the exit: FS:1A3 sets [1EC6] = 3 within 64 updates (the campaign is won) ({battle.LoopState})");
    }

    private void StoneWallChecks()
    {
        var rules = GameData.Read<SkirmishRules>("res://data/skirmish.json"); rules.Pits = true; rules.Fauna = true;
        using var battle = new Skirmish(GameData.Read<MapData>(MapAssets.Dir(9) + "/map.json"), GameData.Read<ScenarioData>(MapAssets.Dir(9) + "/scenario.json"),
            GameData.Read<TemplatesData>("res://assets/imported/templates.json"), rules);
        var walls = battle.SceneryObjects.Where(a => a.Source.TemplateFile == "ARMY__03.DAT" && a.Source.TemplateIndex == 5).ToList();
        Check(walls.Count == 6 && walls.All(w => battle.Rockfalls.Any(r => ReferenceEquals(r, w.Record)) && w.Record[0x2a] == 0x0a), $"The six stone walls of map 9 load raised and run their script ({walls.Count})");
        // a ground object of participant 6 that can stand within the square of a wall (from −3, 6×6 cells) but off its 2×2 footprint
        var pair = walls.SelectMany(w => Enumerable.Range(0, 36).Select(i => (w, c: w.Cell + new Vector2I(-3 + i % 6, -3 + i / 6)))).Where(p => Math.Abs(p.c.X - p.w.Cell.X) > 1 || Math.Abs(p.c.Y - p.w.Cell.Y) > 1)
            .SelectMany(p => battle.Actors.Where(a => a.Alive && !a.Structure && a.Record[3] == 6 && a.Parameters[3] == 1 && (a.Record[0x0d] & 3) == 1 && battle.CanStand(a, p.c)).Select(a => (p.w, p.c, a))).FirstOrDefault();
        Check(pair.a != null, "An object of participant 6 can stand by a wall");
        if (pair.a == null) return;
        var (wall, spot, own) = pair; var home = own.Cell;
        Teleport(battle, own, (uint)spot.X * 32 + 16, (uint)spot.Y * 32 + 16);
        bool sunk = false;
        for (int t = 0; t < 30 * 18 && !sunk; t++) { battle.Advance(1 / 18.2); sunk = wall.Record[0x2a] == 0; }
        Check(sunk && wall.Record[0x15] == 1, $"An object of participant 6 near the wall makes it sink (+2A {wall.Record[0x2a]}, state {wall.Record[0x15]})");
        Teleport(battle, own, 16 * 32 + 16, 16 * 32 + 16); own.Goal = null; own.Route.Clear();
        bool raised = false;
        for (int t = 0; t < 30 * 18 && !raised; t++) { battle.Advance(1 / 18.2); raised = wall.Record[0x15] == 0 && wall.Record[0x2a] == 0x0a; }
        int plane = battle.Occupancy.Width * battle.Occupancy.Height; uint x0 = (System.Buffers.Binary.BinaryPrimitives.ReadUInt32LittleEndian(wall.Record.AsSpan(4)) >> 5) - 1, y0 = (System.Buffers.Binary.BinaryPrimitives.ReadUInt32LittleEndian(wall.Record.AsSpan(8)) >> 5) - 1;
        int layer = (wall.Record[0x0d] & 3) + 1; int claimed = 0;
        for (uint y = y0; y < y0 + 2; y++) for (uint x = x0; x < x0 + 2; x++) if (battle.Occupancy.Cells[layer * plane + (int)(y * (uint)battle.Occupancy.Width + x)] == wall.Id) claimed++;
        Check(raised && claimed == 4, $"Without it the wall rises again and holds its 2×2 cells in the plane {layer} ({claimed} of 4)");
    }
}
