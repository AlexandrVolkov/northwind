using System.Text.Json;
using Godot;
using Northwind;

public partial class TestRunner
{
    /// <summary>The mode «transfer-replay» (docs/squad-transfer.md): the 14 ways of a troop between the maps that ran on the machine code (tools/transfer_replay.py: the records at the entry of 103EC, the chain after 10802;
    /// tools/squad_transfer_audit.py: the stores, the items, the tree), sent and received by the port.</summary>
    private void TransferReplayChecks()
    {
        using var replay = GameData.Read<JsonDocument>("res://tests/fixtures/transfer-replay.json"); using var cases = GameData.Read<JsonDocument>("res://tests/fixtures/squad-transfer.json");
        var templates = GameData.Read<TemplatesData>("res://assets/imported/templates.json"); int previous = MapAssets.Current; string file = System.IO.Path.Combine(OS.GetUserDataDir(), "transfer-replay.sav");
        Skirmish Battle(int map, int player)
        {
            MapAssets.Current = map; var scenario = GameData.Read<ScenarioData>(MapAssets.Path("scenario.json"));
            var battle = new Skirmish(GameData.Read<MapData>(MapAssets.Path("map.json")), scenario, templates, SkirmishMain.CampaignRules(scenario, player)); SkirmishMain.StartTweaks(battle); battle.ImprovedAi = false; return battle;
        }
        static void Stock(Skirmish battle, JsonElement stores, JsonElement items)
        {
            battle.SetWallet(0, new(stores[0].GetUInt32(), stores[1].GetUInt32(), stores[2].GetUInt32(), battle.FreePeople)); Array.Clear(battle.Inventory);
            for (int i = 0; i < items.GetArrayLength(); i++) battle.Inventory[i] = items[i].GetByte();
        }
        static bool Stocked(Skirmish battle, JsonElement stores, JsonElement items) => new[] { battle.Metal, battle.Wood, battle.Gold }.SequenceEqual(stores.EnumerateArray().Select(v => v.GetUInt32()))
            && battle.Inventory.Where(b => b != 0).SequenceEqual(items.EnumerateArray().Select(v => v.GetByte()));
        try
        {
            foreach (var (row, way) in replay.RootElement.EnumerateArray().Zip(cases.RootElement.GetProperty("transitions").EnumerateArray()))
            {
                string name = way.GetProperty("id").GetString()!; int player = row.GetProperty("player").GetInt32(); byte[] place = [row.GetProperty("place")[0].GetByte(), row.GetProperty("place")[1].GetByte()];
                Check(row.GetProperty("id").GetString() == name, $"The fixtures go together: {name}");
                if (System.IO.File.Exists(file)) System.IO.File.Delete(file);
                var sent = row.GetProperty("sent"); int accepted = 0; byte mark = 0;
                using (var left = Battle(way.GetProperty("src_map").GetInt32(), player))
                {
                    Stock(left, way.GetProperty("src_res_before"), way.GetProperty("src_items_before")); var tree = left.TreeOf(player); mark = tree[2] ^= 0x5a;
                    foreach (var one in sent.EnumerateArray())
                    {
                        byte[] raw = Convert.FromHexString(one.GetProperty("raw").GetString()!); var unit = left.SpawnForTest(raw[14], new(4, 4), 0); raw.CopyTo(unit.Record, 0);
                        var dos = new FileSaveDos(file); try { if (left.SendToMap(unit, one.GetProperty("place")[0].GetByte(), one.GetProperty("place")[1].GetByte(), one.GetProperty("point")[0].GetUInt32(), one.GetProperty("point")[1].GetUInt32(), dos)) accepted++; } finally { dos.Close(); }
                    }
                    { var dos = new FileSaveDos(file); try { left.WriteTree(dos); } finally { dos.Close(); } }
                    Check(accepted == way.GetProperty("send_ok").GetInt32(), $"{name}: {accepted} of {sent.GetArrayLength()} are taken into the record 0x22");
                    Check(Stocked(left, way.GetProperty("src_res_left"), way.GetProperty("src_items_left")), $"{name}: half of the stores and no items stay: {left.Resources}");
                }
                using var battle = Battle(way.GetProperty("dst_map").GetInt32(), player); battle.ArrivalSteps(5); battle.PocketArrivals = true;   // the exception of the user (25.12) is off
                Stock(battle, way.GetProperty("dst_res_before"), way.GetProperty("dst_items_before"));
                if (way.GetProperty("blocked_cells").GetInt32() is > 0 and var blocked)
                {
                    int x1 = blocked == 25 ? 4 : 18, y0 = blocked == 25 ? 38 : 28, y1 = blocked == 25 ? 42 : 52;   // block_box of the cases T08 and T09
                    for (int y = y0; y <= y1; y++) for (int x = 0; x <= x1; x++) battle.Occupancy.WriteFootprint(1, 1, 1, (uint)x * 32 + 16, (uint)y * 32 + 16, 0x00010001);
                }
                battle.SeedForTest(0, 0);
                List<SkirmishActor> came; { var dos = new FileSaveDos(file); try { came = battle.ReceiveFromMap(place[0], place[1], dos); } finally { dos.Close(); } }
                // without the reference of the route +28: the port attaches a new route at once, the original at the first step (70EF, +24 = 0)
                string Line(int tpl, int x, int y, int cmd, int phase, int exp, int flags, int hp, int squad, long target, int move, int walk, int place) => $"{tpl} ({x},{y}) {cmd:x} {phase} {exp} {flags:x} {hp} {squad} {target:x} {move} {walk} {place}";
                var have = came.OrderBy(a => a.PoolRecord).Select(a => a.Record is var r ? Line(r[14], (int)(BitConverter.ToUInt32(r, 4) >> 5), (int)(BitConverter.ToUInt32(r, 8) >> 5), r[0x14], r[0x15], r[0x16], BitConverter.ToUInt16(r, 0x17), r[0x19], r[0x1b],
                    BitConverter.ToUInt32(r, 0x1c), r[0x24], r[0x2d], a.PoolRecord) + (r.Length > 0x35 && a.Parameters[0] > 0x35 ? $" {r[0x31]} {BitConverter.ToUInt32(r, 0x32):x}" : a.Parameters[0] > 0x32 ? $" {r[0x31]} {r[0x32]}" : "") : "").ToArray();
                var want = row.GetProperty("arrivals").EnumerateArray().Select(e =>
                {
                    int V(string key) => e.GetProperty(key).GetInt32(); int size = V("size");
                    return Line(V("tpl"), V("x_cell"), V("y_cell"), V("cmd_14"), V("phase_15"), V("exp_16"), V("flags_17"), V("hp_19"), V("squad_1b"), e.GetProperty("target_1c").GetInt64(), V("move_24"), V("walk_2d"), V("pool_off"))
                        + (size > 0x35 ? $" {V("extra_31")} {e.GetProperty("extra_32_dword").GetInt64():x}" : size > 0x32 ? $" {V("extra_31")} {V("extra_32_byte")}" : "");
                }).ToArray();
                int same = have.Zip(want).TakeWhile(p => p.First == p.Second).Count();
                Check(have.SequenceEqual(want), $"{name}: {came.Count} arrive as in the original ({want.Length}), the first difference {same}: {have.ElementAtOrDefault(same)} | {want.ElementAtOrDefault(same)}");
                Check(battle.RandomIndices[..2].SequenceEqual(row.GetProperty("indices").EnumerateArray().Select(v => v.GetByte())), $"{name}: the arrival draws the random bytes of the original: {string.Join("/", battle.RandomIndices)}");
                Check(Stocked(battle, way.GetProperty("dst_res_after"), way.GetProperty("dst_items_after")), $"{name}: the stores and the items are added: {battle.Resources}");
                Check(battle.TreeOf(player)[2] == mark, $"{name}: the tree of the player goes with the leader");
                Check(came.All(a => battle.Occupancy.Cells[battle.Map.Width * battle.Map.Height + (int)(BitConverter.ToUInt32(a.Record, 8) >> 5) * battle.Map.Width + (int)(BitConverter.ToUInt32(a.Record, 4) >> 5)] == a.Id), $"{name}: everybody holds his cell");
            }
        }
        finally { MapAssets.Current = previous; if (System.IO.File.Exists(file)) System.IO.File.Delete(file); }
    }
}
