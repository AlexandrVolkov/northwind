using Godot;
namespace Northwind.Remake;

/// <summary>The start of the game by default (docs/remake.md): the menus and the mission are those of the port, <see cref="RemakeDirector"/> puts the remake over every mission.</summary>
public partial class RemakeBoot : Node
{
    /// <summary>The folder of the saves and the settings of the remake, beside that of the port; the preset of the export names the same one.</summary>
    public const string Folder = "NorthwindRemake";

    public override void _Ready()
    {
        GetWindow().Title = "Орда — Северный ветер: ремейк";
        if (OwnFolder() && DisplayServer.GetName() != "headless") DisplaySettings.Apply();
        DisplaySettings.UseStrongAi(); CheatSettings.Load(); RemakeSettings.Load(); CallDeferred(MethodName.Start);
    }
    private void Start()
    {
        RemakeDirector.Install(GetTree());
        GetTree().ChangeSceneToFile("res://scenes/menus.tscn");
    }
    /// <summary>user:// becomes the folder of the remake however it was started (the editor has no feature tag), so the saves of the two games never meet. The first time it takes the screen settings of the port along.
    /// False: it is there already (the export).</summary>
    public static bool OwnFolder()
    {
        const string use = "application/config/use_custom_user_dir", name = "application/config/custom_user_dir_name", settings = "user://display.json";
        if ((bool)ProjectSettings.GetSettingWithOverride(use) && (string)ProjectSettings.GetSettingWithOverride(name) == Folder) return false;
        string of = ProjectSettings.GlobalizePath(settings);
        ProjectSettings.SetSetting(use, true); ProjectSettings.SetSetting(name, Folder);
        string mine = ProjectSettings.GlobalizePath(settings); if (mine == of) { GD.PushWarning("The remake shares the folder of the port"); return false; }
        System.IO.Directory.CreateDirectory(System.IO.Path.GetDirectoryName(mine)!);
        if (!System.IO.File.Exists(mine) && System.IO.File.Exists(of)) System.IO.File.Copy(of, mine);
        DisplaySettings.Load(); return true;
    }
}
