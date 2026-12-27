using System;
using System.IO;
using System.Linq;
using System.Threading.Tasks;
using Godot;
using Northwind;

public partial class TestRunner
{
    /// <summary>The saves of the ordinary game and the return after the death of the leader (docs/saves-in-play.md): the autosave of 9D39, the keys F2, F3, F5, F9 and F10, the exit, the files of the slot.</summary>
    private async Task CheckpointChecks()
    {
        var before = (GameSession.Slot, GameSession.HeroName, GameSession.HeroRecord, GameSession.TestMode, GameSession.NewGame, GameSession.StartMap, GameSession.LoadPath, GameSession.Ending, MapAssets.Current, DisplaySettings.ReturnOnDeath);
        int slot = 9960; string[] Files() => [.. Directory.GetFiles(Path.GetDirectoryName(SkirmishMain.SlotFile("game", slot))!, $"*_{slot:00}.sav")];
        Directory.CreateDirectory(Path.GetDirectoryName(SkirmishMain.SlotFile("game", slot))!); while (Files().Length > 0) slot++;
        SkirmishMain? scene = null;
        try
        {
            (GameSession.Slot, GameSession.HeroName, GameSession.HeroRecord, GameSession.TestMode, GameSession.NewGame, GameSession.StartMap, GameSession.LoadPath) = (slot, "Олег", 0, false, true, 1, null); MapAssets.Current = 1;
            File.WriteAllText(SkirmishMain.CheckpointPath(2), "old"); File.WriteAllText(SkirmishMain.BackupPath, "old");
            scene = GD.Load<PackedScene>("res://scenes/skirmish.tscn").Instantiate<SkirmishMain>(); scene.ProcessMode = ProcessModeEnum.Disabled; scene.EdgeScrolling = false; AddChild(scene);
            await ToSignal(GetTree(), SceneTree.SignalName.ProcessFrame);
            Check(scene.ReadyToPlay && !File.Exists(SkirmishMain.CheckpointPath(2)) && !File.Exists(SkirmishMain.BackupPath), "A new campaign clears the autosaves and the copy of the slot");
            Check(!scene.KeepsCheckpoints && !File.Exists(SkirmishMain.AutoSavePath), "A skirmish inside another scene does not save by itself");
            scene.KeepsCheckpoints = true; scene.Checkpoint(); Check(File.Exists(SkirmishMain.AutoSavePath), "The ordinary game saves by itself");
            void Play(double seconds) { for (double t = 0; t < seconds; t += .5) { scene.Battle.FrameBudgetMs = 0; scene.Battle.Hero.Record[0x19] = 60; scene._Process(.5); } }
            void Press(Key key) => scene._UnhandledInput(new InputEventKey { PhysicalKeycode = key, Keycode = key, Pressed = true });
            uint counter = scene.Campaign.Counter; double longest = 0; int saves = 0; var stamp = File.GetLastWriteTimeUtc(SkirmishMain.AutoSavePath);
            while (scene.Campaign.Counter - counter < 9000)
            {
                scene.Battle.FrameBudgetMs = 0; scene.Battle.Hero.Record[0x19] = 60; long at = System.Diagnostics.Stopwatch.GetTimestamp(); scene._Process(.5); double ms = System.Diagnostics.Stopwatch.GetElapsedTime(at).TotalMilliseconds;
                var now = File.GetLastWriteTimeUtc(SkirmishMain.AutoSavePath); if (now != stamp) { stamp = now; saves++; longest = Math.Max(longest, ms); }
            }
            Check(saves == 4, $"9D39: one autosave in 4096 steps of [1CA9], two in an update: {saves} in 9000 updates");
            GD.Print($"checkpoints: the longest frame with an autosave {longest:0} ms");
            Check(Enumerable.Range(0, SkirmishMain.CheckpointCount).All(k => File.Exists(SkirmishMain.CheckpointPath(k))), "Four autosaves are kept");
            var ages = Enumerable.Range(0, SkirmishMain.CheckpointCount).Select(k => File.GetLastWriteTimeUtc(SkirmishMain.CheckpointPath(k))).ToArray(); Check(ages.SequenceEqual(ages.OrderDescending()), "The newest autosave is the first");

            // F2, F3: back to the point as often as wanted
            Press(Key.F2); string point = WorldFingerprint(scene.Battle); int map = MapAssets.Current;
            Check(File.Exists(SkirmishMain.BackupPath) && map == 1 && scene.NoticeText != "", "F2 writes the copy and stays on the map");
            for (int k = 0; k < 2; k++) { Play(3); Check(WorldFingerprint(scene.Battle) != point, "The game goes on"); Press(Key.F3); Check(WorldFingerprint(scene.Battle) == point, $"F3 goes back to the point of F2, time {k + 1}"); }
            // F5, F9: the screen settings leave F9 to the mission
            Press(Key.F5); string saved = WorldFingerprint(scene.Battle); Play(3);
            DisplaySettings.Instance!._Input(new InputEventKey { PhysicalKeycode = Key.F9, Keycode = Key.F9, Pressed = true }); bool opened = DisplaySettings.WindowOpen; DisplaySettings.Close();
            Press(Key.F9); Check(!opened && WorldFingerprint(scene.Battle) == saved, $"F9 loads the save of F5, the settings opened: {opened}");
            // R and F10 stay in the mission
            Play(2); var battle = scene.Battle; Press(Key.R); Check(scene.Battle == battle, "R does not begin the map again");
            stamp = File.GetLastWriteTimeUtc(SkirmishMain.AutoSavePath); byte[] last = File.ReadAllBytes(SkirmishMain.AutoSavePath); Press(Key.F10);
            Check(File.GetLastWriteTimeUtc(SkirmishMain.AutoSavePath) != stamp && File.ReadAllBytes(SkirmishMain.BackupPath).SequenceEqual(last), "F10 saves, the save before it becomes the copy (C7AB)");

            // the death
            DisplaySettings.Set(returnOnDeath: true); Play(330); uint died = scene.Campaign.Counter; var best = scene.ReturnPoint();
            Check(best is { Age: > 180 and < 420 }, $"The point of the return is about five minutes old: {best?.Age:0} s");
            Kill(); uint back = scene.Campaign.Counter; double gone = (died - back) / scene.Battle.Rules.TicksPerSecond;
            Check(scene.Battle.Hero.Alive && scene.Battle.Outcome == "" && gone is > 170 and < 420, $"The death of the leader brings the game back by {gone:0} s and he lives");
            Check(!scene.Campaign.IsLost(0), "His entry in the campaign is kept");
            Check(scene.NoticeText.Contains("Предводитель погиб"), $"The player is told: {scene.NoticeText}");
            Play(20); Kill(); Check(scene.Battle.Hero.Alive && scene.Battle.Outcome == "" && scene.Campaign.Counter <= back, "A second death goes back again and never forward");
            // the exit
            scene.ExitMission(); var left = SkirmishSave.Read(SkirmishMain.AutoSavePath); Check(OriginalMenus.SlotSave(slot) == SkirmishMain.AutoSavePath && left.MapNumber == 1, "The exit saves the game, the chest continues it");
            // the ending of the original by the choice of the settings
            RemoveChild(scene); scene.QueueFree(); GameSession.LoadPath = SkirmishMain.AutoSavePath; GameSession.NewGame = false;
            scene = GD.Load<PackedScene>("res://scenes/skirmish.tscn").Instantiate<SkirmishMain>(); scene.ProcessMode = ProcessModeEnum.Disabled; scene.EdgeScrolling = false; AddChild(scene); await ToSignal(GetTree(), SceneTree.SignalName.ProcessFrame);
            scene.KeepsCheckpoints = true; DisplaySettings.Set(returnOnDeath: false); GameSession.Ending = 0; Kill();
            Check(!scene.Battle.Hero.Alive && GameSession.Ending == 2 && scene.Campaign.IsLost(0), "With the ending of the original the death ends the campaign");
            byte[] kept = File.ReadAllBytes(SkirmishMain.AutoSavePath); scene.Checkpoint(); Check(File.ReadAllBytes(SkirmishMain.AutoSavePath).SequenceEqual(kept), "A lost game is not saved over the autosave");
            foreach (var (key, file) in new[] { (Key.F2, SkirmishMain.BackupPath), (Key.F5, SkirmishMain.SavePath) })
            {
                kept = File.ReadAllBytes(file); Press(key); Check(File.ReadAllBytes(file).SequenceEqual(kept) && scene.NoticeText.Contains("Партия окончена"), $"{key} does not write a lost game over a good save");
            }

            void Kill()
            {
                var battleNow = scene!.Battle; battleNow.Hero.Record[0x19] = 0;
                for (int t = 0; t < 300 && scene.Battle == battleNow && battleNow.Outcome == ""; t++) { battleNow.FrameBudgetMs = 0; scene._Process(.5); }
            }
        }
        finally
        {
            if (scene != null) { RemoveChild(scene); scene.QueueFree(); }
            foreach (string file in Files()) File.Delete(file);
            DisplaySettings.Set(returnOnDeath: before.ReturnOnDeath);
            (GameSession.Slot, GameSession.HeroName, GameSession.HeroRecord, GameSession.TestMode, GameSession.NewGame, GameSession.StartMap, GameSession.LoadPath, GameSession.Ending, MapAssets.Current, _) = before;
        }
    }
}
