using Godot;
namespace Northwind.Remake;

/// <summary>The start of the remake (docs/remake.md): the menus and the mission are those of the port, <see cref="RemakeDirector"/> puts the remake over every mission.</summary>
public partial class RemakeBoot : Node
{
    public override void _Ready()
    {
        GetWindow().Title = "Орда — Северный ветер: ремейк";
        CallDeferred(MethodName.Start);
    }
    private void Start()
    {
        RemakeDirector.Install(GetTree());
        GetTree().ChangeSceneToFile("res://scenes/menus.tscn");
    }
}
