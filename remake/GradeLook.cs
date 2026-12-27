using Godot;
namespace Northwind.Remake;

/// <summary>A building shows its level from afar: a roof of fresh red-brown shingles, of aspen shingles silvered by the weather, of old gilding in the place of the thatch; the tower has a hoop round its walls for every level, for the one with a machine has no roof.</summary>
public static class GradeLook
{
    private static readonly Color[] Roofs = [Colors.White, new(.70f, .42f, .22f), new(.60f, .61f, .58f), new(.95f, .69f, .20f)];
    private static readonly Color Iron = new("a9aca6"), Gilt = new("f0b840");
    public static Color Of(int grade) => Roofs[Math.Clamp(grade, 0, Skirmish.MaxGrade)];

    public static void Draw(SkirmishMain game, SkirmishActor house, BattleFrame frame, Vector2 at)
    {
        HdPictures.Roof(game, house.Source.TemplateIndex, frame.Frame, at, Of(house.Grade));
        if (house.Index02 != 13 || frame.Frame is < 1615 or > 1620) return;
        for (int k = 0; k < house.Grade; k++)
        {   // the left edge of the walls, the corner to the viewer, the right edge
            float t = house.Grade == 1 ? .5f : .2f + .6f * k / (house.Grade - 1); var o = at + new Vector2(5, 5); Vector2[] hoop = [o + new Vector2(3 - 2 * t, 35 + 38 * t), o + new Vector2(26, 42 + 37 * t), o + new Vector2(43 + 2 * t, 37 + 29 * t)];
            var color = house.Grade >= Skirmish.MaxGrade ? Gilt : Iron; game.DrawPolyline(hoop, new Color(0, 0, 0, .6f), 4.4f, true); game.DrawPolyline([hoop[0], hoop[1]], color.Darkened(.12f), 2.6f, true); game.DrawPolyline([hoop[1], hoop[2]], color.Darkened(.35f), 2.6f, true);
        }
    }
}
