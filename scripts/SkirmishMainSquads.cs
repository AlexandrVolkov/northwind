using System.Buffers.Binary;
using Godot;
namespace Northwind;

/// <summary>The selection of squads on the screen (docs/player-squads.md): the box, the flags over the squads (the widget 2BE with its callback 65DF) and the squad selected now ([1C87] with [1C89] = 1).</summary>
public sealed partial class SkirmishMain
{
    /// <summary>4BF4: at most 0Fh flags.</summary>
    public const int FlagLimit = 15;
    private static readonly byte[] FlagWidget = Convert.FromHexString("052D00000000000000000000DF65000008083131FFF10000000000000000");   // LE:3 2BE (NORWIND.EXE), 1Eh bytes
    /// <summary>The places of the selected objects in the pool at the last frame, and their world.</summary>
    private readonly Dictionary<uint, int> _selectedPlaces = []; private Skirmish? _placesOf;
    /// <summary>[1969] points to the record of the one selected object and stays on the old one when D1BA moves the object: the panel (57E3: +19 = 0) and the frame leave it at once (docs/handover-pass.md). A group is the mark +1B in the
    /// chain of the player: the copy in another chain is out of it, one that stays the player's is not.</summary>
    internal static void DropMoved(HashSet<uint> selection, Dictionary<uint, int> places, Skirmish battle)
    {
        bool single = selection.Count == 1;
        selection.RemoveWhere(id => battle.Find(id) is { PoolRecord: >= 0 } a && places.TryGetValue(id, out int place) && place >= 0 && place != a.PoolRecord && (single || a.Team != 0));
        places.Clear(); foreach (uint id in selection) if (battle.Find(id) is { } a) places[id] = a.PoolRecord;
    }
    private byte _squad; private readonly HashSet<uint> _squadUnits = [];
    private InterfaceFadedAtlas? _flagAtlas; private byte[]? _flagDown; private Texture2D? _flagTexture;
    /// <summary>The flags in the order of the widget queue (a new one stands first, DF7E with AL = 0). +2 the squad, +4/+8 the place on the map (65DF with a view at 0, 0), +3 the mouse (1 over it, 3 pressed, 9 released), +10 the table of FADE_COL.TAB, +15 the frame of WORK.SPR, +18 the bearer, +1C the phase, +1D the owner.</summary>
    public List<byte[]> SquadFlags { get; } = [];
    /// <summary>[1C87] while a squad is selected ([1C89] = 1); 0 when the selection is something else.</summary>
    public byte SelectedSquad => _squad != 0 && Selection.Count > 0 && Selection.SetEquals(_squadUnits) ? _squad : (byte)0;

    /// <summary>6ACD: the squad becomes the selection.</summary>
    public void SelectSquad(byte id)
    {
        _squad = id; _squadUnits.Clear(); _squadUnits.UnionWith(Battle.SquadMembers(id).Select(a => a.Id));
        Selection.Clear(); Selection.UnionWith(_squadUnits); if (Selection.Count < 2) _squad = 0;   // 57AA..57C7: one member is selected as a single object
        RefreshUi();
    }
    public void SelectOne(uint id) { _squad = 0; Selection.Clear(); Selection.Add(id); RefreshUi(); }   // 6A73: the flag of the old squad stays
    /// <summary>4B79..4C45 after the box: nothing found keeps the old selection.</summary>
    private void Take(Skirmish.Picked picked)
    {
        if (picked.Individual != 0) { SelectOne(picked.Individual); InterfaceSound(SelectSound); return; }   // 4BA1
        if (picked.Squad == 0) return;
        bool raised = RaiseFlag(picked.Squad); SelectSquad(picked.Squad);
        if (raised) InterfaceSound(SquadSound);   // 4BF4..4C40: with fifteen flags the squad is selected without a flag and without the sound
    }
    private bool RaiseFlag(byte squad)
    {
        if (SquadFlags.Count >= FlagLimit || Battle.SquadMembers(squad) is not [var bearer, ..]) return false;
        var flag = (byte[])FlagWidget.Clone(); flag[2] = squad; flag[0x1d] = (byte)Battle.Rules.PlayerSlot;
        BinaryPrimitives.WriteUInt32LittleEndian(flag.AsSpan(0x18), bearer.Id); SquadFlags.Insert(0, flag); FollowFlag(flag); return true;
    }
    /// <summary>The box between two points of the map (pixels).</summary>
    public void SelectBox(Vector2 from, Vector2 to) => Take(Battle.SelectBox(CellAt(from), CellAt(to)));
    private static Vector2I CellAt(Vector2 point) => new((int)MathF.Floor(point.X / 32), (int)MathF.Floor(point.Y / 32));
    /// <summary>ADAPTER: Shift of the port adds to the selection (or takes away the one clicked); the result is a squad of its own.</summary>
    private void SelectAlso(IEnumerable<uint> ids, bool toggle)
    {
        var units = Selection.Where(id => Battle.Find(id) is { Team: 0, Alive: true, Structure: false }).ToHashSet();
        foreach (uint id in ids) if (!units.Add(id) && toggle) units.Remove(id);
        if (units.Count == 1) { SelectOne(units.Single()); InterfaceSound(SelectSound); } else if (units.Count > 1) Take(Battle.FormSquad(units));
    }
    /// <summary>The squad of a new battle: nothing is selected; ADAPTER: after a load the flags are raised again over the squads the journal has restored (the original keeps the widgets out of the save).</summary>
    private void ResetSquads()
    {
        _squad = 0; _squadUnits.Clear(); SquadFlags.Clear();
        foreach (byte id in Battle.PlayerSquads()) RaiseFlag(id);
    }
    /// <summary>The callbacks of the flags and the check 5787 of the panel, once per timer tick like the other widgets (E559).</summary>
    private void SquadPass()
    {
        bool live = DisplayServer.GetName() != "headless"; var mouse = live ? GetViewport().GetMousePosition() : Vector2.Zero; bool over = live && MapScreenRect.HasPoint(mouse);
        var point = over ? WorldAt(mouse) : Vector2.Zero; byte pressed = live && Input.IsMouseButtonPressed(MouseButton.Left) ? (byte)2 : (byte)0; _flagCursor = false;
        foreach (var flag in SquadFlags.ToArray())
        {
            // E08B: +3 of every widget is the state of the buttons and the bit 1 when the pointer is over it.
            flag[3] = (byte)(pressed | (over && FlagRect(flag).HasPoint(point) ? 1 : 0)); _flagCursor |= (flag[3] & 1) != 0 && PendingOrder == 0; FollowFlag(flag);
        }
        if (SelectedSquad == 0) return;
        var now = Battle.SquadMembers(_squad); if (now.Count != _squadUnits.Count || now.Any(a => !_squadUnits.Contains(a.Id))) SelectSquad(_squad);
    }
    private void FollowFlag(byte[] flag) => OriginalUnitActions.F65DF(new FlagWorld(this, flag), new ActionRegs(), flag);
    private bool _flagCursor;   // E5AB over a widget: [1946] = A5009Ch
    public static Rect2 FlagRect(byte[] flag) => new(BinaryPrimitives.ReadInt32LittleEndian(flag.AsSpan(4)), BinaryPrimitives.ReadInt32LittleEndian(flag.AsSpan(8)), flag[0x12], flag[0x13]);
    /// <summary>The button goes down over a flag: the press belongs to the flag, no box begins.</summary>
    private bool PressFlag(Vector2 point) => (_flagDown = SquadFlags.LastOrDefault(f => FlagRect(f).HasPoint(point))) != null;
    /// <summary>The release over the flags (+3 = 9 in E5AB; a point of the map): every flag under the pointer answers in the order of the queue, so the last one, drawn on top, wins.</summary>
    public bool ClickFlag(Vector2 point)
    {
        bool hit = false;
        foreach (var flag in SquadFlags.ToArray()) if (FlagRect(flag).HasPoint(point)) { flag[3] = 9; FollowFlag(flag); flag[3] = 0; hit = true; }
        return hit;
    }
    private void DrawSquadFlags()
    {
        if (_flagTexture == null) { _flagAtlas = InterfaceData.Load().SquadFlags; _flagTexture = GD.Load<Texture2D>(InterfaceData.Root + _flagAtlas.Atlas); }
        foreach (var flag in SquadFlags)
            _overFog.DrawTextureRectRegion(_flagTexture, FlagRect(flag), _flagAtlas!.Region(BinaryPrimitives.ReadUInt16LittleEndian(flag.AsSpan(0x15)) - _flagAtlas.Sprites[0], flag[0x10])!.Value);
    }

    private sealed class FlagWorld(SkirmishMain game, byte[] flag) : StubActionWorld("65DF")
    {
        private readonly byte[] _ds = Data(game);
        private static byte[] Data(SkirmishMain game)
        {
            var ds = new byte[0x2000]; ds[0x19e7] = game._clock[0x19e7]; ds[0x1c96] = game.Battle.Wind.Direction; ds[0x1972] = (byte)game.Battle.Rules.PlayerSlot; ds[0x4c] = (byte)game.SquadFlags.Count;
            return ds;
        }
        public override uint PoolBase => 0;
        public override byte[] Ds => _ds;
        public override byte[] L3 { get; } = new byte[0x20];   // [2] = 0: no tool is armed (an armed one takes the click before the flags)
        public override byte[] ObjectAt(uint pointer)
        {
            if (game.Battle.Find(pointer) is { } bearer) return bearer.Record;
            var gone = new byte[0x40];   // the bearer has left the map: a dead one at the last place of the flag
            BinaryPrimitives.WriteInt32LittleEndian(gone.AsSpan(4), BinaryPrimitives.ReadInt32LittleEndian(flag.AsSpan(4)) + 0x17); BinaryPrimitives.WriteInt32LittleEndian(gone.AsSpan(8), BinaryPrimitives.ReadInt32LittleEndian(flag.AsSpan(8)) + 0x3c);
            return gone;
        }
        public override void Call(uint address, ActionRegs g)
        {
            switch (address)
            {
                case 0xe5f6: break;   // the mode word of the widget under the pointer
                case 0xe5ab: OriginalUnitActions.FE5AB(this, g, flag); break;
                case 0x6acd: game.SelectSquad(_ds[0x1c87]); break;
                case 0xba60:   // the living member nearest to the place of the fallen bearer
                    var (count, next) = OriginalAiSquadStates.NearestMember(game.Battle.SquadMembers(g.Bl).Select(a => a.Record), g.Bl, g.Ecx, g.Edx); g.Eax = (uint)count;
                    if (next != null) g.Edi = game.Battle.ActorOfRecord(next)!.Id;
                    break;
                case 0xdfe5: game.SquadFlags.Remove(flag); break;
                default: base.Call(address, g); break;
            }
        }
    }
}
