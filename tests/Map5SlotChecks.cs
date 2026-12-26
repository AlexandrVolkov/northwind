using System.Buffers.Binary;
using System.Linq;
using System.Threading.Tasks;
using Godot;
using Northwind;

/// <summary>S01..S04 of docs/hardcoded-slots.md: the map 5 has nine participants (the beasts are in slot 8, slot 7 is the mage Kevin); the loops of the original go to [6C6], the window of the map to the byte +5 of
/// the episode ([AFC1] = 1CC5 + 5, GAME.EPI: 7).</summary>
public partial class TestRunner
{
    private void Map5SlotChecks()
    {
        const int Region = OriginalCampaignRegions.Region, Record = OriginalCampaignRegions.Record;
        var templates = GameData.Read<TemplatesData>("res://assets/imported/templates.json"); int previous = MapAssets.Current;
        try
        {
            foreach (int map in new[] { 4, 5 })
            {
                MapAssets.Current = map; var data = GameData.Read<MapData>(MapAssets.Path("map.json")); var scenario = GameData.Read<ScenarioData>(MapAssets.Path("scenario.json"));
                using var battle = new Skirmish(data, scenario, templates, SkirmishMain.CampaignRules(scenario, 0)); int count = scenario.SlotCount;
                Check(count == (map == 5 ? 9 : 8) && battle.ParticipantCount == count, $"Map {map}: [6C6] = {battle.ParticipantCount}");
                Check(battle.SlotOfTeam(4) == count - 1 && battle.TeamOfSlot(count - 1) == 4, $"Map {map}: the beasts belong to the participant {battle.SlotOfTeam(4)}, the last one");
                Check(battle.CampaignParticipants().Length == count * OriginalCampaignRegions.Participant && battle.CampaignArmyStates().Length == count * OriginalCampaignRegions.State, $"Map {map}: the snapshot 10CA0 takes {count} participants");
                var campaign = new CampaignState { Player = 0 }; for (int i = 0; i < campaign.Regions.Length; i++) campaign.Regions[i] = 0xcc;
                campaign.Snapshot(battle.CampaignParticipants(), battle.CampaignArmyStates(), 0, 1, battle.CampaignObjects); int region = 1 * CampaignState.Columns * Region + 1;
                var written = Enumerable.Range(0, 16).Where(a => campaign.Regions.AsSpan(region + a * Record, Record).ContainsAnyExcept((byte)0xcc)).ToArray();
                Check(written.SequenceEqual(Enumerable.Range(0, count)) && campaign.Participants == count, $"Map {map}: 10E0C writes the records {string.Join(' ', written)} of the region");
                Check(campaign.Regions[region + (count - 1) * Record] == count - 1, $"Map {map}: the last record is that of the beasts");
                var world = battle.QuestWorldForTest;   // 11ECB credits any participant below [6C6]
                uint gold = world.Gold(count - 1); world.SetGold(count - 1, gold + 77); Check(world.Gold(count - 1) == gold + 77, $"Map {map}: the last participant has his purse");
                Check(world.Gold(count) == 0, $"Map {map}: nobody stands after him");
                world.Inventory(count - 1)[3] = 9; Check(battle.Inventory[3] != 9 && world.Inventory(count - 1)[3] == 9, $"Map {map}: his inventory is not the one of the player");
                Check(campaign.EpisodeArmies == 7, "1A3F7/1A489: the window of the map walks through the armies 0..6 of the episode, whatever the map has");
            }
            // 11CC9 and 10BD4/110C8 look at the ninth record on the map 5: an army of the beasts above 7CFh is counted there only
            var state = new CampaignState { Player = 0, Counter = 0x3ff }; int at = 0 * Region + 1 + 8 * Record; state.Regions[0] |= 1; state.Regions[at] = 8; state.Regions[at + 0x58] = 1;
            BinaryPrimitives.WriteUInt32LittleEndian(state.Regions.AsSpan(at + 0x17), 0x800); var before = state.Regions.ToArray();
            state.Participants = 8; RegionsStep(state, 1, 0); bool eight = state.Regions.AsSpan(at, Record).SequenceEqual(before.AsSpan(at, Record));
            state.Counter = 0x3ff; state.Participants = 9; RegionsStep(state, 1, 0); bool nine = !state.Regions.AsSpan(at, Record).SequenceEqual(before.AsSpan(at, Record));
            Check(eight && nine, $"10BD4: the population of the ninth army grows only while [6C6] = 9 ({eight}, {nine})");
            // 110C8: seven free regions and an empty third one win the campaign, unless the ninth army stands in one of them
            byte Won(int participants)
            {
                var c = new CampaignState { Player = 0, State = 1, Participants = participants, Counter = 0x3ff }; for (int r = 0; r < 7; r++) c.Regions[r * Region] = 1;
                c.Regions[at] = 8; BinaryPrimitives.WriteUInt32LittleEndian(c.Regions.AsSpan(at + 0x17), 0x800); RegionsStep(c, 1, 0); return c.State;
            }
            Check(Won(8) == 3 && Won(9) == 1, $"110C8 sees the ninth army ({Won(8)}, {Won(9)})");

            MapAssets.Current = 5; var five = GameData.Read<MapData>(MapAssets.Path("map.json")); var scene5 = GameData.Read<ScenarioData>(MapAssets.Path("scenario.json"));
            using var igor = new Skirmish(five, scene5, templates, SkirmishMain.CampaignRules(scene5, 1));
            igor.QuestWorldForTest.Inventory(8)[3] = 9; Check(igor.QuestWorldForTest.Inventory(0)[3] == 0, "The inventory of the ninth participant is not the one of the first");
            // 11CC9: the region with the ninth army is not free
            var regions = new byte[state.Regions.Length]; regions[0] = 1; regions[Region] = 1; regions[at] = 8; BinaryPrimitives.WriteUInt32LittleEndian(regions.AsSpan(at + 0x17), 0x800);
            igor.Recording = true; igor.TakeFreeRegions(regions); int free = igor.Journal.Last(e => e.Op == "FreeRegions").Ints![1]; Check(free == 1, $"11CC9 counts one free region of two ({free})");
            // 10E19 takes the relations of all nine records of the region, and an object of another participant arrives in his team
            string path = System.IO.Path.Combine(System.IO.Path.GetTempPath(), "northwind-map5-slots.sav"); System.IO.File.Delete(path);
            var file = new FileSaveDos(path); state.Write(file); file.Close();
            file = new FileSaveDos(path); var soldier = igor.Actors.First(a => a.Record[3] == 5 && !a.Structure && a.Alive); bool sent = igor.SendToMap(soldier, 0, 1, 40 * 32, 60 * 32, file); file.Close();
            using var back = new Skirmish(five, scene5, templates, SkirmishMain.CampaignRules(scene5, 1)); var region5 = new byte[Region]; region5[0] = 1;
            for (int a = 0; a < 9; a++) for (int q = 0; q < 16; q++) region5[1 + a * Record + 1 + q] = back.Diplomacy.Relations[a, q];
            region5[1 + 8 * Record + 1 + 5] = 4; Check(back.Diplomacy.Relations[8, 5] != 4, "The beasts are not allied with the participant 5 at the start");
            var arrived = back.Return(0, 1, 0x801, region5, path); Check(back.Diplomacy.Relations[8, 5] == 4, "10E6B takes the relations of the ninth record too");
            var guest = arrived.SingleOrDefault(a => a.Record[3] == 5); Check(sent && guest != null && guest.Team == back.TeamOfSlot(5) && guest.Team == 2, $"The unit of the participant 5 arrives in his team ({sent}, {arrived.Count}, {guest?.Team})");
            System.IO.File.Delete(path);
        }
        finally { MapAssets.Current = previous; }
    }

    /// <summary>[6C6] of the running map on the ways between a map of eight participants and the map 5: the arrival, the return, the loading of a save.</summary>
    private async Task Map5SceneChecks()
    {
        var before = (GameSession.Slot, GameSession.HeroName, GameSession.HeroRecord, GameSession.TestMode, GameSession.NewGame, GameSession.StartMap, GameSession.LoadPath, MapAssets.Current);
        int slot = 9700; while (new[] { "game", "campaign", "auto" }.Any(k => System.IO.File.Exists(SkirmishMain.SlotFile(k, slot)))) slot += 10;
        try
        {
            GameSession.Slot = slot; GameSession.HeroName = "Олег"; GameSession.HeroRecord = 0; GameSession.TestMode = false; GameSession.NewGame = true; GameSession.LoadPath = null; GameSession.StartMap = 1; MapAssets.Current = 1; DirAccess.MakeDirRecursiveAbsolute(System.IO.Path.GetDirectoryName(SkirmishMain.SlotFile("game", slot))!);
            var scene = GD.Load<PackedScene>("res://scenes/skirmish.tscn").Instantiate<SkirmishMain>(); scene.ProcessMode = ProcessModeEnum.Disabled; AddChild(scene);
            try
            {
                await ToSignal(GetTree(), SceneTree.SignalName.ProcessFrame); var episode = CampaignEpisode.Load(); string file = System.IO.Path.ChangeExtension(SkirmishMain.SavePath, ".back");
                void Count(string when, int map) { int n = map == 5 ? 9 : 8; Check(MapAssets.Current == map && scene.Battle.ParticipantCount == n && scene.Campaign.Participants == n, $"{when}: the map {MapAssets.Current} has {scene.Battle.ParticipantCount} participants, the campaign counts {scene.Campaign.Participants}"); }
                Count("The start", 1);
                foreach (int target in new[] { 4, 5, 4, 5 })
                {
                    var here = episode.PlaceOf(MapAssets.Current)!.Value; var there = episode.PlaceOf(target)!.Value;
                    int direction = Enumerable.Range(0, 8).Where(d => d % 2 == 0).First(d => { var step = OriginalCampaignExit.Steps[d]; return here.X + step.Dx == there.X && here.Y + step.Dy == there.Y; });
                    var edge = WalkEdge(scene.Battle, direction, target) ?? throw new System.InvalidOperationException("No usable border cell");
                    BinaryPrimitives.WriteUInt32LittleEndian(scene.Battle.Hero.Record.AsSpan(4), edge.X); BinaryPrimitives.WriteUInt32LittleEndian(scene.Battle.Hero.Record.AsSpan(8), edge.Y);
                    bool visited = scene.LeftPlaces.Contains(((byte)there.X, (byte)there.Y)); Check(scene.CheckBorderCrossing(), $"He leaves for the map {target}"); Count(visited ? "The return" : "The arrival", target);
                    scene.SaveGame(file, "Игра"); scene.Campaign.Participants = 1; Check(scene.LoadGame(file), "The save is read"); Count("The loading", target);
                }
            }
            finally { RemoveChild(scene); scene.QueueFree(); await ToSignal(GetTree(), SceneTree.SignalName.ProcessFrame); System.IO.File.Delete(System.IO.Path.ChangeExtension(SkirmishMain.SavePath, ".back")); }
        }
        finally
        {
            foreach (var kind in new[] { "game", "campaign", "auto" }) System.IO.File.Delete(SkirmishMain.SlotFile(kind, slot));
            (GameSession.Slot, GameSession.HeroName, GameSession.HeroRecord, GameSession.TestMode, GameSession.NewGame, GameSession.StartMap, GameSession.LoadPath, MapAssets.Current) = before;
        }
    }
}
