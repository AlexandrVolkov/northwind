using System.Linq;
using Northwind;

public partial class TestRunner
{
    /// <summary>A war on a hermit (docs/war-declarations.md): the byte +5 of the participants' blocks (1 of the hermits, 2 of the beasts: read in the snapshots of the running game, maps 1, 2, 5, 6) sends the message 5 through
    /// F057, so nobody else reacts, the beasts are left out of it, and a chest of a peaceful hermit asks for the war first (486D, 4E40; tests/fixtures/hermit-chest-clicks.json).</summary>
    private void HermitWarChecks()
    {
        int previous = MapAssets.Current;
        try
        {
            foreach (int map in MapAssets.Available())
                for (int hero = 0; hero < 3; hero++)
                {
                    using var b = WarBattle(map, hero, false); int last = b.Diplomacy.Count - 1;
                    var own = Enumerable.Range(0, b.Diplomacy.Count).Where(p => b.Diplomacy.Dead[p]).ToArray();
                    Check(own.SequenceEqual(map == 5 ? [6, 7, 8] : new[] { 6, 7 }), $"B21 map {map}, hero {hero}: +5 marks the hermits and the beasts ({string.Join(",", own)})");
                    if (hero != 0) continue;
                    if (map is 3 or 10) b.Diplomacy.Hostile[0] = 0;   // the scenario begins them at war with Теймур and with the dragon
                    using var old = WarBattle(map, hero, true); Check(old.Diplomacy.Dead.All(d => !d), $"B21 map {map}: a journal of the version 17 keeps the zeros");
                    for (int q = 0; q < last; q++) for (int p = 0; p < last; p++) if (p != q) old.Diplomacy.Relations[p, q] = b.Diplomacy.Relations[p, q] = 3;   // everybody is allied: every reaction of the table F0DB is heard
                    int Others(Skirmish w) => Enumerable.Range(0, last + 1).Sum(p => Enumerable.Range(0, 8).Count(s => w.Diplomacy.Queue[p, s].Type is >= 20 and <= 23));   // the messages of the table F0DB: the friends of both sides break with them
                    int before = Others(b), was = Others(old); b.SendMessage(5, 6, 0); old.SendMessage(5, 6, 0);
                    Check(b.Diplomacy.AtWar(0, 6) && b.Diplomacy.AtWar(6, 0) && b.Diplomacy.Hostile[0] == 1u << 6 && Others(b) == before,
                        $"B21 map {map}: the war is with the hermit alone, nobody reacts (mask {b.Diplomacy.Hostile[0]:X}, messages {before} → {Others(b)})");
                    Check(Others(old) > was, $"B21 map {map}: the old rule made the others react ({was} → {Others(old)})");
                    int heard = Others(b); b.SendMessage(5, 3, 0); Check(Others(b) > heard && b.Diplomacy.AtWar(0, 3), $"B21 map {map}: a war on a settlement is still heard by the others ({heard} → {Others(b)})");
                }
            foreach (var (map, owner) in new[] { (1, 6), (2, 6), (5, 6), (5, 7) })
            {
                using var b = WarBattle(map, 0, false); var chest = b.Actors.First(a => a.Record[3] == owner && a.Source.TemplateFile == "ARMY__03.DAT" && a.Source.TemplateIndex is 9 or 10 or 11 or 29 or 30 or 33 && a.Record[3] == owner);
                chest.Record[0x20] = 0xff; string name = $"B21 map {map}, {chest.Source.TemplateName} of the participant {owner}";
                int Warnings() => Enumerable.Range(0, 8).Count(s => b.Diplomacy.Queue[0, s] is { Type: 0x93, Other: 0 });
                Check(b.PlayerObjectClass(chest) == 6, $"{name}: the class in the main view is 06 ({b.PlayerObjectClass(chest):X2})");
                var man = b.SpawnForTest(0, chest.Cell + new Godot.Vector2I(3, 3), 0); byte order = man.Record[0x14];
                Check(!b.Attack([man.Id], chest.Id) && Warnings() == 1 && b.Diplomacy.Hostile[0] == 0 && man.Record[0x14] == order, $"{name}: the first click only warns, message 93h");
                Check(b.Attack([man.Id], chest.Id) && b.Diplomacy.Hostile[0] == 1u << owner && b.Diplomacy.Hostile[owner] == 1 && (man.Record[0x14] & 0x78) == 0x50, $"{name}: the second one is the war with him alone and the order ({b.Diplomacy.Hostile[0]:X})");
                Check(b.PlayerObjectClass(chest) == 7, $"{name}: at war its class is 07");
                using var old = WarBattle(map, 0, true); var elder = old.SpawnForTest(0, chest.Cell + new Godot.Vector2I(3, 3), 0); Check(old.PlayerObjectClass(old.Find(chest.Id)!) == 5 && old.Attack([elder.Id], chest.Id) && old.Diplomacy.Hostile[0] == 0, $"{name}: in a journal of the version 17 it is struck at once");
            }
            using (var b = WarBattle(5, 0, false))
            {
                var world = b.QuestWorldForTest; Check(world.Stat5(8) && world.Stat5(7) && !world.Stat5(0) && !world.Stat5(3), "B21 map 5: F0F3 asks the beasts' own block, not that of the participant 0");
            }
        }
        finally { MapAssets.Current = previous; }
    }

    private static Skirmish WarBattle(int map, int hero, bool old)
    {
        MapAssets.Current = map; var scenario = GameData.Read<ScenarioData>(MapAssets.Dir(map) + "/scenario.json"); var rules = SkirmishMain.CampaignRules(scenario, hero); rules.OldWars = old;
        return new Skirmish(GameData.Read<MapData>(MapAssets.Dir(map) + "/map.json"), scenario, GameData.Read<TemplatesData>("res://assets/imported/templates.json"), rules);
    }
}
