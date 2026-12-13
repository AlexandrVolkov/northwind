using Godot;
namespace Northwind;

/// <summary>The music of the screens before a mission (docs/campaign-audio.md, Codex C37): 1CBF7 starts MENU.FX sound N looped unless N is the number
/// already playing ([9FC9], set to FFFFFFFFh by 18751); 1CC32 plays MENU.FX 1 once without touching [9FC9]. The history (SCREENS 7) asks for 0 (18780),
/// the main menu (SCREENS 4) and the screen «Ваш ход» before the mission for 5 (1879C, 187A1); the chest of saves and the campaign map start nothing:
/// the playing track goes on.</summary>
public sealed class OriginalMenuMusic
{
    public const string Bank = "MENU.FX";
    public const int Click = 1;
    /// <summary>[9FC9]: the number of the looped track, −1 when none.</summary>
    public int Playing { get; private set; } = -1;

    public static int? Track(OriginalMenus.Screen screen) => screen switch
    {
        OriginalMenus.Screen.History => 0,
        OriginalMenus.Screen.Main => 5,
        OriginalMenus.Screen.Loading => 5,
        OriginalMenus.Screen.Defeat => 3,   // 19CB8: MENU.FX 3 looped until a key
        OriginalMenus.Screen.Victory => 4,  // 1CF40: MENU.FX 4 looped
        _ => null,
    };

    /// <summary>1CBF7: true when the track has to be started (a new number).</summary>
    public bool Request(int track)
    {
        if (track == Playing) return false;
        Playing = track; return true;
    }

    /// <summary>The prepared WAV of a MENU.FX sound (one variant), looped when <paramref name="loop"/>.</summary>
    public static AudioStreamWav? Stream(int sound, bool loop)
    {
        var bank = OriginalSoundBank.Load();
        if (bank.Choose(Bank, sound, 0) is not { } variant) return null;
        var source = OriginalSoundBank.Stream(variant);
        if (!loop) return source;
        var copy = (AudioStreamWav)source.Duplicate();
        copy.LoopMode = AudioStreamWav.LoopModeEnum.Forward; copy.LoopBegin = 0; copy.LoopEnd = variant.Frames;
        return copy;
    }
}
