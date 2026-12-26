using System.Buffers.Binary;
using Godot;
using Northwind;

public partial class TestRunner
{
    /// <summary>The items on the ground in the skirmish (docs/campaign-items.md «C54 в схватке»): 12588 drops the player's items as ARMY__00 objects made by the ported A758 in the shadow pool, AH = 1 claims the
    /// square, the hero visits one (902F → 12406 → AH = 8 → 1243A) and the emptied object is removed after its health ran down to FAh.</summary>
    private void GroundItemSkirmishChecks()
    {
        var rules = GameData.Read<SkirmishRules>("res://data/skirmish.json");
        using var battle = new Skirmish(GameData.Read<MapData>("res://assets/imported/map.json"), GameData.Read<ScenarioData>("res://assets/imported/scenario.json"),
            GameData.Read<TemplatesData>("res://assets/imported/templates.json"), rules);
        var templates = GameData.Read<TemplatesData>("res://assets/imported/templates.json").Armies["ARMY__00.DAT"].Templates;
        // the pool's army 0 rows are the template table of the EXE that tools/verify_ground_items.py took (size, DAT[45], DAT[48], DAT[3B])
        using (var doc = GameData.Read<System.Text.Json.JsonDocument>("res://tests/fixtures/ground-items.json"))
        {
            int rows = 0, same = 0;
            foreach (var prop in doc.RootElement.GetProperty("templates").EnumerateObject())
            {
                var a = prop.Value; var row = battle.ObjectPool.TemplateRow(0, byte.Parse(prop.Name)); rows++;
                if (row.Size == a[0].GetByte() && row.Health == a[1].GetByte() && row.Frame == a[2].GetUInt16() && row.Script == a[3].GetUInt32()) same++;
            }
            Check(rows > 20 && same == rows, $"The shadow pool takes the size, health, frame and script of every item template of ARMY__00 as the EXE's tables ({same}/{rows})");
        }
        int player = rules.PlayerSlot; var hero = battle.Hero;
        var cell = hero.Cell + new Vector2I(3, 0);
        for (int dx = 3; dx < 12 && !battle.CanStand(hero, cell); dx++) cell = hero.Cell + new Vector2I(dx, 0);
        Array.Clear(battle.Inventory);
        byte[] dropped = [4, 0x0a, 0x23, 0x14];   // a manuscript (class 10h → 311: the code comes back as 18h), a staff (class 2 → 86: frame + 3), the phantom jug (29 → 499) and a stone (11 → 164)
        dropped.CopyTo(battle.Inventory, 0);
        battle.DropItems(player, (byte)cell.X, (byte)cell.Y);
        var items = battle.GroundItems.ToArray();
        Check(items.Length == 4 && battle.Inventory.All(i => i == 0), $"12588 empties the slots and A758 makes an object of ARMY__00 for every item ({items.Length} objects)");
        var manuscript = items.FirstOrDefault(i => i.Source.TemplateIndex == 0x10); var staff = items.FirstOrDefault(i => i.Source.TemplateIndex == 2);
        Check(manuscript?.Record[0x31] == 0x18 && staff != null && BinaryPrimitives.ReadUInt16LittleEndian(staff.Record.AsSpan(1)) == BinaryPrimitives.ReadUInt16LittleEndian(Convert.FromHexString(templates[2].RawRecordHex).AsSpan(0x48)) + 3,
            $"AH = 0 of the item scripts: the manuscript holds 18h ({manuscript?.Record[0x31]:X}), the staff's frame is shifted by 3 (BL = B7h from 125B7)");
        Check(items.All(i => i.PoolRecord >= 0 && battle.ObjectPool.Record(i.PoolRecord, 0x32).SequenceEqual(i.Record) && i.Record[0x14] == 0x80 && i.Record[0x19] == 0x64 && i.Record[3] == player),
            "The record of every item is the record A758 wrote in the chain of the dropping owner (state 80h, health 64h)");
        for (int t = 0; t < 4; t++) battle.Advance(1 / 18.2);
        int plane = battle.Occupancy.Width * battle.Occupancy.Height, at = cell.Y * battle.Occupancy.Width + cell.X;
        var claimed = items.Where(i => i.Record[0x14] == 0).ToArray();
        Check(claimed.Length >= 1 && claimed.Any(i => battle.Occupancy.Cells[i.Record[0x0d] * plane + at] == i.Id), $"FS:157 (D2D1) claims the square of an item ({claimed.Length} claimed)");
        // the hero is sent to the cell of the claimed item (4D50) and takes it in his own turn
        var target = claimed[0]; byte code = target.Record[0x31];
        Check(battle.Move([hero.Id], target.Cell) == 1, "The hero is sent to the cell of the item");
        int ticks = 0;
        for (; ticks < 1200 && !battle.Inventory.Contains(code); ticks++) battle.Advance(1 / 18.2);
        Check(battle.Inventory.Contains(code) && target.Record[0x31] == 0, $"902F → 12406 → AH = 8 hands the item {code:X} over and empties the object ({ticks} updates)");
        for (int t = 0; t < 10 && battle.GroundItems.Contains(target); t++) battle.Advance(1 / 18.2);
        // The list of the objects is shorter now: the next objects must still be found by their references and by their records.
        Check(!battle.Actors.Contains(target), "The taken item has left the list of the objects");
        var fresh = new[] { battle.SpawnForTest(0, hero.Cell + new Vector2I(0, 3), 0), battle.SpawnForTest(0, hero.Cell + new Vector2I(1, 3), 0) };
        var lost = battle.Actors.Where(a => battle.ActorOf(a.Id) != a || battle.ActorOfRecord(a.Record) != a).ToArray();   // here the enemy's factory, built in the update of the removal, was the first one lost
        Check(fresh.All(f => battle.Find(f.Id) == f) && lost.Length == 0, $"The objects created after an item was taken are found (lost: {string.Join(", ", lost.Select(a => $"{a.Id:X} {a.Source.TemplateName}"))})");
        Check(battle.Move([fresh[0].Id], fresh[0].Cell + new Vector2I(0, 2)) == 1, "and take an order");
        foreach (var f in fresh) { f.Record[0x19] = 0; battle.Occupancy.ClearReference(f.Id); }
        Check(!battle.GroundItems.Contains(target) && battle.Find(target.Id) == null && battle.Occupancy.Cells[target.Record[0x0d] * plane + at] != target.Id,
            "The emptied object runs its health down to FAh and FS:15 removes it from the map");
        GroundItemCastleChecks();
    }

    /// <summary>FS:197 = 12588 in the castle's tail (ARMY__02.WRK 0FE after the dispatcher): once the frame tail C8E0 answers ZF = 1 (the castle beaten down to DAT[46]), every item of the owner falls on the castle's cell.</summary>
    private void GroundItemCastleChecks()
    {
        var rules = GameData.Read<SkirmishRules>("res://data/skirmish.json");
        using var battle = new Skirmish(GameData.Read<MapData>("res://assets/imported/map.json"), GameData.Read<ScenarioData>("res://assets/imported/scenario.json"),
            GameData.Read<TemplatesData>("res://assets/imported/templates.json"), rules);
        int player = rules.PlayerSlot; var castle = battle.PlayerCastle;
        Array.Clear(battle.Inventory); battle.Inventory[0] = 0x14; battle.Inventory[1] = 0x0a;
        for (int t = 0; t < 20; t++) battle.Advance(1 / 18.2);
        Check(battle.GroundItems.Count == 0 && battle.Inventory[0] == 0x14, "A whole castle keeps the owner's items (the dispatcher answers ZF = 0)");
        castle.Record[0x19] = castle.Parameters[0x46];   // beaten down to the threshold DAT[46]
        for (int t = 0; t < 20 && battle.GroundItems.Count == 0; t++) battle.Advance(1 / 18.2);
        uint cx = BinaryPrimitives.ReadUInt32LittleEndian(castle.Record.AsSpan(4)) >> 5, cy = BinaryPrimitives.ReadUInt32LittleEndian(castle.Record.AsSpan(8)) >> 5;
        var items = battle.GroundItems.ToArray();
        Check(items.Length == 2 && battle.Inventory.All(i => i == 0) && items.All(i => i.Record[3] == player && BinaryPrimitives.ReadUInt32LittleEndian(i.Record.AsSpan(4)) == cx * 32 + 16 && BinaryPrimitives.ReadUInt32LittleEndian(i.Record.AsSpan(8)) == cy * 32 + 16),
            $"The beaten castle drops the owner's items on its cell through FS:197 = 12588 ({items.Length} objects at {cx},{cy})");
    }

    /// <summary>DA7F in the skirmish: an idle unit of the player (strength +19F1 above 7CFh, an object with DAT[40] 200000h in the chain) finds a loaded item on the ground in the list of its
    /// enemy search (8D3E: D895, then DA7F) and takes it without an order when it lies beside the unit (82C3 → 902F: gap ≤ 8 pixels → 8C1E → 12406 → 1243A).</summary>
    private void LootSeekChecks()
    {
        var rules = GameData.Read<SkirmishRules>("res://data/skirmish.json");
        using var battle = new Skirmish(GameData.Read<MapData>("res://assets/imported/map.json"), GameData.Read<ScenarioData>("res://assets/imported/scenario.json"),
            GameData.Read<TemplatesData>("res://assets/imported/templates.json"), rules);
        int player = rules.PlayerSlot;
        for (int t = 0; t < (int)(120 * 18.2) && battle.AiStrength((byte)player) <= 0x7cf; t++) battle.Advance(1 / 18.2);   // the census (1E7EA) fills the strength
        var unit = battle.Actors.Where(a => a.Team == 0 && a.Alive && !a.Structure && !a.Worker && !a.Hero).OrderBy(a => a.Id).FirstOrDefault() ?? battle.Hero;
        Check(battle.AiStrength((byte)player) > 0x7cf, $"The player's strength +19F1 is above 7CFh ({battle.AiStrength((byte)player)})");
        // 902F takes the loot only when the gap between the footprints (9B86, in pixels) is at most 8: the item lies in a neighbouring cell
        Vector2I? near = null;
        foreach (var d in new[] { new Vector2I(1, 0), new Vector2I(-1, 0), new Vector2I(0, 1), new Vector2I(0, -1) }) if (near == null && battle.CanStand(unit, unit.Cell + d)) near = unit.Cell + d;
        Check(near != null, $"A free cell beside the unit at {unit.Cell}");
        var cell = near ?? unit.Cell + new Vector2I(1, 0);
        Array.Clear(battle.Inventory);
        battle.Inventory[0] = 0x0a;   // a staff (kept in a slot; a stone is consumed by its handler AH = 2)
        battle.DropItems(player, (byte)cell.X, (byte)cell.Y);
        var item = battle.GroundItems.Single(); byte code = item.Record[0x31];
        int ticks = 0;
        for (; ticks < 1500 && !battle.Inventory.Contains(code); ticks++) battle.Advance(1 / 18.2);
        Check(code != 0 && battle.Inventory.Contains(code) && item.Record[0x31] == 0, $"DA7F: an idle unit takes the item {code:X} beside it without an order ({ticks} updates)");
    }
}
