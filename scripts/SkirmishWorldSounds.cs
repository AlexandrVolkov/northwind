using System;
using System.Collections.Generic;
using System.Linq;
using Godot;
namespace Northwind;

/// <summary>The sounds of the world in the scene (docs/world-sounds.md): the mode 0 of the mixer (1433D, 13F93). The volume of the two sides comes from the cell of the sound and the cell in the middle of the view, anew while the sound lasts,
/// so it follows the camera; from 16 cells on nothing is heard. ADAPTER: Godot players on the buses panned hard to the left and to the right instead of the mixer 14279.</summary>
public partial class SkirmishMain
{
    /// <summary>The remake keeps the soft panorama of Godot (<see cref="AudioStreamPlayer2D"/>); in the original a sound of the world comes from one side only.</summary>
    public static bool SoftPanorama { get; set; }
    /// <summary>The loudness (0…1) of a sound of a bank, with a place on the map or without one; null in the port: as loud as the mixer makes it.</summary>
    public Func<string, int, bool, float>? Loudness { get; set; }
    private readonly Dictionary<Node, float> _shares = [];
    /// <summary>70A6: the table of the mixer has 255 voices.</summary>
    public const int WorldVoices = 255;
    private readonly List<(Node Player, string File, Vector2I Cell)> _voices = [];
    private OriginalSoundBank? _soundBank;

    /// <summary>13FA4: the cell [1906] + 7, [190A] + 7 in the middle of the view of the original. ADAPTER: the middle of the map window of any size.</summary>
    public Vector2I SoundCentre() => (Vector2I)(VisibleWorld().GetCenter() / 32).Floor();
    /// <summary>13F93: the volumes (0..128) of the left and the right side of a sound at the cell.</summary>
    public (int Left, int Right) SoundGains(Vector2I cell) { var c = SoundCentre(); return OriginalStereoMixer.Gains(cell.X - c.X, cell.Y - c.Y); }

    /// <summary>Plays the simulation's sounds (A416/A47E/A4C2) from the original banks. As the mixer does (1414D), a sample that already plays on more than one channel is not started again.</summary>
    private void PlaySounds()
    {
        for (int i = _voices.Count - 1; i >= 0; i--)
        {
            if (_voices[i].Player is AudioStreamPlayer2D { Playing: true }) continue;
            if (_voices[i].Player is AudioStreamPlayer { Playing: true } side) { Place(side, _voices[i].Cell); continue; }
            _shares.Remove(_voices[i].Player); _voices[i].Player.QueueFree(); _voices.RemoveAt(i);
        }
        if (Battle.Sounds.Count == 0) return;
        _soundBank ??= OriginalSoundBank.Load();
        foreach (var sound in Battle.Sounds)
        {
            if (_soundBank.Choose(sound.Bank, sound.Id, sound.Random) is not { } variant) continue;
            if (_voices.Count(v => v.File == variant.File) > 1 || _voices.Count >= (SoftPanorama ? 32 : WorldVoices)) continue;
            float share = Loudness?.Invoke(sound.Bank, sound.Id, true) ?? 1; if (share <= 0) continue;
            var cell = (Vector2I)(sound.Position / 32).Floor(); var stream = OriginalSoundBank.Stream(variant);
            if (SoftPanorama) { var soft = new AudioStreamPlayer2D { Stream = stream, Position = sound.Position, MaxDistance = 1600, VolumeLinear = share }; AddChild(soft); soft.Play(); _voices.Add((soft, variant.File, cell)); continue; }
            EnsureBus(AmbientLeftBus, -1); EnsureBus(AmbientRightBus, 1);
            var player = new AudioStreamPlayer { Stream = stream }; if (share < 1) _shares[player] = share; Place(player, cell);
            AddChild(player); player.Play(); _voices.Add((player, variant.File, cell));
        }
        Battle.Sounds.Clear();
    }

    /// <summary>The voices of the world at the cell: the bus and the volume (tests).</summary>
    internal IEnumerable<(string Bus, int Volume)> VoicesAt(Vector2I cell) => _voices.Where(v => v.Cell == cell).Select(v => v.Player).OfType<AudioStreamPlayer>().Select(p => ((string)p.Bus, Mathf.RoundToInt(p.VolumeLinear * 128)));

    /// <summary>13F93 leaves one of the two volumes at 0 everywhere, so one player on the bus of its side is enough.</summary>
    private void Place(AudioStreamPlayer player, Vector2I cell)
    {
        var (left, right) = SoundGains(cell); string bus = left > 0 ? AmbientLeftBus : AmbientRightBus;
        if (player.Bus != bus) player.Bus = bus;
        player.VolumeLinear = Math.Max(left, right) / 128f * _shares.GetValueOrDefault(player, 1);
    }
}
