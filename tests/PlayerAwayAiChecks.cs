using Godot;
using Northwind;
using System.Text.Json;

public partial class TestRunner
{
    private void PlayerAwayAiChecks()
    {
        using var fixture = GameData.Read<JsonDocument>("res://tests/fixtures/player-away-ai.json");
        byte[] characters = GameData.Read<OriginalAiData>("res://data/original_ai.json").Table();
        foreach (var row in fixture.RootElement.GetProperty("rows").EnumerateArray())
        {
            static byte[] Bytes(JsonElement stage, string field) => Convert.FromHexString(stage.GetProperty(field).GetString()!);
            var before = row.GetProperty("before"); var assigned = row.GetProperty("assigned");
            var ai = Bytes(before, "ai"); var participant = Bytes(before, "participant");
            OriginalAiRules.SetCharacter(ai, participant, row.GetProperty("character").GetByte(), characters);
            Check(Convert.ToHexStringLower(ai) == assigned.GetProperty("ai").GetString()
                && Convert.ToHexStringLower(participant) == assigned.GetProperty("participant").GetString(),
                $"C125 native 1E740 character assignment, map {row.GetProperty("map")}, character {row.GetProperty("character")}");
            var after = row.GetProperty("after_world"); var restored = row.GetProperty("restored");
            ai = Bytes(after, "ai"); participant = Bytes(after, "participant");
            // Only the player's record is replayed here; 1E6C2 also restores other zero-character slots from SCN.
            if (participant[0x16] != 0) OriginalAiRules.SetCharacter(ai, participant, 0, characters);
            Check(Convert.ToHexStringLower(ai) == restored.GetProperty("ai").GetString()
                && Convert.ToHexStringLower(participant) == restored.GetProperty("participant").GetString(),
                $"C125 player restoration by native 1E6C2, map {row.GetProperty("map")}, character {row.GetProperty("character")}");
        }
    }

    private async Task PlayerAwayAiSceneChecks()
    {
        var before = (GameSession.Slot, GameSession.HeroName, GameSession.HeroRecord, GameSession.TestMode,
            GameSession.NewGame, GameSession.StartMap, GameSession.LoadPath, MapAssets.Current);
        int slot = 9980; while (new[] { "game", "campaign", "auto" }.Any(k => File.Exists(SkirmishMain.SlotFile(k, slot)))) slot++;
        var rows = new List<object>();
        try
        {
            for (int player = 0; player < 3; player++)
            {
                (GameSession.Slot, GameSession.HeroName, GameSession.HeroRecord, GameSession.TestMode,
                    GameSession.NewGame, GameSession.LoadPath) = (slot, new[] { "Олег", "Игорь", "Эйрик" }[player], player, false, true, null);
                var scene = GD.Load<PackedScene>("res://scenes/skirmish.tscn").Instantiate<SkirmishMain>();
                scene.ProcessMode = ProcessModeEnum.Disabled; AddChild(scene);
                try
                {
                    await ToSignal(GetTree(), SceneTree.SignalName.ProcessFrame);
                    Check(scene.ReadyToPlay && !scene.Battle.Rules.TestMode, "C125 ordinary hero scene ready");
                    var home = scene.Battle; int source = MapAssets.Current;
                    uint oldCounter = RevisitU(home.AiBlockRaw(player), 1); int[] slots = home.AiSlots.ToArray();
                    bool Cross(int target)
                    {
                        var here = scene.Battle.CampaignPlace!.Value; var there = CampaignEpisode.Load().PlaceOf(target)!.Value;
                        int direction = new[] { 0, 2, 4, 6 }.First(k =>
                            (here.X + OriginalCampaignExit.Steps[k].Dx, here.Y + OriginalCampaignExit.Steps[k].Dy) == (there.X, there.Y));
                        var edge = WalkEdge(scene.Battle, direction, target) ?? throw new InvalidDataException("C125 edge unavailable");
                        Put32(scene.Battle.Hero.Record, 4, edge.X); Put32(scene.Battle.Hero.Record, 8, edge.Y);
                        return scene.CheckBorderCrossing() && MapAssets.Current == target;
                    }
                    Check(Cross(new[] { 2, 8, 8 }[player]), "C125 left the home map");
                    for (int n = 0; n < 16; n++)
                    {
                        long old = scene.Battle.UpdatesRun; scene.Battle.Advance(1 / scene.Battle.Rules.TicksPerSecond);
                        scene.Campaign.Advance((int)(scene.Battle.UpdatesRun - old), (byte)player);
                    }
                    long homeBefore = home.UpdatesRun;
                    Check(Cross(source), "C125 returned to the home map");
                    rows.Add(new { player, map = source, aiSlotsBefore = slots, aiSlotsAfter = home.AiSlots.ToArray(),
                        aiCounterBefore = oldCounter, aiCounterAfter = RevisitU(home.AiBlockRaw(player), 1),
                        catchupUpdates = home.UpdatesRun - homeBefore, sameWorld = ReferenceEquals(home, scene.Battle),
                        playerCharacterAfter = home.AiBlockRaw(player).AsSpan(5, 0x53).ToArray().Select(v => (int)v).ToArray() });
                }
                finally { RemoveChild(scene); scene.QueueFree(); await ToSignal(GetTree(), SceneTree.SignalName.ProcessFrame); }
                foreach (string kind in new[] { "game", "campaign", "auto" })
                    if (File.Exists(SkirmishMain.SlotFile(kind, slot))) File.Delete(SkirmishMain.SlotFile(kind, slot));
            }
            string path = ProjectSettings.GlobalizePath("res://build/player-away-ai-scene.json");
            Directory.CreateDirectory(Path.GetDirectoryName(path)!);
            File.WriteAllText(path, JsonSerializer.Serialize(new { rows }, new JsonSerializerOptions { WriteIndented = true }));
            Check(rows.Count == 3, "C125 all three away/return diagnostics captured (does not assert native identity)");
        }
        finally
        {
            (GameSession.Slot, GameSession.HeroName, GameSession.HeroRecord, GameSession.TestMode,
                GameSession.NewGame, GameSession.StartMap, GameSession.LoadPath, MapAssets.Current) = before;
        }
    }
}
