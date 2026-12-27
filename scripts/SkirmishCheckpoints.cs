using System.IO;
using Godot;
namespace Northwind;

/// <summary>The saves the ordinary game makes by itself (docs/saves-in-play.md). The original keeps one file per slot and its copy .bak: FEC6 writes the file every 4096 of [1CA9] (9D39), on F10 (9D0E) and on the exit (32E0); F2 (10005) writes the
/// copy, F3 (10032) goes back to it. The port keeps the file as «auto» beside the save of F5, with the three autosaves before it.</summary>
public partial class SkirmishMain
{
    public const int CheckpointCount = 4;
    /// <summary>The file .bak of the slot: F2 writes it, F3 loads it.</summary>
    public static string BackupPath => SlotFile("bak");
    /// <summary>The autosaves of the ordinary game, the newest first.</summary>
    public static string CheckpointPath(int k) => k == 0 ? AutoSavePath : SlotFile($"auto{k}");
    /// <summary>The game makes its own saves: as the scene of the game; a skirmish inside another scene (the tests) only when it is told to.</summary>
    public bool KeepsCheckpoints { get => _keepsCheckpoints ?? GetTree().CurrentScene == this; set => _keepsCheckpoints = value; }
    private bool? _keepsCheckpoints;
    /// <summary>A mission is on the screen: F9 belongs to it, not to the screen settings (<see cref="DisplaySettings"/>).</summary>
    public static bool Playing => _playing > 0;
    private static int _playing;
    public override void _EnterTree() => _playing++;

    /// <summary>The game may be saved without the player's word: the leader lives and nothing is decided.</summary>
    private bool WorthKeeping => _ready && KeepsCheckpoints && !Battle.Rules.TestMode && Battle.Outcome == "" && Battle.HasPlayer && Battle.Hero.Alive && Campaign.State != 3;
    /// <summary>FEC6 of the ordinary game: the autosaves move down by one file and the new one becomes the first.</summary>
    public void Checkpoint()
    {
        if (!WorthKeeping) return;
        string fresh = SlotFile("auto_new");
        if (!SaveGame(fresh, "Автосохранение")) return;
        ShiftCheckpoints(); File.Move(fresh, AutoSavePath, true); _lastAutoSave = Battle.Elapsed;
    }
    private static void ShiftCheckpoints()
    {
        for (int k = CheckpointCount - 1; k > 0; k--) if (File.Exists(CheckpointPath(k - 1))) File.Move(CheckpointPath(k - 1), CheckpointPath(k), true);
    }
    /// <summary>The leader is dead or the game is decided: F2 and F5 do not write it over a good save. The original ends the mission in the frame of the death, so its keys never meet such a game.</summary>
    private bool RefuseLost()
    {
        if (Battle.Rules.TestMode || Battle.Outcome == "" && (!Battle.HasPlayer || Battle.Hero.Alive)) return false;
        Notice("Партия окончена, сохранить её нельзя."); return true;
    }
    /// <summary>F2 (10005): the save in the file .bak.</summary>
    public void SaveBackup()
    {
        if (RefuseLost()) return;
        if (SaveGame(BackupPath, "Точка возврата")) Notice("Точка возврата сохранена. F3: вернуться к ней.");
    }
    /// <summary>F3 (10032): the copy becomes the file of the slot (C7AB leaves the copy in its place) and is loaded.</summary>
    public void LoadBackup()
    {
        if (!File.Exists(BackupPath)) { Notice("Точки возврата нет: её ставит F2."); return; }
        if (LoadGame(BackupPath)) { ShiftCheckpoints(); File.Copy(BackupPath, AutoSavePath, true); Notice("Игра возвращена к точке F2."); }
    }
    /// <summary>F10 (9D0E): C7AB copies the file of the slot into .bak, FEC6 writes it anew.</summary>
    private void SaveBySlotKey()
    {
        if (!WorthKeeping) return;
        if (File.Exists(AutoSavePath)) File.Copy(AutoSavePath, BackupPath, true);
        Checkpoint(); Notice("Игра сохранена.");
    }

    /// <summary>How long before the death of the leader the game goes back: the user's exception (docs/questions.md, question 5), in seconds of play.</summary>
    public const double ReturnSeconds = 300;
    /// <summary>The autosave of this campaign nearest to <see cref="ReturnSeconds"/> ago and its age in seconds; null without autosaves. The clock is the count of the updates of the campaign, which goes on from map to map.</summary>
    public (string Path, double Age)? ReturnPoint()
    {
        (string, double)? best = null; string scratch = SlotFile("auto_read");
        for (int k = 0; k < CheckpointCount; k++)
        {
            string path = CheckpointPath(k); if (!File.Exists(path)) continue;
            try
            {
                var data = SkirmishSave.Read(path); if (data.Campaign == null || data.HeroRecord != GameSession.HeroRecord) continue;
                File.WriteAllBytes(scratch, data.Campaign); var campaign = new CampaignState(); var dos = new FileSaveDos(scratch); bool read = campaign.Read(dos); dos.Close();
                if (!read || campaign.Counter > Campaign.Counter) continue;   // a save of the game before it was loaded back
                double age = (Campaign.Counter - campaign.Counter) / Battle.Rules.TicksPerSecond;
                if (best is not { } b || Math.Abs(age - ReturnSeconds) < Math.Abs(b.Item2 - ReturnSeconds)) best = (path, age);
            }
            catch (Exception e) when (e is IOException or InvalidDataException or UnauthorizedAccessException) { GD.PushWarning($"{path}: {e.Message}"); }
        }
        if (File.Exists(scratch)) File.Delete(scratch);
        return best;
    }
    /// <summary>ADAPTER, an exception the user asked for (docs/questions.md, question 5): the death of the leader does not end the game, it goes on from the autosave about five minutes before. False: there is none, or the settings want the
    /// ending of the original.</summary>
    private bool ReturnFromDeath()
    {
        if (!KeepsCheckpoints || !DisplaySettings.ReturnOnDeath || ReturnPoint() is not { } point) return false;
        _leaderRecorded = true;
        void Back()
        {
            if (LoadGame(point.Path)) Notice($"Предводитель погиб. Игра возвращена на {Math.Max(1, (int)Math.Round(point.Age / 60))} мин назад.", 10);
            else { CampaignLeaderLost(); LeaveForDefeat(); }
        }
        if (GetTree().CurrentScene == this) FadeOut(Back); else Back();
        return true;
    }

    private double _noticeLeft; private string _notice = "";
    /// <summary>A line of the port over the map for a few seconds.</summary>
    public string NoticeText => _noticeLeft > 0 ? _notice : "";
    private void Notice(string text, double seconds = 4) { _notice = text; _noticeLeft = seconds; }
    public override void _Notification(int what) { if (what == NotificationWMCloseRequest) Checkpoint(); }
}
