using Godot;
namespace Northwind.Remake;

/// <summary>The smithy over the map: the laboratory with a roof of its own and an anvil (tools/make_smithy.py), the glow of the fire while something is forged. The port asks for it through <see cref="SkirmishMain.SmithyLook"/>.</summary>
public static class SmithyLook
{
    private const int First = 1665, Last = 1690, Columns = 13, Wide = 128, High = 95;
    private static readonly Vector2 Cell = new(128, 96), Anvil = new(86, 71);
    private static Texture2D? _sheet;
    private static Texture2D Sheet => _sheet ??= GD.Load<Texture2D>("res://remake/art/smithy.png");

    public static bool Draw(SkirmishMain game, SkirmishActor smithy)
    {
        if (smithy.Frame is < First or > Last) return false;
        var at = SkirmishMain.OriginalAnchor(smithy, Wide, High);
        var frame = new BattleFrame { TemplateFile = "SMITHY__02.DAT", TemplateIndex = 12, Frame = smithy.Frame, Width = Wide, Height = High };
        if (game.Pictures?.Frame(game, frame, at, -1) != true)
            game.DrawTextureRectRegion(Sheet, new Rect2(at, Cell), new Rect2(new Vector2((smithy.Frame - First) % Columns, (smithy.Frame - First) / Columns) * Cell, Cell));
        if (!Skirmish.IsSmithy(smithy) || game.Battle.ForgeWork(smithy).Queue.Length == 0) return true;
        float beat = .5f + .5f * MathF.Sin((float)game.Battle.Elapsed * 7 + smithy.Id);   // the light of the fire on the anvil
        for (int ring = 4; ring > 0; ring--) game.DrawCircle(at + Anvil, ring * (3.5f + beat), new Color(1, .45f + .1f * (4 - ring), .1f, .10f + .05f * beat), true, -1, true);
        for (int k = 0; k < 4; k++)
        {   // sparks
            float t = (float)((game.Battle.Elapsed * 1.7 + k * .27) % 1); if (t > .55f) continue;
            game.DrawCircle(at + Anvil + new Vector2((k - 1.5f) * 16 * t, -18 * t + 34 * t * t), .9f, new Color(1, .85f, .4f, 1 - t * 1.6f), true, -1, true);
        }
        return true;
    }
}
