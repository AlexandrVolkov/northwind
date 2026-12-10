using Godot;
using Northwind;

public partial class TestRunner
{
    /// <summary>The footprints of the walkers (ARMY__00.WRK 54A, B62, FD1; DAT[A2] of the template, 9727 at the end of a stride): an effect made on a cell of the terrain class 4 with nothing in it stays
    /// 700 updates; on any other terrain, or with an object in the cell, the script ends it at once (and frees the slot). The step sound (FS:35 → A47E) is played; ADAPTER: not drawn.</summary>
    private void FootprintChecks()
    {
        var rules = GameData.Read<SkirmishRules>("res://data/skirmish.json");
        using var battle = new Skirmish(GameData.Read<MapData>("res://assets/imported/map.json"), GameData.Read<ScenarioData>("res://assets/imported/scenario.json"),
            GameData.Read<TemplatesData>("res://assets/imported/templates.json"), rules);
        var props = Convert.FromHexString(battle.Map.SegmentPropertiesHex); var cells = battle.Map.Cells; int width = battle.Map.Width;
        int Class(int index) => props[(int)(cells[index] & 0xffff) * 8] & 7;
        int plane = battle.Occupancy.Width * battle.Occupancy.Height;
        (int X, int Y)? free4 = null, other = null;
        for (int i = 0; i < cells.Length && (free4 == null || other == null); i++)
        {
            int x = i % width, y = i / width; if (x < 2 || y < 2 || x > width - 3) continue;
            bool empty = Enumerable.Range(0, 4).All(p => p * plane + i >= battle.Occupancy.Cells.Length || battle.Occupancy.Cells[p * plane + i] == 0);
            if (!empty) continue;
            if (Class(i) == 4) free4 ??= (x, y); else if (Class(i) == 0) other ??= (x, y);
        }
        int sounds0 = battle.Sounds.Count; var creator = battle.Hero.Record; int live0 = battle.Fx.Live;
        Check(free4 != null && other != null, "The map has an empty cell of the terrain class 4 and one of another class");
        // The point of the effect is moved by (+1, +0Bh) pixels by the script of the type 10h: the point is the middle of the cell.
        bool made = battle.Fx.Create(0, 0x90 & 0x7f, 0, (uint)free4!.Value.X * 32 + 8, (uint)free4.Value.Y * 32 + 8, creator, 0);
        Check(made && battle.Fx.Live == live0 + 1, $"A footprint made on terrain of the class 4 stays in the pool ({battle.Fx.Live - live0})");
        var shown = battle.PoolEffects(0, 1, 0x10, 0x17);
        Check(shown is { Count: 1 } && shown[0][0] == 0x10 && BitConverter.ToUInt16(shown[0], 3) is >= 1 and <= 8, $"The footprint on the class 4 cell is offered for drawing with a frame of 1..8 ({shown?.Count})");
        battle.Fx.Create(0, 1, 0, (uint)other!.Value.X * 32 + 8, (uint)other.Value.Y * 32 + 8, creator, 0);
        battle.Fx.Create(0, 0x17, 0, (uint)other.Value.X * 32 + 8, (uint)other.Value.Y * 32 + 8, creator, 0);
        Check(battle.Fx.Live == live0 + 1, $"A footprint made on any other terrain ends at once and frees its slot ({battle.Fx.Live - live0})");
        battle.Fx.Update(); battle.Fx.Update();
        var stepIds = battle.Sounds.Skip(sounds0).Where(x => x.Bank == "ARMY__00.FX").Select(x => x.Id).ToList();
        GD.Print($"Step sounds: {string.Join(",", stepIds)}");
        Check(stepIds.Any(i => i is 0x0f or 0x10 or 0x11 or 0x17), $"A footprint plays a step sound of ARMY__00.FX ({string.Join(",", stepIds)})");
        for (int t = 0; t < 697; t++) battle.Fx.Update();
        Check(battle.Fx.Live == live0 + 1, "The footprint lives 700 updates");
        battle.Fx.Update();
        Check(battle.Fx.Live == live0, "The footprint is gone after 700 updates");
        battle.GrantPeople(5); battle.QueueWorker(); int most = 0;
        for (int t = 0; t < (int)(120 * 18.2); t++) { battle.Advance(1 / 18.2); most = Math.Max(most, battle.Fx.Live); }
        GD.Print($"Footprints: {battle.FootstepCalls} strides made footprints in 120 s, at most {most} effects alive");
        Check(battle.FootstepCalls > 0 && most < 200, $"Walkers end strides with footprints ({battle.FootstepCalls} in 120 s, at most {most} alive)");
    }
}
