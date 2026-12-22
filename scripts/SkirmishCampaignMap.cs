using Godot;
namespace Northwind;

/// <summary>The map of the campaign over the running mission: 9D87 (Tab) and the loop 199B9..19AC2 (docs/campaign-map.md).</summary>
public sealed partial class SkirmishMain
{
    private CampaignMapWindow? _campaignMap;
    public CampaignMapWindow? CampaignMapView => _campaignMap;
    public bool CampaignMapOpen => _campaignMap?.Visible == true;
    /// <summary>9D87 returns at once while another window holds L3[0]. ADAPTER: the port asks its own windows; the codes 28h, 2Eh, 32h and 33h of the orders and the panels are not kept in it.</summary>
    private bool WindowOverMap => ManuscriptOpen || LabDialog != null || Hud.MenuOpen;

    public CampaignMapWindow ToggleCampaignMap()
    {
        if (_campaignMap == null)
        {
            var layer = new CanvasLayer { Layer = 5 }; AddChild(layer);
            _campaignMap = new CampaignMapWindow { Visible = false }; layer.AddChild(_campaignMap);
        }
        if (CampaignMapOpen) { CloseCampaignMap(); return _campaignMap; }
        if (RecordMission())   // 9D94
        {   // the table of the regions goes into the slot record 0x99 (9D99..9DCA; FEC6 when the file has none)
            var dos = new FileSaveDos(CampaignSavePath); if (!Campaign.WriteRegions(dos)) Campaign.Write(dos); dos.Close();
        }
        _drag = _pan = false; _flagDown = null;
        _campaignMap.State = Campaign; _campaignMap.Player = (byte)Battle.Rules.PlayerSlot; _campaignMap.Open();
        _campaignMap.Scale = Vector2.One * HudScale; _campaignMap.Position = ((GetViewport().GetVisibleRect().Size - CampaignMapWindow.Screen * HudScale) / 2).Floor();
        _campaignMap.Visible = true;
        return _campaignMap;
    }

    /// <summary>10CA0: the running mission is written into its region of the campaign. The original does it when the map opens and, through the autosave 9D39 → FEC6 → FAB4, whenever [1CA9] is a multiple of 1000h,
    /// also at the start of the mission; the end of the campaign (110C8) and the mages (FS:18B) read the table. ADAPTER: of the autosave only this part is made, the file is not written.</summary>
    private bool RecordMission()
    {
        if (Battle.CampaignPlace is not { } here) return false;
        Campaign.Snapshot(Battle.CampaignParticipants(), Battle.CampaignArmyStates(), here.X, here.Y, Battle.CampaignObjects); Battle.TakeFreeRegions(Campaign.Regions); return true;
    }

    /// <summary>9DE5..9DFB after the loop: 4938 ends the order and the placing, [1969] = [1C87] = 0 drop the selection.</summary>
    private void CloseCampaignMap()
    {
        _campaignMap!.Visible = false;
        PendingOrder = 0; PlacingBridge = false; _bridgeStart = null; PlacingMill = PlacingFarm = PlacingBarracks = PlacingMine = PlacingFactory = PlacingLeader = false;
        Selection.Clear(); RefreshUi(); QueueRedraw(); Hud.QueueRedraw();
    }

    /// <summary>19A6D..19A89: Tab and Escape leave the map, Space shows the free squares while it is held; the mission hears nothing else.</summary>
    private void CampaignMapInput(InputEvent e)
    {
        if (e is not InputEventKey { Echo: false } key) return;
        if (key.PhysicalKeycode == Key.Space) _campaignMap!.ShowFree = key.Pressed;
        else if (key.Pressed && key.PhysicalKeycode is Key.Escape or Key.Tab or Key.M) CloseCampaignMap();
    }
}
