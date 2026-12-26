using Godot;
using Northwind;

public partial class TestRunner
{
    /// <summary>The scripts of jugs and chests (ARMY__03.WRK E4 / 71A), the item table of LE:3 and the pickup (docs/campaign-items.md).</summary>
    /// <summary>The jug with the phantom (ARMY__03 33, WRK 2C6D) of the first map: broken, it releases the hidden phantom 32 (2BA7) of the last participant, which hunts any other participant (2C1D).</summary>
    private void PhantomJugChecks()
    {
        var rules = GameData.Read<SkirmishRules>("res://data/skirmish.json"); rules.Fauna = true; rules.Pits = true;
        using var battle = new Skirmish(GameData.Read<MapData>("res://assets/imported/map.json"), GameData.Read<ScenarioData>("res://assets/imported/scenario.json"),
            GameData.Read<TemplatesData>("res://assets/imported/templates.json"), rules);
        battle.AiEnabled = false;
        var jug = battle.SceneryObjects.FirstOrDefault(Skirmish.IsPhantomJug);
        Check(jug != null, "The first map has the jug with the phantom (ARMY__03 33)");
        if (jug == null) return;
        jug.Record[0x19] = 1;
        for (int t = 0; t < 5; t++) battle.Advance(1 / 18.2);
        Check(battle.SceneryObjects.Contains(jug) && !battle.Phantoms.Any(Skirmish.IsHiddenPhantom), "A whole phantom jug stays");
        jug.Record[0x19] = 0;   // the blow that breaks it
        int ticks = 0;
        while (battle.SceneryObjects.Contains(jug) && ticks++ < 20) battle.Advance(1 / 18.2);
        var phantom = battle.Phantoms.FirstOrDefault(Skirmish.IsHiddenPhantom);
        Check(!battle.SceneryObjects.Contains(jug) && ticks == 6 && phantom != null && phantom.Record[3] == battle.ParticipantCount - 1 && battle.Occupancy.Cells.IndexOf(jug.Id) < 0,
            $"2C6D: six updates after the blow (took {ticks}) the jug goes and its footprint with it; the phantom 32 of the last participant ({phantom?.Record[3]}, {battle.ParticipantCount} participants) stands up");
        if (phantom == null) return;
        Check(battle.IsBrainLed(phantom) && battle.BrainTable(phantom) == Skirmish.Phantom32Handlers, "The hidden phantom is led by the brain with the table 2BFC (state 0 = 2C1D)");
        var hero = battle.Hero;
        // D895 skips a participant its owner has not met (F250 marks the contact; the queue of the last participant may hold an earlier first contact): the test gives the contact and takes the war away,
        // so only the mask of 2C1D (all participants but its own) makes the player's leader an enemy.
        byte last = phantom.Record[3], player = (byte)battle.Rules.PlayerSlot;
        battle.Diplomacy.Relations[last, player] = 1; battle.Diplomacy.Hostile[last] &= ~(1u << player);
        Teleport(battle, hero, (uint)phantom.Position.X + 64, (uint)phantom.Position.Y);
        int at = 0; uint target = 0;
        for (; at < 400 && (target = System.Buffers.Binary.BinaryPrimitives.ReadUInt32LittleEndian(phantom.Record.AsSpan(0x1c))) == 0; at++) battle.Advance(1 / 18.2);
        var victim = battle.Find(target);
        Check(victim != null && victim.Record[3] != last && (phantom.Record[0x14] & 0x38) is 0x10 or 0 && (phantom.Record[0x14] & 7) is 2 or 0,
            $"2C1D: the phantom of the last participant takes an object of another participant as its target without a war (+1C = {target}: owner {victim?.Record[3]}, after {at} updates; +14 = {phantom.Record[0x14]:X})");
        Check(phantom.Record[0x31] == 0x7f, $"The phantom 32 has no life countdown (+31 = {phantom.Record[0x31]:X})");
    }

    private void ContainerChecks()
    {
        // the automaton: a whole jug stays; damaged, it opens frame by frame; a visitor takes the item once and the jug falls apart
        var jugParameters = new byte[0x80]; jugParameters[0x48] = 0x10; jugParameters[0x49] = 1;
        var jug = new byte[50]; jug[1] = 0x10; jug[2] = 1; jug[0x14] = 0x81; jug[0x19] = 100; jug[0x31] = 6;
        for (int t = 0; t < 5; t++) OriginalContainer.Step(jug, 0x110, false, new ContainerLog([]));
        Check(jug[0x14] == 0 && jug[1] == 0x10 && OriginalContainer.Visit(jug, false).Al == 1, "A whole jug stays closed and gives nothing");
        jug[0x19] = 70;
        OriginalContainer.Step(jug, 0x110, false, new ContainerLog([]));
        Check(jug[0x14] == 1 && System.Buffers.Binary.BinaryPrimitives.ReadUInt16LittleEndian(jug.AsSpan(1)) == 0x111, "A damaged jug starts opening (frame 111h)");
        for (int t = 0; t < 40; t++) OriginalContainer.Step(jug, 0x110, false, new ContainerLog([]));
        Check(jug[0x14] == 2, "The jug is open after its animation");
        byte item = OriginalContainer.Visit(jug, false).Al;
        Check(item == 6 && jug[0x31] == 0 && jug[0x19] == 0, "A visitor of the open jug gets item 6 and the jug is spent");
        var removalLog = new List<byte>(); int ticks = 0;
        while (!removalLog.Contains((byte)'R') && ticks++ < 20) OriginalContainer.Step(jug, 0x110, false, new ContainerLog(removalLog));
        Check(removalLog.Contains((byte)'R') && ticks == 6, $"The spent jug falls apart after six updates (took {ticks})");
        var chest = new byte[50]; chest[1] = 0x1c; chest[2] = 1; chest[0x19] = 100; chest[0x31] = 0x0c;
        var chestParameters = new byte[0x80]; chestParameters[0x48] = 0x1c; chestParameters[0x49] = 1;
        chest[0x19] = 50;
        for (int t = 0; t < 40; t++) OriginalContainer.Step(chest, 0x11c, true, new ContainerLog([]));
        Check(chest[0x14] == 2 && System.Buffers.Binary.BinaryPrimitives.ReadUInt16LittleEndian(chest.AsSpan(1)) == 0x126, $"The chest opens through ten frames ({chest[0x14]}, {System.Buffers.Binary.BinaryPrimitives.ReadUInt16LittleEndian(chest.AsSpan(1)):X})");
        Check(OriginalContainer.Visit(chest, true).Al == 0x0c && chest[0x14] == 3 && System.Buffers.Binary.BinaryPrimitives.ReadUInt16LittleEndian(chest.AsSpan(1)) == 0x127 && chest[0x19] == 50, "The chest gives its item and stays open and empty");
        for (int t = 0; t < 256; t++) OriginalContainer.Step(chest, 0x11c, true, new ContainerLog([]));
        Check(chest[0x19] == 49, "An empty chest loses its first condition point after 256 updates (the timer starts from 0)");

        // the table of items and the pickup in the skirmish
        var rules = GameData.Read<SkirmishRules>("res://data/skirmish.json"); rules.Fauna = true; rules.Pits = true;
        using var battle = new Skirmish(GameData.Read<MapData>("res://assets/imported/map.json"), GameData.Read<ScenarioData>("res://assets/imported/scenario.json"),
            GameData.Read<TemplatesData>("res://assets/imported/templates.json"), rules);
        Check(battle.ItemName(6) == "Сиреневый камень" && battle.ItemName(14) == "Хрустальный шар" && battle.ItemName(35) == "Кувшин с фантомом", "The item table gives the names of the original");
        var chestActor = battle.SceneryObjects.First(a => a.Source.TemplateIndex == 9);
        var jugActor = battle.SceneryObjects.First(a => a.Source.TemplateIndex == 30);
        Check(Skirmish.IsContainer(chestActor) && Skirmish.IsContainer(jugActor), "Chests and jugs of the map are containers");
        // a hit opens the chest; the hero visits it
        chestActor.Record[0x19] = 60;
        for (int t = 0; t < 60; t++) battle.Advance(1 / 18.2);
        Check(chestActor.Record[0x14] == 2, "A damaged chest of the map opens");
        var hero = battle.Hero;
        Teleport(battle, hero, (uint)chestActor.Position.X, (uint)chestActor.Position.Y + 40);   // the gap of the footprints is 8 pixels (9B86): 82C3 takes the item without an order
        for (int t = 0; t < 80 && Array.IndexOf(battle.Inventory, (byte)6) < 0; t++) battle.Advance(1 / 18.2);
        Check(Array.IndexOf(battle.Inventory, (byte)6) >= 0, "The idle hero beside the open chest takes the item into the inventory");
        uint gold = battle.Gold; battle.PickUp(hero, 34);
        Check(battle.Gold >= gold + 5000, "The gold item pays at least 5000");
        // the curse of Irvil (item 18) takes 100 gold every 256 updates while it is kept
        battle.PickUp(hero, 18); uint before = battle.Gold;
        for (int t = 0; t < 520; t++) battle.Advance(1 / 18.2);
        Check(Array.IndexOf(battle.Inventory, (byte)18) >= 0 && battle.Gold <= before - 100, $"The curse of Irvil drains the gold ({before} → {battle.Gold})");
        // the player attacks a jug: it breaks open by blows
        var jug2 = battle.SceneryObjects.First(a => a.Source.TemplateIndex == 30 && a != chestActor);
        Teleport(battle, hero, (uint)jug2.Position.X, (uint)jug2.Position.Y + 40);
        Check(!battle.Attack([hero.Id], jug2.Id) && battle.Attack([hero.Id], jug2.Id) && battle.Diplomacy.AtWar(0, 6), "The player may attack the jug of the hermit: the first order warns, the second one is the war with him (4E40)");
        for (int t = 0; t < 400 && jug2.Record[0x19] >= 100; t++) battle.Advance(1 / 18.2);
        Check(jug2.Record[0x19] < 100 && jug2.Record[0x14] != 0, $"Blows break the jug open (condition {jug2.Record[0x19]})");
        // a jug that is done leaves its remains (ARMY__03 effect 7, script 30A0: frame 11Bh, a life of 1000 updates) in the pool, unless water or a bridge lies under it
        int remains = battle.Stones.Count(r => r[0] == 7 && r[1] == 3);
        jug2.Record[0x19] = 0;
        for (int t = 0; t < 30 && battle.SceneryObjects.Contains(jug2); t++) battle.Advance(1 / 18.2);
        var left = battle.Stones.FirstOrDefault(r => r[0] == 7 && r[1] == 3);
        Check(!battle.SceneryObjects.Contains(jug2) && (left != null || battle.Stones.Count(r => r[0] == 7 && r[1] == 3) == remains), "A broken jug is removed");
        if (left != null) Check(System.Buffers.Binary.BinaryPrimitives.ReadUInt16LittleEndian(left.AsSpan(3)) == 0x11b && System.Buffers.Binary.BinaryPrimitives.ReadUInt32LittleEndian(left.AsSpan(0x18)) > 900, "The remains of a jug show the frame 11Bh and live ~1000 updates");
    }
}
