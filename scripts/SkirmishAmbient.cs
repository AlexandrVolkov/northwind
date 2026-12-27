using Godot;
namespace Northwind;

/// <summary>The sound of the world of a mission (docs/sound-driver.md, docs/campaign-audio.md): 14838 starts six looped channels of MAP_1.FX, sounds 3, 1, 0, 4, 5, 2 (148ED..14956, mode 3);
/// 141E0 puts the sound number into the voice +1Bh, so the channel of sound n is weighted by the bins n of the two listeners of 1495C (left 6BCF, right 6BDF) over the SEG2 indices rewritten by 14838
/// (<see cref="OriginalAmbientWeights.ForMission"/>). The listeners stand at the cells (0, 7) and (14, 7) of the camera. Adapters: the voices are Godot players, the left and right weights are the
/// linear volumes (weight / 128) of two players per sound panned hard left and right, not the mixer 140DB/144DA; the sound and ambient switches [9091]/[9092] are taken as on.</summary>
public partial class SkirmishMain
{
    public static readonly int[] AmbientSounds = [3, 1, 0, 4, 5, 2];
    public const string AmbientLeftBus = "AmbientLeft", AmbientRightBus = "AmbientRight";
    private OriginalAmbientWeights? _ambient;
    private MapData? _ambientMap;
    private readonly AudioStreamPlayer?[] _ambientLeft = new AudioStreamPlayer?[6], _ambientRight = new AudioStreamPlayer?[6];
    public OriginalAmbientWeights? Ambient => _ambient;

    /// <summary>The (left, right) linear volumes of the channel of <paramref name="sound"/>.</summary>
    public (float Left, float Right) AmbientVolume(int sound) =>
        (_ambientLeft[System.Array.IndexOf(AmbientSounds, sound)]?.VolumeLinear ?? 0, _ambientRight[System.Array.IndexOf(AmbientSounds, sound)]?.VolumeLinear ?? 0);

    /// <summary>The cell of the camera of 1495C ([1906]/[190A]): the upper left visible cell, kept so that both listeners are on the map.</summary>
    public Vector2I AmbientCamera()
    {
        var map = Battle.Map; var corner = VisibleWorld().Position;
        return new Vector2I(Mathf.Clamp((int)(corner.X / 32), 0, map.Width - 15), Mathf.Clamp((int)(corner.Y / 32), 0, map.Height - 8));
    }

    private static int EnsureBus(string name, float pan)
    {
        int bus = AudioServer.GetBusIndex(name);
        if (bus >= 0) return bus;
        AudioServer.AddBus(); bus = AudioServer.BusCount - 1; AudioServer.SetBusName(bus, name);
        AudioServer.AddBusEffect(bus, new AudioEffectPanner { Pan = pan });
        return bus;
    }

    private AudioStreamPlayer AmbientPlayer(AudioStream stream, string bus)
    {
        var player = new AudioStreamPlayer { Stream = stream, Bus = bus, VolumeLinear = 0 };
        AddChild(player); player.Play(); return player;
    }

    /// <summary>14838 on the map of the battle: the weights over the rewritten indices and the six looped channels; 1495C each frame.</summary>
    private void UpdateAmbient()
    {
        if (Battle?.Map is not { } map || map.Width < 15 || map.Height < 8) return;
        if (_ambientMap != map)
        {
            StopAmbient();
            _ambientMap = map; _ambient = OriginalAmbientWeights.ForMission(map);
            EnsureBus(AmbientLeftBus, -1); EnsureBus(AmbientRightBus, 1);
            _soundBank ??= OriginalSoundBank.Load();
            for (int k = 0; k < AmbientSounds.Length; k++)
            {
                if (_soundBank.Choose("MAP_1.FX", AmbientSounds[k], 0) is not { } variant) continue;   // one variant per sound: 9E69 picks it whatever the random number
                var source = OriginalSoundBank.Stream(variant);
                var looped = (AudioStreamWav)source.Duplicate();
                looped.LoopMode = AudioStreamWav.LoopModeEnum.Forward; looped.LoopBegin = 0; looped.LoopEnd = variant.Frames;
                _ambientLeft[k] = AmbientPlayer(looped, AmbientLeftBus); _ambientRight[k] = AmbientPlayer(looped, AmbientRightBus);
            }
        }
        var camera = AmbientCamera();
        _ambient!.Update(camera.X, camera.Y, true, true);
        var w = _ambient.Weights;
        for (int k = 0; k < AmbientSounds.Length; k++)
        {
            int n = AmbientSounds[k];
            if (_ambientLeft[k] is { } l) l.VolumeLinear = w[n] / 128f * (Loudness?.Invoke("MAP_1.FX", n, true) ?? 1);
            if (_ambientRight[k] is { } r) r.VolumeLinear = w[16 + n] / 128f * (Loudness?.Invoke("MAP_1.FX", n, true) ?? 1);
        }
    }

    private void StopAmbient()
    {
        foreach (var players in new[] { _ambientLeft, _ambientRight })
            for (int k = 0; k < players.Length; k++)
                if (players[k] is { } p) { var stream = p.Stream; p.Stop(); p.Stream = null; RemoveChild(p); p.QueueFree(); stream?.Dispose(); players[k] = null; }
        _ambient = null; _ambientMap = null;
    }
}
