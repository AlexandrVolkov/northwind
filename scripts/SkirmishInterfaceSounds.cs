using System;
using System.Collections.Generic;
using System.Linq;
using Godot;
namespace Northwind;

/// <summary>The sounds of the interface (docs/sound-events.md): A4A9 plays a number of WORK.FX without a place on the map (1416B, once). Until 26.12 the port asked for none of them on the map.
/// ADAPTER: 1416B takes a byte of 9E69 ([19ED]) for the variant; every sound of WORK.FX used here has one variant, so the byte changes nothing that is heard. The port does not take it, as in the window of messages:
/// a click that is not in the journal must not move the random stream the world draws from.</summary>
public partial class SkirmishMain
{
    /// <summary>4AF8, 4BA1: one object is selected, a unit or a building.</summary>
    public const int SelectSound = 4;
    /// <summary>4C3B: a new squad got its flag.</summary>
    public const int SquadSound = 5;
    /// <summary>5084: the place of a building is accepted.</summary>
    public const int SiteSound = 6;
    /// <summary>4DA1, 4EF4, 5128, 5315, 543E: an order on the map is confirmed. The orders by the small map (4580) have no sound.</summary>
    public const int OrderSound = 4;
    /// <summary>5CD3: the list «Выбор» is closed.</summary>
    public const int CloseSound = 2;
    /// <summary>1249B: the player took an item.</summary>
    public const int PickupSound = 0x13;
    private readonly List<(AudioStreamPlayer Player, string File)> _interfaceVoices = [];
    /// <summary>Called for every sound the interface has started (tests).</summary>
    internal Action<int>? InterfaceSoundStarted;

    /// <summary>A4A9: 0 is silent; 1414D: a sample that already plays on more than one channel is not started again.</summary>
    internal void InterfaceSound(int id)
    {
        if (id == 0) return;
        _soundBank ??= OriginalSoundBank.Load();
        if (_soundBank.Choose("WORK.FX", id, 0) is not { } variant) return;
        foreach (var (player, _) in _interfaceVoices.Where(v => !v.Player.Playing).ToArray()) { _interfaceVoices.RemoveAll(v => v.Player == player); player.QueueFree(); }
        if (_interfaceVoices.Count(v => v.File == variant.File) > 1) return;
        var voice = new AudioStreamPlayer { Stream = OriginalSoundBank.Stream(variant), VolumeLinear = Loudness?.Invoke("WORK.FX", id, false) ?? 1 };
        AddChild(voice); voice.Play(); _interfaceVoices.Add((voice, variant.File));
        InterfaceSoundStarted?.Invoke(id);
    }
}
