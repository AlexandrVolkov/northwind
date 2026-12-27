using System;
using Godot;
using Northwind;

public partial class TestRunner
{
    /// <summary>Frames of each atlas page sit in consecutive 128-px cells in the order of the list (a page built from a list that mixed pages once shifted every frame).</summary>
    private void AtlasChecks()
    {
        var data = GameData.Read<BattleFramesData>("res://assets/imported/battle_frames.json");
        foreach (int page in new[] { 0, 1 })
        {
            var frames = data.Frames.Where(f => f.Page == page && Math.Max(f.Width, f.Height) <= 128).ToList(); var large = data.Frames.Where(f => f.Page == page && Math.Max(f.Width, f.Height) > 128).ToList();
            bool ordered = frames.Select((f, i) => f.X == i % 32 * 128 && f.Y == i / 32 * 128).All(ok => ok);
            Check(frames.Count > 0 && ordered, $"Atlas page {page}: {frames.Count} frames in consecutive cells");
            Check(large.All(f => f.Y >= (frames.Count + 31) / 32 * 128 && f.X + f.Width <= 4096), $"Atlas page {page}: {large.Count} large frames below the cells");   // the dragon and its fire (that none lies on another: tests/test_skirmish_frames.py)
            var image = Image.LoadFromFile(ProjectSettings.GlobalizePath(page == 0 ? "res://assets/imported/battle_frames.png" : "res://assets/imported/battle_frames_horde.png"));
            Check(image != null && image.GetHeight() >= (frames.Count + 31) / 32 * 128 && large.All(f => f.Y + f.Height <= image.GetHeight()), $"Atlas page {page} image holds its cells");
        }
        var page0Dust = Image.LoadFromFile(ProjectSettings.GlobalizePath("res://assets/imported/battle_frames.png"));
        var dust = data.Frames.Where(f => f.TemplateFile == "ARMY__02.EFF" && f.TemplateIndex == 0x1a).ToList();
        var dustFirst = dust.FirstOrDefault(f => f.Frame == 0x608);
        int dustOpaque = 0; if (dustFirst != null) for (int y = 0; y < dustFirst.Height; y += 2) for (int x = 0; x < dustFirst.Width; x += 2) if (page0Dust.GetPixel(dustFirst.X + x, dustFirst.Y + y).A > 0) dustOpaque++;
        Check(dust.Count == 64 && dustFirst is { Width: 62, Height: 62 } && dustOpaque > 0, $"The dust of the dropped cargo (ARMY__02 effect 1Ah): {dust.Count} frames of 62x62 with pixels ({dustOpaque})");
        var gateDust = data.Frames.FirstOrDefault(f => f.TemplateFile == "ARMY__02.EFF" && f.TemplateIndex == 7 && f.Frame == 0x663);
        int gateOpaque = 0; if (gateDust != null) for (int y = 0; y < gateDust.Height; y++) for (int x = 0; x < gateDust.Width; x++) if (page0Dust.GetPixel(gateDust.X + x, gateDust.Y + y).A > 0) gateOpaque++;
        Check(gateDust is { Width: 7, Height: 70 } && gateOpaque > 0, $"The dust of a finished gate (ARMY__02 effect 7, frame 663h): 7x70 with pixels ({gateOpaque})");
        // C55: the flags of finished buildings (49x49, 80 frames = 8 winds x 10 phases) and their sparks (32x32, 10 frames), in the owner's colours (mode 6 of the type table: 1D53F recolours them)
        foreach (var (file, kind, first, count, size) in new[] { ("ARMY__02.EFF", 0x1c, 0x81a, 80, 49), ("ARMY__02.EFF", 0x1d, 0x86a, 10, 32), ("ARMY__01.EFF", 0x1d, 0x89b, 80, 49), ("ARMY__01.EFF", 0x1e, 0x8eb, 10, 32) })
        {
            var flags = data.Frames.Where(f => f.TemplateFile == file && f.TemplateIndex == kind && f.Frame >= first && f.Frame < first + count).ToList();
            var page = Image.LoadFromFile(ProjectSettings.GlobalizePath(file == "ARMY__01.EFF" ? "res://assets/imported/battle_frames_horde.png" : "res://assets/imported/battle_frames.png"));
            int flagOpaque = 0; foreach (var f in flags) for (int y = 0; y < f.Height; y++) for (int x = 0; x < f.Width; x++) if (page.GetPixel(f.X + x, f.Y + y).A > 0) flagOpaque++;
            Check(flags.Count == count && flags.All(f => f.Width == size && f.Height == size && f.Page == (file == "ARMY__01.EFF" ? 1 : 0) && f.TeamSlot >= 0) && flagOpaque > count * 20,
                $"The flag frames of finished buildings ({file} {kind:X}h, {first:X}h..{first + count - 1:X}h): {flags.Count} of {size}² in owner colours with pixels ({flagOpaque})");
        }
        foreach (var (kind, first) in new[] { (1, 9), (0x10, 1), (0x17, 0x11) })
        {
            var prints = data.Frames.Where(f => f.TemplateFile == "ARMY__00.EFF" && f.TemplateIndex == kind && f.Frame >= first && f.Frame < first + 8).ToList();
            int printOpaque = 0; foreach (var f in prints) for (int y = 0; y < f.Height; y++) for (int x = 0; x < f.Width; x++) if (page0Dust.GetPixel(f.X + x, f.Y + y).A > 0) printOpaque++;
            Check(prints.Count == 8 && prints.All(f => f.Width == (kind == 0x17 ? 62 : 32) && f.Height == f.Width) && printOpaque > 0, $"The footprint frames (ARMY__00 effect {kind:X}h, {first:X}h..{first + 7:X}h): {prints.Count} of {(kind == 0x17 ? 62 : 32)}² with pixels ({printOpaque})");
        }
        var castle = data.Frames.First(f => f.TemplateFile == "ARMY__02.DAT" && f.TemplateIndex == 2);
        var page0 = Image.LoadFromFile(ProjectSettings.GlobalizePath("res://assets/imported/battle_frames.png"));
        int opaque = 0; for (int y = 0; y < castle.Height; y += 4) for (int x = 0; x < castle.Width; x += 4) if (page0.GetPixel(castle.X + x, castle.Y + y).A > 0) opaque++;
        Check(castle.Width > 100 && opaque > 200, $"The castle frame is a large opaque sprite ({castle.Width}x{castle.Height}, {opaque} samples)");
    }
}
