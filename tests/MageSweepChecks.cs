using Northwind;

public partial class TestRunner
{
    /// <summary>FS:16F = 11C73 of the hermits in the skirmish: 1E53A gives the block of every participant (the mages' slot 6 too) its territory +63..+66 round its first object; the sweep hands
    /// the participant's objects (here the red settlement's) with DAT[40] bit 8 in that rectangle (D7B1) to the last participant, and nothing outside it.</summary>
    private void MageSweepChecks()
    {
        var rules = GameData.Read<SkirmishRules>("res://data/skirmish.json"); rules.Fauna = true;
        using var battle = new Skirmish(GameData.Read<MapData>("res://assets/imported/map.json"), GameData.Read<ScenarioData>("res://assets/imported/scenario.json"),
            GameData.Read<TemplatesData>("res://assets/imported/templates.json"), rules);
        var rufin = battle.SceneryObjects.First(Skirmish.IsMage); byte player = battle.Actors.First(a => a.Team == 1 && a.Structure).Record[3], last = (byte)(battle.ParticipantCount - 1);
        var block = battle.AiBlockRaw(rufin.Record[3]);
        Check(block[0x65] > block[0x63] && block[0x66] > block[0x64], $"1E53A gives the mages' participant {rufin.Record[3]} a territory ({block[0x63]},{block[0x64]})..({block[0x65]},{block[0x66]})");
        var buildings = battle.Actors.Where(a => a.Alive && a.Record[3] == player && a.Structure && (System.Buffers.Binary.BinaryPrimitives.ReadUInt32LittleEndian(a.Parameters.AsSpan(0x40)) & 8) != 0).ToList();
        var inside = buildings.First(); var outside = buildings.FirstOrDefault(b => Math.Max(Math.Abs(b.Cell.X - inside.Cell.X), Math.Abs(b.Cell.Y - inside.Cell.Y)) > 6);
        Check(outside != null, "Two buildings of the red settlement stand apart");
        block[0x63] = (byte)(inside.Cell.X - 2); block[0x64] = (byte)(inside.Cell.Y - 2); block[0x65] = (byte)(inside.Cell.X + 2); block[0x66] = (byte)(inside.Cell.Y + 2);
        battle.MageSweep(rufin, player);
        Check(inside.Record[3] == last && outside!.Record[3] == player, $"The sweep hands the red settlement's building in the territory to the last participant {last}, the one outside stays ({inside.Record[3]}, {outside?.Record[3]})");
    }
}
