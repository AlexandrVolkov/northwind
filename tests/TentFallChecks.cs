using System.Buffers.Binary;
using Godot;
using Northwind;
using Northwind.Remake;

public partial class TestRunner
{
    /// <summary>The mode <c>tent-fall</c>: the tent of the horde loses its condition and goes through the eight destruction frames of the original, then leaves its ruin; TENT_PORT=1 draws it with the
    /// pictures of the port. With a window it saves build/tent-N.png.</summary>
    private async System.Threading.Tasks.Task TentFall()
    {
        if (DisplayServer.GetName() != "headless") RenderingServer.RenderLoopEnabled = false;
        await ToSignal(GetTree(), SceneTree.SignalName.ProcessFrame); bool port = System.Environment.GetEnvironmentVariable("TENT_PORT") == "1"; var director = port ? null : RemakeDirector.Install(GetTree());
        var game = GD.Load<PackedScene>("res://scenes/skirmish.tscn").Instantiate<SkirmishMain>(); AddChild(game); for (int i = 0; i < 3; i++) await ToSignal(GetTree(), SceneTree.SignalName.ProcessFrame);
        var b = game.Battle; b.Paused = false; void Run(int ticks) { for (int t = 0; t < ticks; t++) b.Advance(1 / 18.2); }
        foreach (var c in b.Camps) BinaryPrimitives.WriteUInt32LittleEndian(c.AsSpan(0x23), 3);
        SkirmishActor? tent = null; for (int t = 0; t < 400 && tent is not { ConstructionRemaining: <= 0 }; t++) { Run(18); tent = b.Actors.FirstOrDefault(a => a.Alive && a.Source.TemplateFile == "ARMY__01.DAT" && a.Source.TemplateName == "Шатер"); }
        Check(tent is { ConstructionRemaining: <= 0 }, "The tent of the horde stands");
        int first = BinaryPrimitives.ReadUInt16LittleEndian(tent!.Parameters.AsSpan(0x48)); var bundled = GameData.Read<BattleFramesData>("res://assets/imported/battle_frames.json").Frames.Where(f => f.TemplateFile == "ARMY__01.DAT" && f.TemplateIndex == 18).ToDictionary(f => f.Frame);
        game.ShowFog = false; b.SetCheats(SkirmishCheats.OpenMap); game.FocusWorld(tent.Position); await RemakeShot("tent-0");
        var seen = new List<int>(); int shot = 1;
        for (int condition = 126; condition > 0; condition--)
        {
            tent.Record[0x19] = (byte)condition; Run(1); if (seen.Contains(tent.Frame)) continue;
            seen.Add(tent.Frame); Check(bundled.TryGetValue(tent.Frame, out var frame) && (port || (game.Pictures as HdPictures)?.Look(frame, default) != null), $"The frame {tent.Frame - first} of the tent (condition {condition}) has a picture"); int stage = tent.Frame;
            for (int t = 0; t < 50; t++) { tent.Record[0x19] = tent.Record[0x1a] = (byte)condition; tent.Record[0x14] = 0; BinaryPrimitives.WriteUInt16LittleEndian(tent.Record.AsSpan(1), (ushort)stage); Run(1); }   // the smoke goes; its people would mend it meanwhile (the frames of the construction, as in the original)
            await RemakeShot($"tent-{shot++}");
        }
        GD.Print("TENT frames " + string.Join(",", seen.Select(f => f - first)));
        Check(seen.Count >= 8 && seen.Zip(seen.Skip(1)).All(p => p.First < p.Second), "The tent falls stage by stage");
        int last = tent.Frame; tent.Record[0x19] = 0xff; Run(12);
        Check(tent.Removed && b.PoolRuins.Any(r => r[1] == 1 && BinaryPrimitives.ReadUInt16LittleEndian(r.AsSpan(3)) == last), "The fallen tent leaves its last frame as the ruin"); await RemakeShot($"tent-{shot}");
        director?.QueueFree(); game.QueueFree(); await ToSignal(GetTree(), SceneTree.SignalName.ProcessFrame);
    }
}
