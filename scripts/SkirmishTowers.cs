using System.Buffers.Binary;
using Godot;
namespace Northwind;

/// <summary>Towers: the script's FS:9D runs the ported attack <see cref="OriginalTowerFire"/>; the enemy search is the unit search D895 (ported) in
/// «struck» mode, the arrow is the effect type 2 of the archers' arrows (WRK 593) launched from the muzzle point.</summary>
public sealed partial class Skirmish
{
    /// <summary>FS:9D = CA7C (<see cref="OriginalTowerFire.Step"/>) from the state 0 handler of the tower's script (ARMY__01 6D4 → k 4, ARMY__02 CB9 → k 14).</summary>
    internal void TowerFire(SkirmishActor tower) { if (LateRepair && tower.Repairing && tower.TowerKind != TowerKind.Scout || StepTowerKind(tower)) return; LookWhenLoaded(tower, tower.Parameters[0x75]); OriginalTowerFire.Step(new SkirmishTowerWorld(this, tower, tower.Parameters), tower.Record, tower.Parameters); }

    private sealed class SkirmishTowerWorld(Skirmish battle, SkirmishActor tower, byte[] template) : ITowerWorld
    {
        public byte[]? FindEnemy(byte[] record)
        {
            var found = OriginalTargetRules.FindEnemy(tower.Id, tower.Record, template, true, new SearchWorld(battle, tower.Record[3]));
            return battle.Find(found.Target)?.Record;
        }
        public void Effect(byte type, byte layer, byte army, uint x, uint y, byte[] record, uint targetX, uint targetY)
        {
            if (x >= battle.Map.Width * 32 || y >= battle.Map.Height * 32) return;   // 9727 rejects points outside the map
            using var source = battle.LegendDamageFrom(tower.Id); // C167
            battle._striker = tower.Id; Launch(type, layer, x, y, targetX, targetY); battle._striker = 0;
        }
        private void Launch(byte type, byte layer, uint x, uint y, uint targetX, uint targetY)
        {
            if (tower.TowerKind != TowerKind.Plain) { battle.TowerShot(tower, (byte)(type & 0x7f), layer, x, y, targetX, targetY); return; }
            if ((type & 0x7f) != 2) return;   // only the arrow is ported
            var arrow = ShotRecord(tower); arrow[0] = 2; arrow[1] = 0; arrow[5] = layer;
            BinaryPrimitives.WriteUInt32LittleEndian(arrow.AsSpan(7), x); BinaryPrimitives.WriteUInt32LittleEndian(arrow.AsSpan(0xc), y);
            battle.EffectSound(arrow, OriginalArrowRules.Create(arrow, SteadyTower(tower, tower.Record, 8), targetX, targetY, (uint)(battle.Map.Width * 32), (uint)(battle.Map.Height * 32),
                battle._terrainCatalog.NextRandomByte, battle._terrainCatalog.NextSecondaryByte));
            battle.Shot(arrow); battle.Stones.Add(arrow);
        }
    }
}
