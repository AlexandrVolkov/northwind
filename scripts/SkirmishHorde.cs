using System.Buffers.Binary;
using Godot;
namespace Northwind;

/// <summary>The horde of Teymur (docs/horde.md): the camps of slot <see cref="SkirmishRules.HordeSlot"/> run the ported LE:1 11943
/// (<see cref="OriginalCamp"/>); a camp founds a «Шатер» of ARMY__01 and wakes the settlement's AI with the character 4. Off by default
/// (HordeSlot = -1): the camp initialisation draws from the random generator and would shift the other scenarios.</summary>
public sealed partial class Skirmish
{
    public const string HordeFile = "ARMY__01.DAT";
    private readonly List<byte[]> _camps = [];
    /// <summary>The camps of the scenario by their offset in the pool.</summary>
    private readonly Dictionary<int, byte[]> _campRecords = [];
    private SkirmishCampWorld? _campWorld;
    private bool Horde => Rules.HordeSlot >= 0;
    /// <summary>Army file of an AI settlement: ARMY__01 for the horde, ARMY__02 for the others.</summary>
    private string FileOf(int slot) => Founded(slot) ? ArmyFileName(_participants[slot][0]) : Horde && slot == Rules.HordeSlot ? HordeFile : "ARMY__02.DAT";
    public IReadOnlyList<byte[]> Camps => _camps;

    /// <summary>Unit rules of a template of another army. ARMY__02 names are in the rule table; for ARMY__01 the DAT decides:
    /// flag 8 of +40 is a building (no damage), 300h a worker, a ranged soldier has the range of the archer (adapter value).</summary>
    private SkirmishUnitRules SpecOf(string file, TemplateEntry template, byte[] parameters)
    {
        if (file == "ARMY__02.DAT" && Rules.Units.TryGetValue(template.Name, out var known)) return known;   // «Непобедимый» (27) is not in the table: the DAT decides
        uint flags = BinaryPrimitives.ReadUInt32LittleEndian(parameters.AsSpan(0x40));
        bool building = (flags & 8) != 0, worker = !building && (flags & 0x20300) == 0x20300;   // the workers of every army (ARMY__01 15..17, ARMY__02 8, 10, 11) carry 20300h; the riders (B00h) and the gates (778h) have only 300h
        return new SkirmishUnitRules { Health = template.InitialCondition, Damage = building || worker ? 0 : 1, Worker = worker, Range = Math.Max(48, parameters[0x72] * 32) };   // DAT[72]: the reach in cells (8B5E: cells > DAT[72] → too far)
    }

    private void InitializeHorde(ScenarioData scenario)
    {
        if (!Horde) return;
        foreach (var obj in scenario.Slots.Single(s => s.SlotIndex == Rules.HordeSlot).Objects.Where(o => o.TemplateFile == "ARMY__00.DAT" && o.TemplateName == "Лагерь"))
        {
            var record = Convert.FromHexString(obj.RawRecordHex);   // the loader 2EA0 keeps the bytes of the scenario: the side +22 and the timer +23 are the file's (AH = 0 is not run)
            if (ObjectPool.OffsetOf(obj) is >= 0 and var at) _campRecords[at] = record;   // the walk of the chain of the owner (11B03) finds the camp at its place in the pool
            AddCamp(record, ObjectPool.OffsetOf(obj));
        }
        // The wars of the horde are the scenario's own (2EF1: map 3 only). Elsewhere it starts at peace: its scouts meet the others (D895, message 3), its plan 2 picks a target and 23533/2376E send the declaration (message 5).
        _campWorld = new SkirmishCampWorld(this);
    }

    private void AddCamp(byte[] record, int place) { _camps.Add(record); Script(record, place, ScriptKind.Camp); }
    /// <summary>AH = 1 of the camp (ARMY__00.WRK 0 → 11943) at its place of the pass; a camp that came as a beacon retires in its step. <see cref="AiEnabled"/> is a switch of the tests.</summary>
    private void StepCamp(byte[] camp)
    {
        if (_campWorld == null || _aiStates == null || _aiMilitary == null || !AiEnabled || Survival) return;   // NOT the original: no camps in the survival
        _aiSlot = Rules.HordeSlot; OriginalCamp.Step(_campWorld, camp); _aiSlot = Rules.EnemySlot;
    }

    private sealed class SkirmishCampWorld(Skirmish battle) : ICampWorld
    {
        public Span<byte> Block(byte p) => battle._aiBlocks[p];
        public Span<byte> Participant(byte p) => battle._participants[p];
        public byte Random() => battle._terrainCatalog.NextRandomByte();
        public (byte Template, byte Army)? Pick(byte participant, uint mask, uint value)
        {
            if (!battle.Rules.OldAiMaps)
            {   // 22E46: one byte of 9E41 chooses among the open templates, though the horde has only one
                var g = new ActionRegs { Eax = participant, Ecx = mask, Edx = value }; battle.Ai22E46(g, _ => 0);
                return g.Zf ? null : (g.Al, g.Ah);
            }
            var found = OriginalTechRules.Buildable(battle.Ctx(participant).Templates, battle.TreeOf(participant), true, mask, value);
            return found.Count == 0 ? null : (found[0], battle.Ctx(participant).Army);
        }
        public ReadOnlySpan<byte> Template(byte army, byte template) => battle.Ctx(battle.Rules.HordeSlot).Templates[template];
        public (uint X, uint Y)? Spot(byte template, byte army, byte variant, uint x, uint y)
        {
            battle._aiSlot = battle.Rules.HordeSlot;
            return battle._aiSquadWorld!.FreeSpot(template, variant, x, y);
        }
        public byte[]? Create(byte army, byte owner, byte template, byte variant, uint x, uint y)
        {
            if (army == 0)
            {   // A758 of a beacon (a copy of the camp): the block in the chain of the owner and AH = 0 of the camp's script on it (the side from 800h, 800h; 9E41 is spent)
                var beacon = battle.PlaceLoose(owner, army, template, variant, x, y);
                if (beacon != null) OriginalObjectScripts.CampInit(beacon, battle._terrainCatalog.NextRandomByte);
                return beacon;
            }
            return battle.EnemyConstruct(template, new Vector2I((int)(x >> 5), (int)(y >> 5)), owner, !battle.Rules.OldAiMaps).Record;   // the tent has the health A758 gives (119CA writes only +14 and +1A), so it stands at once
        }
        public void Register(byte[] record) { }
        public void SetCharacter(byte participant, byte character)
        {
            OriginalAiRules.SetCharacter(battle._aiBlocks[participant], battle._participants[participant], character, battle._aiCharacters); battle.TellCharacters();
        }
        // 103EC: the beacon leaves for the place (CL, CH) of the campaign; EAX = its side (AL of 11AD9), EBX = 800h (what AH = 0 of the camp left in EBX for the point 0, 0 of A758)
        public void Beacon(byte[] record, byte cellX, byte cellY) => battle.SendLoose(record, cellX, cellY, record[0x22], 0x800);
        public (byte X, byte Y) Cursor => battle.CampaignPlace ?? (0, 0);   // [1CC7]/[1CC8]: the place of this map in the campaign
        public IEnumerable<byte[]> Objects(byte owner) => battle.ChainRecords(owner).ToList();   // 11B03: the chain of the owner from its hint
        public void Retire(byte[] record) { if (battle.RemoveLoose(record)) battle._camps.Remove(record); }   // 98DB: a beacon, or a camp that came as a beacon, leaves the chain
    }
}
