using Godot;
using Northwind;
using System.Buffers.Binary;

public partial class TestRunner
{
    /// <summary>G30 (docs/dead-target-swing-audit.md): the swing 93AD reads X, Y and +0D of the target +1C even when the target is dead, as the
    /// original reads the 64 bytes 98DB leaves in the pool; the port used to put a record of zeros there and swung at (0, 0) on layer 0.</summary>
    private void DeadTargetSwingChecks()
    {
        var rules = GameData.Read<SkirmishRules>("res://data/skirmish.json");
        using var battle = new Skirmish(GameData.Read<MapData>("res://assets/imported/map.json"), GameData.Read<ScenarioData>("res://assets/imported/scenario.json"),
            GameData.Read<TemplatesData>("res://assets/imported/templates.json"), rules);
        var at = battle.PlayerCastle.Cell + new Vector2I(6, 6);
        var attacker = battle.SpawnForTest(11, at, 0);
        var victim = battle.SpawnForTest(11, at + new Vector2I(1, 0), 1);
        using var doc = GameData.Read<System.Text.Json.JsonDocument>("res://tests/fixtures/dead-target-swing-oracle.json");
        foreach (var c in doc.RootElement.GetProperty("cases").EnumerateArray())
        {
            if (c.GetProperty("reuse_mode").GetString() == "same_owner_reuse") continue;   // the port does not reuse references (Skirmish.RecordOf)
            var slot = c.GetProperty("pool_slot_before_swing"); var want = c.GetProperty("x86_93df_result");
            BinaryPrimitives.WriteUInt32LittleEndian(victim.Record.AsSpan(4), slot.GetProperty("x_04").GetUInt32());
            BinaryPrimitives.WriteUInt32LittleEndian(victim.Record.AsSpan(8), slot.GetProperty("y_08").GetUInt32());
            victim.Record[0x0d] = (byte)slot.GetProperty("layer_0d").GetInt32(); victim.Record[0x19] = (byte)slot.GetProperty("hp_19").GetInt32();
            BinaryPrimitives.WriteUInt32LittleEndian(attacker.Record.AsSpan(0x1c), victim.Id);
            attacker.Record[0x22] = 0xff; attacker.Record[0x2d] = 0x30; attacker.Record[0x28] = attacker.Record[0x29] = attacker.Record[0x2a] = attacker.Record[0x2b] = attacker.Record[0x27] = 0;
            battle.SwingStep(attacker, null);
            int x = BinaryPrimitives.ReadUInt16LittleEndian(attacker.Record.AsSpan(0x28)), y = BinaryPrimitives.ReadUInt16LittleEndian(attacker.Record.AsSpan(0x2a));
            Check(!victim.Alive && (attacker.Record[0x2d] & 15) == 3 && x == want.GetProperty("plus_28_u16").GetInt32() && y == want.GetProperty("plus_2a_u16").GetInt32() && attacker.Record[0x27] == want.GetProperty("plus_27_layer").GetInt32(),
                $"93AD swings at the dead target's last place ({c.GetProperty("id").GetString()}: +28 {x}, +2A {y}, +27 {attacker.Record[0x27]}, state {attacker.Record[0x2d] & 15})");
        }
    }
}
