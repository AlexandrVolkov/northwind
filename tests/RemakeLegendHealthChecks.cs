using Godot;
using Northwind;
using System.Buffers.Binary;
using System.Reflection;
using System.Security.Cryptography;
using System.Text.Json;

public partial class TestRunner
{
    private sealed class DamageTrace
    {
        public int Amount;
        public DamageReceiver? Next;
        public bool Receive(Span<byte> record, int amount) { Amount = amount; return Next?.Invoke(record, amount) == true; }
    }
    private static object? HealthCall(Skirmish battle, string method, params object[] args) => typeof(Skirmish)
        .GetMethod(method, BindingFlags.Instance | BindingFlags.NonPublic)!.Invoke(battle, args);

    private void RemakeLegendHealthChecks()
    {
        int previous = MapAssets.Current;
        try
        {
            using var b = StrongBattle(1, 1); b.AiEnabled = false; b.FrameBudgetMs = b.SearchTimeLimitMs = 0;
            var cell = b.PlayerCastle.Cell + new Vector2I(6, 6);
            while (!b.CanStand(b.Hero, cell)) cell += new Vector2I(1, 0);
            var actor = b.SpawnForTest(18, cell, 1);
            Check(actor.ExtendedHealth == null && actor.MaxHealth == 10, "C167 ordinary knights keep byte health");
            b.ExtendVitalsForTest(actor, 300);
            Check(actor.Health == 300 && actor.MaxHealth == 300 && actor.Record[0x19] == 127, "A real wide counter, not 300 wrapped into a byte");
            LegendDamageOracleChecks(b, actor);
            LegendDamageWorldChecks(b, actor);
            GD.Print("C167 extended damage, aliases, vitals and image PASS");
        }
        finally { MapAssets.Current = previous; }
    }

    private void LegendDamageOracleChecks(Skirmish b, SkirmishActor actor)
    {
        using var document = GameData.Read<JsonDocument>("res://tests/fixtures/legend-damage.json");
        var root = document.RootElement; var spec = root.GetProperty("spec");
        var constants = GameData.Read<OriginalTerrainData>("res://data/original_terrain.json");
        var map = GameData.Read<MapData>("res://assets/imported/map.json");
        var properties = Convert.FromHexString(map.SegmentPropertiesHex);
        var template = Convert.FromHexString(GameData.Read<TemplatesData>("res://assets/imported/templates.json").Armies["ARMY__02.DAT"].Templates[0].RawRecordHex);
        static IEnumerable<byte> Bytes(JsonElement value) => value.EnumerateArray().Select(v => v.GetByte());
        using var output = IncrementalHash.CreateHash(HashAlgorithmName.SHA256);
        using var inputs = IncrementalHash.CreateHash(HashAlgorithmName.SHA256);
        var trace = new DamageTrace { Next = b.ExtendedReceiverForTest }; int count = 0;
        foreach (byte attack in Bytes(spec.GetProperty("attacks")))
        foreach (byte defence in Bytes(spec.GetProperty("defences")))
        foreach (byte kind in Bytes(spec.GetProperty("kinds")))
        foreach (byte hp in Bytes(spec.GetProperty("health")))
        foreach (var flag in spec.GetProperty("flags").EnumerateArray())
        foreach (byte index in Bytes(spec.GetProperty("random_indices")))
        {
            ushort flags = flag.GetUInt16(); var ordinary = CombatUnit(0, 0, hp, flags, 80, 80, 1);
            inputs.AppendData([attack, defence, kind, hp, (byte)flags, (byte)(flags >> 8), index]); inputs.AppendData(ordinary);
            template[0x44] = defence; trace.Amount = 0;
            var random = new OriginalTerrainCatalog(properties, constants) { RandomIndex = index };
            bool hit = OriginalCombatRules.Hit(ordinary, template, attack, kind, random.NextRandomByte, trace.Receive);
            int full = trace.Amount;
            output.AppendData([(byte)full, ordinary[0x19], ordinary[0x17], ordinary[0x18], random.RandomIndex, (byte)(hit ? 1 : 0)]);

            actor.Health = 300; actor.Parameters[0x44] = defence;
            BinaryPrimitives.WriteUInt16LittleEndian(actor.Record.AsSpan(0x17), flags);
            var wideRandom = new OriginalTerrainCatalog(properties, constants) { RandomIndex = index };
            trace.Amount = 0;
            bool wideHit = OriginalCombatRules.Hit(actor.Record, actor.Parameters, attack, kind, wideRandom.NextRandomByte, trace.Receive);
            Check(actor.Health == 300 - full && trace.Amount == full && hit == wideHit, "Wide BFC9 takes the complete pre-saturation native loss");
            Check(actor.Record[0x19] == Math.Min(127, actor.Health) && actor.Record[0x17] == ordinary[0x17]
                && actor.Record[0x18] == ordinary[0x18] && wideRandom.RandomIndex == random.RandomIndex,
                "Wide BFC9 keeps hit flags, RNG consumption and a positive record mirror");
            count++;
        }
        Check(count == root.GetProperty("case_count").GetInt32() && root.GetProperty("trace_address").GetString() == "BFFE", "C167 BFFE native trace coverage");
        Check(Convert.ToHexStringLower(output.GetHashAndReset()) == root.GetProperty("sha256").GetString(), "Full damage and ordinary byte output agree with actual x86");
        Check(Convert.ToHexStringLower(inputs.GetHashAndReset()) == root.GetProperty("raw_inputs_trace_sha256").GetString(), "C# repeated the exact native inputs");
        GD.Print($"C167 BFC9 {count} native cases: full damage, flags and RNG agree");
    }

    private void LegendDamageWorldChecks(Skirmish b, SkirmishActor actor)
    {
        actor.Parameters = Convert.FromHexString(actor.Template.RawRecordHex);
        actor.Record[0x17] = actor.Record[0x18] = 0; actor.Health = 300;
        b.Hero.Record[0x16] = 0;
        var at = actor.Position; uint x = (uint)at.X, y = (uint)at.Y;
        var impact = new WorkerImpact(x, y, (ushort)x, (ushort)y, 2, 0x80, actor.Record[0x0d]);
        HealthCall(b, "ResolveImpact", b.Hero, actor, impact);
        Check(actor.Health == 297 && actor.Alive, "The real melee world reaches the full counter");
        actor.Health = 300;
        HealthCall(b, "ChopHit", b.Hero, impact);
        Check(actor.Health == 297, "The real axe/cell-hit world reaches the full counter");

        byte[] Effect(byte type)
        {
            var effect = new byte[0x22]; effect[0] = type; effect[2] = (byte)b.Rules.PlayerSlot; effect[5] = actor.Record[0x0d];
            BinaryPrimitives.WriteUInt32LittleEndian(effect.AsSpan(7), x); BinaryPrimitives.WriteUInt32LittleEndian(effect.AsSpan(0xc), y);
            return effect;
        }
        actor.Health = 300; HealthCall(b, "StepArrow", Effect(7));
        Check(actor.Health == 298 && actor.Alive, "The real arrow world reaches the full counter");
        actor.Health = 300; HealthCall(b, "FlyStone", Effect(OriginalFireRules.Shot));
        Check(actor.Health == 298, "The real fire-shot world reaches the full counter");
        actor.Health = 300; HealthCall(b, "Blast", (byte)3, actor.Cell, 1);
        Check(actor.Health == 292, "The actual magic/area-hit resolver reaches the full counter");

        actor.Health = 300;
        OriginalCatapultRules.Blow(actor.Record, actor.Parameters, 255, 3, b.ExtendedReceiverForTest);
        Check(actor.Health == 47 && actor.Alive && actor.Record[0x19] == 47, "A 253-point blow loses 253, not the clipped 127");
        actor.Health = 300;
        var gate = new WideGate(actor, b.ExtendedReceiverForTest!); var gateRecord = new byte[0x40]; gateRecord[0x22] = 0x10;
        OriginalGateMotion.Raise(gateRecord, gate);
        Check(actor.Health == 290, "A closing/blocked gate reports all ten points");

        var fire = (IFireWorld)typeof(Skirmish).GetProperty("FireWorld", BindingFlags.Instance | BindingFlags.NonPublic)!.GetValue(b)!;
        var current = fire.GetType().GetField("Current")!;
        var burn = Effect(OriginalBurnRules.Small); burn[0x16] = 1; burn[0x0b] = 0x20; burn[0x1e] = 127;
        BinaryPrimitives.WriteUInt32LittleEndian(burn.AsSpan(0x18), actor.Id); current.SetValue(fire, burn);
        actor.Health = 200; OriginalBurnRules.Step(burn, fire);
        Check(actor.Health == 199, "An attached burn reduces the wide counter");
        actor.Health = 250; OriginalBurnRules.Step(burn, fire);
        Check(actor.Health == 250 && burn[0] == OriginalBurnRules.Column, "Healing above 127 still makes the original fire shrink");

        actor.Health = 200; actor.Record[0x2d] = 0;
        HealthCall(b, "TickVitals", actor);
        Check(actor.Health == 200 && actor.Record[0x19] == 127, "Byte rest healing cannot truncate a legend to its template maximum");

        using (var twin = WorldImage.Read(WorldImage.Write(b), GameData.Read<TemplatesData>("res://assets/imported/templates.json"), b.Rules)!)
        {
            Check(WorldImage.Differ(b, twin) == "", "Wide counters, record aliases and burn history survive an exact WorldImage");
            var saved = twin.Find(actor.Id)!;
            OriginalCombatRules.Hit(saved.Record, saved.Parameters, 150, 0, () => 0, twin.ExtendedReceiverForTest);
            Check(saved.Health == 52 && actor.Health == 200, "A loaded world owns its receiver and independent counter");
        }
        var legacy = SkirmishSave.Unpack(Godot.FileAccess.GetFileAsBytes("res://tests/fixtures/save-compatibility/1101-map1-500.sav"));
        using (var old = SkirmishMain.RestoreSkirmish(legacy))
            Check(old.LoadedFromImage && old.Actors.All(a => a.ExtendedHealth == null), "An actual old image keeps ordinary byte actors");

        var pit = (IUnitActionWorld)Activator.CreateInstance(typeof(Skirmish).GetNestedType("PitActionWorld", BindingFlags.NonPublic)!,
            BindingFlags.Instance | BindingFlags.Public | BindingFlags.NonPublic, null, [b], null)!;
        pit.GetType().GetMethod("SetMap")!.Invoke(pit, null); pit.Ds[0x273f] = pit.Ds[0x2740] = 1;
        var claimer = new byte[54]; claimer[0x0d] = actor.Record[0x0d];
        BinaryPrimitives.WriteUInt32LittleEndian(claimer.AsSpan(4), x); BinaryPrimitives.WriteUInt32LittleEndian(claimer.AsSpan(8), y);
        actor.Health = 300; OriginalUnitActions.FD2D1(pit, new ActionRegs { Eax = 0xdead, Ebx = 0, Cl = 1, Ch = 2 }, claimer);
        Check(!actor.Alive && actor.Health == 0 && actor.Record[0x19] == 0, "D2D1 is an explicit lethal crush, not a guessed 127-point hit");
    }

    private sealed class WideGate(SkirmishActor actor, DamageReceiver receiver) : IGateMotionWorld
    {
        public bool Damage(byte[] record, int amount) => receiver(record, amount);
        public (bool Free, bool Blocked, byte[] Blocker) Place(byte template, byte army, byte mode, uint x, uint y) => (false, true, actor.Record);
        public void Occupancy(uint reference) { }
        public bool SearchEnemy(byte mode) => false;
        public uint Reference => 0;
    }
}
