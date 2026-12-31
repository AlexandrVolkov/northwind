using System;
using System.Collections.Generic;
using System.Linq;
using System.Text.Json;
using System.Threading.Tasks;
using Godot;
using Northwind;

/// <summary>31.12 (Alexandr: «попробуй сам сделать 3д модели, как уж получится, по примеру тех что есть в игре»): the three local legends as models of their own,
/// put together from simple shapes with fur and bark of noise, posed by code and filmed from above and aside as the units of the game were (light from the upper left).
/// Mode <c>render-legends</c> writes one picture for each frame of data/remake_legend_models.json into build/legends/; tools/legend_model_sheets.py adds the shadow and packs the sheets.
/// Run it with a display: <c>xvfb-run godot --rendering-driver opengl3 tests/TestRunner.tscn -- render-legends</c>.</summary>
public partial class TestRunner
{
    /// <summary>The picture of a frame: 100 × 100 points of the world, twice as large; the feet at (50, 78).</summary>
    public const int LegendCell = 100, LegendScale = 2, LegendFeetY = 78;
    private const float LegendUnits = 6.4f;   // the height of the picture in metres of the model: 1 m = 15.6 points of the world, a man of 1.8 m is 28
    private const float LegendElevation = 52;   // degrees above the ground

    private sealed class Rig
    {
        public readonly Node3D Root = new(), Body = new();
        public readonly Dictionary<string, Node3D> J = [];
        public Node3D this[string name] => J[name];
    }

    private async Task RenderLegendModels()
    {
        async Task Frames(int n) { for (int i = 0; i < n; i++) await ToSignal(GetTree(), SceneTree.SignalName.ProcessFrame); }
        using var plan = JsonDocument.Parse(System.IO.File.ReadAllText(ProjectSettings.GlobalizePath("res://data/remake_legend_models.json")));
        string only = System.Environment.GetEnvironmentVariable("LEGEND_MODEL") ?? "", every = System.Environment.GetEnvironmentVariable("LEGEND_EVERY") ?? "";
        int size = LegendCell * LegendScale;
        var view = new SubViewport { Size = new(size, size), TransparentBg = true, OwnWorld3D = true, RenderTargetUpdateMode = SubViewport.UpdateMode.Always, Msaa3D = Viewport.Msaa.Msaa8X };
        AddChild(view);
        var env = new Godot.Environment { BackgroundMode = Godot.Environment.BGMode.ClearColor, AmbientLightSource = Godot.Environment.AmbientSource.Color, AmbientLightColor = new Color(0.62f, 0.6f, 0.55f), AmbientLightEnergy = 0.42f, TonemapMode = Godot.Environment.ToneMapper.Filmic };
        view.AddChild(new WorldEnvironment { Environment = env });
        var sun = new DirectionalLight3D { LightEnergy = 1.6f, LightColor = new Color(1, 0.95f, 0.85f) }; view.AddChild(sun); sun.RotationDegrees = new Vector3(-50, 40, 0);
        var fill = new DirectionalLight3D { LightEnergy = 0.35f, LightColor = new Color(0.7f, 0.75f, 0.9f) }; view.AddChild(fill); fill.RotationDegrees = new Vector3(-20, -140, 0);
        var cam = new Camera3D { Projection = Camera3D.ProjectionType.Orthogonal, Size = LegendUnits, Near = 0.1f, Far = 100 };
        view.AddChild(cam);
        float el = Mathf.DegToRad(LegendElevation); cam.Position = new Vector3(0, 30 * Mathf.Sin(el), 30 * Mathf.Cos(el)); cam.LookAt(Vector3.Zero, Vector3.Up);
        cam.VOffset = (LegendFeetY - LegendCell / 2f) / LegendCell * LegendUnits;   // the ground point of the feet below the middle
        var dir = ProjectSettings.GlobalizePath("res://build/legends"); System.IO.Directory.CreateDirectory(dir);
        foreach (var legend in plan.RootElement.GetProperty("legends").EnumerateArray())
        {
            string model = legend.GetProperty("model").GetString()!; if (only != "" && only != model) continue;
            var rig = model switch { "bear" => Bear(), "centaur" => Centaur(), _ => Leshy() }; view.AddChild(rig.Root);
            string folder = System.IO.Path.Combine(dir, model); System.IO.Directory.CreateDirectory(folder); int made = 0;
            foreach (var f in legend.GetProperty("frames").EnumerateArray())
            {
                int frame = f[0].GetInt32(); string anim = f[1].GetString()!, direction = f[2].GetString()!; int phase = f[3].GetInt32(), count = f[4].GetInt32();
                if (every != "" && phase != 0 && anim != "attack") continue;
                Pose(model, rig, anim, direction, phase, count); await Frames(3);
                var image = view.GetTexture().GetImage(); image.SavePng(System.IO.Path.Combine(folder, $"{frame}.png")); made++;
            }
            GD.Print($"LEGEND_MODEL {model}: {made} frames");
            rig.Root.QueueFree(); await Frames(2);
        }
        view.QueueFree(); await Frames(2);
        Check(true, "The legends are filmed");
    }

    // ---- the shapes ----
    private static readonly Dictionary<(int, float, float), Texture2D> Grains = [];
    /// <summary>A grain of fur or bark: noise from dark to bright, laid on the shape from three sides.</summary>
    private static Texture2D Grain(int kind, float frequency, float stretch)
    {
        if (Grains.TryGetValue((kind, frequency, stretch), out var made)) return made;
        var noise = new FastNoiseLite { NoiseType = kind == 0 ? FastNoiseLite.NoiseTypeEnum.SimplexSmooth : FastNoiseLite.NoiseTypeEnum.Cellular, Frequency = frequency, FractalType = FastNoiseLite.FractalTypeEnum.Fbm, FractalOctaves = 4, Seed = 31 + kind };
        var image = Image.CreateEmpty(256, 256, false, Image.Format.Rgb8);
        for (int y = 0; y < 256; y++) for (int x = 0; x < 256; x++)
        {
            float v = noise.GetNoise2D(x, y * stretch) * 0.5f + 0.5f; v = 0.45f + 0.65f * Mathf.Clamp(v, 0, 1); image.SetPixel(x, y, new Color(v, v, v));
        }
        return Grains[(kind, frequency, stretch)] = ImageTexture.CreateFromImage(image);
    }
    private static StandardMaterial3D Mat(Color color, Texture2D? grain = null, float scale = 1, float rough = 0.9f, float metal = 0, Color? glow = null)
    {
        var m = new StandardMaterial3D { AlbedoColor = color, Roughness = rough, Metallic = metal };
        if (grain != null) { m.AlbedoTexture = grain; m.Uv1Triplanar = true; m.Uv1Scale = Vector3.One * scale; }
        if (glow is { } g) { m.EmissionEnabled = true; m.Emission = g; m.EmissionEnergyMultiplier = 2.2f; }
        return m;
    }
    private static MeshInstance3D Ball(Node3D parent, Vector3 at, Vector3 scale, Material m, float r = 1)
    { var p = new MeshInstance3D { Mesh = new SphereMesh { Radius = r, Height = 2 * r, RadialSegments = 24, Rings = 12 }, MaterialOverride = m, Position = at, Scale = scale }; parent.AddChild(p); return p; }
    /// <summary>A rod from the joint downwards (or along the given axis), tapered.</summary>
    private static MeshInstance3D Rod(Node3D parent, Vector3 at, float length, float top, float bottom, Material m, Vector3? tilt = null)
    {
        var p = new MeshInstance3D { Mesh = new CylinderMesh { Height = length, TopRadius = top, BottomRadius = bottom, RadialSegments = 14 }, MaterialOverride = m };
        var holder = new Node3D { Position = at }; parent.AddChild(holder); if (tilt is { } t) holder.RotationDegrees = t; holder.AddChild(p); p.Position = new Vector3(0, -length / 2, 0); return p;
    }
    private static MeshInstance3D Cone(Node3D parent, Vector3 at, float length, float radius, Material m, Vector3 tilt)
    {
        var p = new MeshInstance3D { Mesh = new CylinderMesh { Height = length, TopRadius = 0.005f, BottomRadius = radius, RadialSegments = 12 }, MaterialOverride = m };
        var holder = new Node3D { Position = at, RotationDegrees = tilt }; parent.AddChild(holder); holder.AddChild(p); p.Position = new Vector3(0, length / 2, 0); return p;
    }
    private static Node3D Joint(Rig rig, string name, Node3D parent, Vector3 at) { var j = new Node3D { Position = at, Name = name }; parent.AddChild(j); rig.J[name] = j; return j; }

    // ---- the bear (Полевик): a beast of the fields twice the height of a man ----
    private static Rig Bear()
    {
        var r = new Rig(); r.Root.AddChild(r.Body); r.Body.Position = new Vector3(0, 0, 0);
        var fur = Mat(new Color(0.36f, 0.22f, 0.12f), Grain(0, 0.09f, 3), 1.4f); var dark = Mat(new Color(0.2f, 0.12f, 0.07f), Grain(0, 0.12f, 3), 1.6f);
        var snout = Mat(new Color(0.55f, 0.4f, 0.26f), Grain(0, 0.1f, 1), 2); var claw = Mat(new Color(0.85f, 0.8f, 0.7f), null, 1, 0.5f); var eye = Mat(new Color(0.9f, 0.2f, 0.05f), null, 1, 0.3f, 0, new Color(1, 0.25f, 0.05f)); var nose = Mat(new Color(0.05f, 0.04f, 0.04f), null, 1, 0.3f);
        var hips = Joint(r, "hips", r.Body, new Vector3(0, 1.55f, 1.05f));
        var trunk = Joint(r, "trunk", hips, Vector3.Zero);   // the front half turns round the hips: the bear rears
        Ball(trunk, new Vector3(0, 0.05f, -1.0f), new Vector3(1.2f, 1.0f, 1.75f), fur);
        Ball(trunk, new Vector3(0, 0.55f, -1.55f), new Vector3(0.95f, 0.75f, 0.8f), fur);   // the hump
        Ball(hips, new Vector3(0, 0.1f, 0.15f), new Vector3(1.05f, 0.95f, 0.95f), fur);
        var head = Joint(r, "head", trunk, new Vector3(0, 0.45f, -2.55f));
        Ball(head, Vector3.Zero, new Vector3(0.82f, 0.74f, 0.82f), fur);
        Ball(head, new Vector3(0, -0.18f, -0.75f), new Vector3(0.4f, 0.32f, 0.52f), snout);
        Ball(head, new Vector3(0, -0.08f, -1.25f), new Vector3(0.14f, 0.11f, 0.09f), nose);
        foreach (int s in new[] { -1, 1 }) { Ball(head, new Vector3(0.5f * s, 0.6f, 0.05f), new Vector3(0.24f, 0.26f, 0.14f), dark); Ball(head, new Vector3(0.32f * s, 0.18f, -0.62f), new Vector3(0.09f, 0.08f, 0.08f), eye); }
        var jaw = Joint(r, "jaw", head, new Vector3(0, -0.36f, -0.45f)); Ball(jaw, new Vector3(0, -0.05f, -0.3f), new Vector3(0.3f, 0.13f, 0.42f), snout); foreach (int f in new[] { -1, 1 }) Cone(head, new Vector3(0.16f * f, -0.36f, -1.02f), 0.2f, 0.04f, claw, new Vector3(180, 0, 0));
        foreach (var (name, at, parent) in new[] { ("fl", new Vector3(-0.62f, -0.2f, -1.75f), trunk), ("fr", new Vector3(0.62f, -0.2f, -1.75f), trunk), ("bl", new Vector3(-0.68f, -0.1f, 0.15f), hips), ("br", new Vector3(0.68f, -0.1f, 0.15f), hips) })
        {
            var leg = Joint(r, name, parent, at); Rod(leg, Vector3.Zero, 1.25f, 0.42f, 0.3f, fur);
            var paw = Joint(r, name + "p", leg, new Vector3(0, -1.25f, 0)); Ball(paw, new Vector3(0, -0.08f, -0.12f), new Vector3(0.36f, 0.22f, 0.45f), dark);
            for (int c = -1; c <= 1; c++) Cone(paw, new Vector3(0.12f * c, -0.12f, -0.5f), 0.22f, 0.05f, claw, new Vector3(-100, 0, 0));
        }
        return r;
    }

    // ---- the centaur (Святогор, a bogatyr grown into his horse, like Полкан of the tales) ----
    private static Rig Centaur()
    {
        var r = new Rig(); r.Root.AddChild(r.Body);
        var coat = Mat(new Color(0.36f, 0.2f, 0.11f), Grain(0, 0.08f, 2), 1.5f); var mane = Mat(new Color(0.12f, 0.08f, 0.05f), Grain(0, 0.2f, 6), 2); var hoof = Mat(new Color(0.15f, 0.13f, 0.12f), null, 1, 0.6f);
        var mail = Mat(new Color(0.62f, 0.63f, 0.66f), Grain(1, 0.25f, 1), 3, 0.45f, 0.7f); var skin = Mat(new Color(0.86f, 0.62f, 0.46f), null, 1, 0.8f); var beard = Mat(new Color(0.72f, 0.55f, 0.3f), Grain(0, 0.2f, 5), 2);
        var gold = Mat(new Color(0.85f, 0.65f, 0.2f), null, 1, 0.35f, 0.9f); var red = Mat(new Color(0.62f, 0.08f, 0.06f), Grain(0, 0.1f, 1), 1, 0.8f); var iron = Mat(new Color(0.35f, 0.35f, 0.38f), Grain(1, 0.3f, 1), 2, 0.4f, 0.8f); var wood = Mat(new Color(0.4f, 0.26f, 0.13f), Grain(0, 0.1f, 6), 2);
        var hips = Joint(r, "hips", r.Body, new Vector3(0, 1.75f, 0.95f)); var trunk = Joint(r, "trunk", hips, Vector3.Zero);
        Ball(trunk, new Vector3(0, 0, -0.95f), new Vector3(0.78f, 0.78f, 1.65f), coat); Ball(hips, new Vector3(0, 0.05f, 0.1f), new Vector3(0.8f, 0.8f, 0.8f), coat);
        var tail = Joint(r, "tail", hips, new Vector3(0, 0.35f, 0.75f)); Rod(tail, Vector3.Zero, 1.4f, 0.16f, 0.06f, mane, new Vector3(-30, 0, 0));
        foreach (var (name, at, parent) in new[] { ("fl", new Vector3(-0.42f, -0.35f, -1.8f), trunk), ("fr", new Vector3(0.42f, -0.35f, -1.8f), trunk), ("bl", new Vector3(-0.45f, -0.3f, 0.2f), hips), ("br", new Vector3(0.45f, -0.3f, 0.2f), hips) })
        {
            var leg = Joint(r, name, parent, at); Rod(leg, Vector3.Zero, 0.8f, 0.24f, 0.15f, coat);
            var knee = Joint(r, name + "k", leg, new Vector3(0, -0.8f, 0)); Rod(knee, Vector3.Zero, 0.62f, 0.11f, 0.09f, coat);
            Rod(knee, new Vector3(0, -0.62f, 0), 0.14f, 0.13f, 0.15f, hoof); Rod(knee, new Vector3(0, -0.5f, 0), 0.1f, 0.13f, 0.12f, mane);
        }
        // the man: from the withers of the horse
        var waist = Joint(r, "waist", trunk, new Vector3(0, 0.55f, -2.1f)); waist.Scale = Vector3.One * 1.22f;
        Rod(waist, new Vector3(0, 1.35f, 0), 1.35f, 0.5f, 0.42f, mail); Ball(waist, new Vector3(0, 0.08f, 0), new Vector3(0.48f, 0.2f, 0.42f), red);   // a red sash
        Ball(waist, new Vector3(0, 1.0f, -0.05f), new Vector3(0.55f, 0.45f, 0.42f), mail);
        var head = Joint(r, "head", waist, new Vector3(0, 1.62f, 0));
        Ball(head, new Vector3(0, 0.2f, 0), new Vector3(0.3f, 0.34f, 0.3f), skin);
        Cone(head, new Vector3(0, 0.05f, -0.2f), 0.75f, 0.24f, beard, new Vector3(160, 0, 0));
        Rod(head, new Vector3(0, 0.48f, 0), 0.22f, 0.31f, 0.33f, gold); Cone(head, new Vector3(0, 0.42f, 0), 0.62f, 0.31f, gold, Vector3.Zero);   // the helmet with its spike
        foreach (int s in new[] { -1, 1 })
        {
            Ball(waist, new Vector3(0.52f * s, 1.25f, 0), new Vector3(0.26f, 0.24f, 0.26f), mail);
            var arm = Joint(r, s > 0 ? "ra" : "la", waist, new Vector3(0.58f * s, 1.22f, 0)); Rod(arm, Vector3.Zero, 0.72f, 0.15f, 0.13f, mail);
            var fore = Joint(r, s > 0 ? "rf" : "lf", arm, new Vector3(0, -0.72f, 0)); Rod(fore, Vector3.Zero, 0.65f, 0.12f, 0.1f, skin); Ball(fore, new Vector3(0, -0.68f, 0), new Vector3(0.13f, 0.13f, 0.13f), skin);
        }
        // the mace in the right hand, the round shield on the left arm
        var grip = Joint(r, "mace", r["rf"], new Vector3(0, -0.68f, 0)); Rod(grip, new Vector3(0, 0, 0.25f), 1.8f, 0.07f, 0.07f, wood, new Vector3(90, 0, 0));
        var knob = new Node3D { Position = new Vector3(0, 0, -1.55f) }; grip.AddChild(knob); Ball(knob, Vector3.Zero, new Vector3(0.3f, 0.3f, 0.3f), iron);
        foreach (var t in new[] { new Vector3(0, 0, 0), new Vector3(90, 0, 0), new Vector3(-90, 0, 0), new Vector3(0, 0, 90), new Vector3(0, 0, -90), new Vector3(180, 0, 0) }) Cone(knob, Vector3.Zero, 0.48f, 0.09f, iron, t);
        var shield = Joint(r, "shield", r["lf"], new Vector3(-0.15f, -0.3f, -0.05f)); var plate = Rod(shield, Vector3.Zero, 0.08f, 0.75f, 0.75f, red, new Vector3(0, 0, 90)); Ball(shield, new Vector3(-0.08f, 0, 0), new Vector3(0.1f, 0.16f, 0.16f), gold);
        return r;
    }

    // ---- the Leshy: a tree that walks, with a beard of moss and antlers of branches ----
    private static Rig Leshy()
    {
        var r = new Rig(); r.Root.AddChild(r.Body); r.Body.Scale = Vector3.One * 1.15f;
        var bark = Mat(new Color(0.38f, 0.28f, 0.18f), Grain(1, 0.06f, 4), 2.2f); var moss = Mat(new Color(0.28f, 0.45f, 0.16f), Grain(0, 0.18f, 1), 2); var leaf = Mat(new Color(0.22f, 0.5f, 0.12f), Grain(0, 0.3f, 1), 2);
        var eye = Mat(new Color(0.8f, 1f, 0.3f), null, 1, 0.3f, 0, new Color(0.7f, 1f, 0.2f)); var root = Mat(new Color(0.3f, 0.21f, 0.13f), Grain(1, 0.08f, 4), 2);
        var hips = Joint(r, "hips", r.Body, new Vector3(0, 1.75f, 0));
        foreach (int s in new[] { -1, 1 })
        {
            var leg = Joint(r, s > 0 ? "rl" : "ll", hips, new Vector3(0.38f * s, 0, 0)); Rod(leg, Vector3.Zero, 1.0f, 0.3f, 0.24f, bark);
            var shin = Joint(r, s > 0 ? "rs" : "ls", leg, new Vector3(0, -1.0f, 0)); Rod(shin, Vector3.Zero, 0.78f, 0.23f, 0.3f, bark);
            for (int k = 0; k < 4; k++) Cone(shin, new Vector3(0, -0.72f, 0), 0.65f, 0.12f, root, new Vector3(-75, k * 90 + 20, 0));   // feet of roots
        }
        var chest = Joint(r, "chest", hips, Vector3.Zero);
        Rod(chest, new Vector3(0, 1.9f, 0), 1.95f, 0.6f, 0.42f, bark);
        foreach (var (at, sc) in new[] { (new Vector3(0.45f, 1.7f, -0.15f), 0.28f), (new Vector3(-0.5f, 1.55f, 0.1f), 0.32f), (new Vector3(0.1f, 0.9f, -0.4f), 0.22f), (new Vector3(-0.2f, 1.25f, 0.42f), 0.25f) }) Ball(chest, at, new Vector3(sc, sc * 0.7f, sc), moss);
        var head = Joint(r, "head", chest, new Vector3(0, 2.15f, -0.05f));
        Ball(head, new Vector3(0, 0.3f, 0), new Vector3(0.45f, 0.55f, 0.45f), bark);
        Cone(head, new Vector3(0, 0.12f, -0.32f), 1.25f, 0.34f, moss, new Vector3(165, 0, 0));   // the beard of moss
        foreach (int s in new[] { -1, 1 }) Ball(head, new Vector3(0.17f * s, 0.42f, -0.4f), new Vector3(0.08f, 0.06f, 0.06f), eye);
        Cone(head, new Vector3(0, 0.32f, -0.42f), 0.3f, 0.09f, bark, new Vector3(-80, 0, 0));   // the nose of a knot
        foreach (int s in new[] { -1, 1 })
        {   // antlers of branches with twigs and leaves
            var antler = new Node3D { Position = new Vector3(0.25f * s, 0.72f, 0), RotationDegrees = new Vector3(0, 0, -35 * s) }; head.AddChild(antler);
            Rod(antler, Vector3.Zero, 1.1f, 0.05f, 0.1f, bark, new Vector3(180, 0, 0));
            foreach (var (h, a) in new[] { (0.45f, 40f), (0.8f, -35f), (1.05f, 25f) }) { var twig = new Node3D { Position = new Vector3(0, h, 0), RotationDegrees = new Vector3(a * 0.4f, 0, a * s) }; antler.AddChild(twig); Rod(twig, Vector3.Zero, 0.55f, 0.02f, 0.05f, bark, new Vector3(180, 0, 0)); Ball(twig, new Vector3(0, 0.55f, 0), new Vector3(0.16f, 0.12f, 0.16f), leaf); }
        }
        foreach (int s in new[] { -1, 1 })
        {
            var arm = Joint(r, s > 0 ? "ra" : "la", chest, new Vector3(0.62f * s, 2.55f, 0)); Ball(chest, new Vector3(0.6f * s, 2.6f, 0), new Vector3(0.3f, 0.25f, 0.3f), bark);
            Rod(arm, Vector3.Zero, 1.15f, 0.2f, 0.15f, bark);
            var fore = Joint(r, s > 0 ? "rf" : "lf", arm, new Vector3(0, -1.15f, 0)); Rod(fore, Vector3.Zero, 1.1f, 0.15f, 0.1f, bark); Ball(fore, new Vector3(0.05f * s, -0.5f, 0.1f), new Vector3(0.16f, 0.12f, 0.16f), moss);
            for (int k = -1; k <= 1; k++) Cone(fore, new Vector3(0, -1.05f, 0), 0.6f, 0.06f, root, new Vector3(180 + 25 * k, 0, 15 * k * s));   // twig fingers
        }
        return r;
    }

    // ---- the poses ----
    private static readonly string[] Headings = ["N", "NE", "E", "SE", "S", "SW", "W", "NW"];
    private static float Ease(float t) => t * t * (3 - 2 * t);
    private static void Rot(Node3D n, float x, float y = 0, float z = 0) => n.RotationDegrees = new Vector3(x, y, z);
    private static void Pose(string model, Rig r, string anim, string direction, int phase, int count)
    {
        foreach (var j in r.J.Values) j.RotationDegrees = Vector3.Zero;
        r.Root.RotationDegrees = new Vector3(0, -45 * Array.IndexOf(Headings, direction), 0); r.Body.Position = Vector3.Zero; r.Body.RotationDegrees = Vector3.Zero;
        float t = count <= 1 ? 1 : (float)phase / (anim == "walk" ? count : count - 1);
        float s = Mathf.Sin(t * Mathf.Tau), c = Mathf.Cos(t * Mathf.Tau);
        switch (model, anim)
        {
            case ("bear", "walk"):
                Rot(r["fl"], 28 * s); Rot(r["br"], 26 * s); Rot(r["fr"], -28 * s); Rot(r["bl"], -26 * s);
                Rot(r["flp"], Math.Max(0, -40 * s)); Rot(r["frp"], Math.Max(0, 40 * s)); Rot(r["blp"], Math.Max(0, 30 * s)); Rot(r["brp"], Math.Max(0, -30 * s));
                r.Body.Position = new Vector3(0, 0.06f * Math.Abs(c), 0); Rot(r["head"], 6 * c, 5 * s); break;
            case ("bear", "attack"):
            {
                float up = t < 0.45f ? Ease(t / 0.45f) : t < 0.7f ? 1 - Ease((t - 0.45f) / 0.25f) : 0, slam = t is > 0.45f and < 0.85f ? Mathf.Sin((t - 0.45f) / 0.4f * Mathf.Pi) : 0;
                Rot(r["trunk"], 38 * up); Rot(r["fl"], -60 * up + 50 * slam, 0, -15 * up); Rot(r["fr"], -75 * up + 45 * slam, 0, 15 * up); Rot(r["flp"], 40 * up); Rot(r["frp"], 50 * up);
                Rot(r["bl"], 20 * up); Rot(r["br"], 20 * up); Rot(r["head"], -25 * up + 20 * slam); Rot(r["jaw"], 30 * Mathf.Max(up, slam)); break;
            }
            case ("bear", _):
            {
                float d = anim == "corpse" ? 1 : Ease(Mathf.Clamp(t * 1.15f, 0, 1));
                r.Body.RotationDegrees = new Vector3(0, 0, 88 * d); r.Body.Position = new Vector3(-0.9f * d, 0.2f * d, 0);
                Rot(r["fl"], -20 * d); Rot(r["fr"], 25 * d); Rot(r["bl"], 15 * d); Rot(r["br"], -20 * d); Rot(r["head"], 10 * d, 0, 20 * d); Rot(r["jaw"], 25 * d); break;
            }
            case ("centaur", "walk"):
                Rot(r["fl"], 26 * s); Rot(r["br"], 24 * s); Rot(r["fr"], -26 * s); Rot(r["bl"], -24 * s);
                Rot(r["flk"], Math.Max(0, 50 * c)); Rot(r["frk"], Math.Max(0, -50 * c)); Rot(r["blk"], Math.Max(0, -35 * c)); Rot(r["brk"], Math.Max(0, 35 * c));
                r.Body.Position = new Vector3(0, 0.07f * Math.Abs(s), 0); Rot(r["waist"], 3 * s, 4 * s); Rot(r["ra"], -15 + 10 * s, 0, 12); Rot(r["rf"], -45); Rot(r["la"], -20, 0, -15); Rot(r["lf"], -70); Rot(r["tail"], 0, 0, 12 * s); break;
            case ("centaur", "attack"):
            {
                float raise = t < 0.5f ? Ease(t / 0.5f) : 1 - Ease(Mathf.Clamp((t - 0.5f) / 0.25f, 0, 1)), strike = t is > 0.5f and < 0.95f ? Mathf.Sin((t - 0.5f) / 0.45f * Mathf.Pi) : 0;
                Rot(r["trunk"], 8 * raise); Rot(r["fl"], -25 * raise); Rot(r["fr"], -35 * raise); Rot(r["waist"], -12 * raise + 22 * strike, 15 * raise - 10 * strike);
                Rot(r["ra"], -175 * raise - 60 * strike - 15, 0, 15); Rot(r["rf"], -30 * raise - 20); Rot(r["mace"], 40 * raise); Rot(r["la"], -20, 0, -20); Rot(r["lf"], -70); Rot(r["head"], -10 * raise + 10 * strike); break;
            }
            case ("centaur", _):
            {
                float d = anim == "corpse" ? 1 : Ease(Mathf.Clamp(t * 1.15f, 0, 1));
                foreach (var k in new[] { "fl", "fr", "bl", "br" }) Rot(r[k], (k[0] == 'f' ? -70 : 70) * d); foreach (var k in new[] { "flk", "frk", "blk", "brk" }) Rot(r[k], (k[0] == 'f' ? 120 : -110) * d);
                r.Body.Position = new Vector3(-0.3f * d, -0.95f * d, 0); r.Body.RotationDegrees = new Vector3(0, 0, 25 * d); Rot(r["waist"], 30 * d, 0, 45 * d); Rot(r["ra"], -40 * d, 0, 40 * d); Rot(r["la"], -30 * d, 0, -50 * d); Rot(r["head"], 25 * d); break;
            }
            case ("leshy", "walk"):
                Rot(r["ll"], 22 * s); Rot(r["rl"], -22 * s); Rot(r["ls"], Math.Max(0, -35 * s)); Rot(r["rs"], Math.Max(0, 35 * s));
                Rot(r["la"], -18 * s, 0, -8); Rot(r["ra"], 18 * s, 0, 8); Rot(r["lf"], -25); Rot(r["rf"], -25); Rot(r["chest"], 4, 0, 4 * s); Rot(r["head"], 3 * c, 6 * s); r.Body.Position = new Vector3(0, 0.06f * Math.Abs(c), 0); break;
            case ("leshy", "attack"):
            {
                float raise = t < 0.5f ? Ease(t / 0.5f) : 1 - Ease(Mathf.Clamp((t - 0.5f) / 0.3f, 0, 1)), slam = t is > 0.5f and < 0.95f ? Mathf.Sin((t - 0.5f) / 0.45f * Mathf.Pi) : 0;
                Rot(r["la"], -140 * raise - 40 * slam, 0, -18); Rot(r["ra"], -140 * raise - 40 * slam, 0, 18); Rot(r["lf"], -40 * raise - 10); Rot(r["rf"], -40 * raise - 10);
                Rot(r["chest"], -10 * raise + 28 * slam); Rot(r["head"], -12 * raise + 12 * slam); Rot(r["ll"], -8 * slam); Rot(r["rl"], 15 * slam); break;
            }
            case ("leshy", _):
            {
                float d = anim == "corpse" ? 1 : Ease(Mathf.Clamp(t * 1.15f, 0, 1));
                r.Body.RotationDegrees = new Vector3(-85 * d, 0, 0); r.Body.Position = new Vector3(0, 0.25f * d, 0.2f * d); Rot(r["la"], -60 * d, 0, -40 * d); Rot(r["ra"], -40 * d, 0, 50 * d); Rot(r["head"], 20 * d); break;
            }
        }
    }
}
