using Godot;
using Northwind;

public partial class TestRunner
{
    /// <summary>3C61 on the exits of the mission: 64 steps at the vertical retrace, the world stopped meanwhile, then the exit.</summary>
    private async Task FadeSceneChecks()
    {
        var scene = GD.Load<PackedScene>("res://scenes/skirmish.tscn").Instantiate<SkirmishMain>(); AddChild(scene);
        for (int i = 0; i < 5; i++) await ToSignal(GetTree(), SceneTree.SignalName.ProcessFrame);
        bool done = false; long updates = scene.Battle.UpdatesRun;
        scene.FadeOut(() => done = true);
        await ToSignal(GetTree().CreateTimer(0.4), SceneTreeTimer.SignalName.Timeout);
        int middle = scene.FadeStep;
        if (DisplayServer.GetName() != "headless")
        {
            await ToSignal(RenderingServer.Singleton, RenderingServer.SignalName.FramePostDraw);
            DirAccess.MakeDirRecursiveAbsolute(ProjectSettings.GlobalizePath("res://build"));
            GetViewport().GetTexture().GetImage().SavePng("res://build/scene-fade.png");
        }
        Check(scene.Fading && !done && middle > 10 && middle < 60 && scene.Battle.UpdatesRun == updates, $"3C61 darkens step by step while the world waits (step {middle})");
        await ToSignal(GetTree().CreateTimer(0.9), SceneTreeTimer.SignalName.Timeout);
        Check(done && !scene.Fading, "After 64 steps (about 1.07 s at 60 Hz) the exit follows and the palette is back");
        done = false; bool sounded = scene.Ambient != null, silent = false; scene.FadeOut(() => { done = true; silent = scene.Ambient == null; }, 0x4b);
        if (DisplayServer.GetName() != "headless")
        {
            for (int i = 0; i < 600 && scene.MessageShown == ""; i++) await ToSignal(GetTree(), SceneTree.SignalName.ProcessFrame);
            await ToSignal(RenderingServer.Singleton, RenderingServer.SignalName.FramePostDraw);
            GetViewport().GetTexture().GetImage().SavePng("res://build/scene-map-message.png");
        }
        await ToSignal(GetTree().CreateTimer(1.2), SceneTreeTimer.SignalName.Timeout);
        for (int i = 0; i < 4; i++) await ToSignal(GetTree(), SceneTree.SignalName.ProcessFrame);
        Check(done && scene.MessageShown == " Переход на новую карту..." && !scene.Fading, $"Before the next map 15501(4Bh) writes the message of MESSAGES.TXT on the cleared screen ('{scene.MessageShown}')");
        Check(sounded && silent, $"14201 (327D) stops the sounds of the map after the message, before the next one is loaded ({sounded}, {silent})");
        done = false; scene.FadeOut(() => done = true, 0x4b, 0x4d); string both = " Переход на новую карту...\n Имитация изменений на карте...";
        for (int i = 0; i < 600 && !(scene.MessageShown == both); i++) await ToSignal(GetTree(), SceneTree.SignalName.ProcessFrame);
        Check(!done && scene.Fading && scene.MessageShown == both, $"On the way back 336A writes 4Dh under it before the time of the map is made up ('{scene.MessageShown}')");
        if (DisplayServer.GetName() != "headless") { await ToSignal(RenderingServer.Singleton, RenderingServer.SignalName.FramePostDraw); GetViewport().GetTexture().GetImage().SavePng("res://build/scene-map-messages.png"); }
        for (int i = 0; i < 10 && !done; i++) await ToSignal(GetTree(), SceneTree.SignalName.ProcessFrame); Check(done && !scene.Fading, "Then the map opens");
        RemoveChild(scene); scene.Free();
    }
}
