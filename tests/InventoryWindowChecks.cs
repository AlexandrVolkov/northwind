using Godot;
using Northwind;
using System;
using System.IO;
using System.Text.Json;
using System.Security.Cryptography;
using static System.Buffers.Binary.BinaryPrimitives;

public partial class TestRunner
{
    private void InventoryWindowChecks()
    {
        using var fixture = GameData.Read<JsonDocument>("res://tests/fixtures/inventory-window.json");
        var ui = new OriginalInventory();
        var rules = ui.NewRules();
        var world = new ItemTestWorld();
        foreach (var stage in fixture.RootElement.GetProperty("hashes").EnumerateObject())
        {
            using var stream = new MemoryStream();
            using var writer = new BinaryWriter(stream);
            for (int i = 0; i < 256; i++)
            {
                byte owner = (byte)(i%3);
                byte[] inventory = world.Inventories[owner];
                Array.Clear(inventory);
                switch (stage.Name)
                {
                    case "window":
                        for (int j = 0; j < 20; j++)
                            if (7*j%20 < i%21) inventory[j] = (byte)((i+j)%35+1);
                        var rows = ui.Open(inventory, writer.Write);
                        rows[3] = (byte)(i%2); rows[29] = (byte)(i%15-7);
                        OriginalInventory.Scroll(rows, (byte)(i/3%4), new uint[] {1,200,460}[i%3]);
                        writer.Write(rows);
                        break;
                    case "click":
                    case "aim":
                        bool click = stage.Name == "click";
                        byte code = click ? (byte)(i%35+1) : new byte[] {16,19,31,35}[i%4];
                        if (i%7 != 0) inventory[i%20] = code;
                        var result = OriginalInventory.Select(rules, code, owner, inventory, 0x1234, 0x40500, 0x40000);
                        if (!click)
                            result = OriginalInventory.Aim(result.Mode, code, owner, inventory,
                                new byte[] {0,1,9,16,17,25}[i/4%6], (ushort)(i%13 == 0 ? 1 : 0),
                                (uint)(i*5), (uint)(i*9), i%5 == 0 ? 0u : 0x40400u,
                                (byte)(i%11 == 0 ? 8 : 0), 0x1234, 0x40500, 0x40000, writer.Write);
                        if (result.Use is {} use)
                        {
                            writer.Write(use.Code); writer.Write(use.Owner); writer.Write(use.Slot);
                            writer.Write(use.X); writer.Write(use.Y); writer.Write(use.Reference);
                        }
                        writer.Write(result.Mode); writer.Write((byte)(result.ResetTool ? 0 : 0x77));
                        writer.Write(result.Refresh); writer.Write(result.Cursor); writer.Write(result.Hotspot);
                        break;
                    case "sight":
                        inventory[3] = 16;
                        rules.Entries[16][14] = (byte)(i%11);
                        byte[] fog = new byte[23*19];
                        Array.Fill(fog, (byte)255);
                        OriginalInventory.Apply(rules, world, new(16, owner, 3, (byte)(i%23), (byte)(i*7%19), 0x400),
                            fog, 23, 19, _ => throw new InvalidOperationException());
                        writer.Write(fog); writer.Write(inventory[3]); writer.Write(rules.Entries[16][14]);
                        break;
                    case "transfer":
                        byte[] r = new byte[64], routes = new byte[128];
                        WriteUInt32LittleEndian(r.AsSpan(4), 512); WriteUInt32LittleEndian(r.AsSpan(8), 416);
                        r[13] = (byte)(i%3); r[36] = 255; r[37] = (byte)(i/4%8*8);
                        WriteUInt32LittleEndian(r.AsSpan(40), i%7 == 0 ? uint.MaxValue : 128);
                        r[44] = (byte)(i%32); r[45] = (byte)(i%5 == 0 ? 1 : 0x12);
                        OriginalInventory.PrepareTransfer(r, new uint[] {0,8,0x40000,0x100000,0x8000,1}[i%6],
                            0x400, routes, (x,y,layer) =>
                            { writer.Write(x); writer.Write(y); writer.Write(layer); writer.Write(0u); }, writer.Write);
                        writer.Write(r); writer.Write(routes[64]);
                        break;
                    default: throw new InvalidDataException(stage.Name);
                }
            }
            Check(Convert.ToHexStringLower(SHA256.HashData(stream.ToArray())) == stage.Value.GetString(),
                $"Inventory window {stage.Name}");
        }
        InventoryWindowPassChecks();
    }
    /// <summary>tools/make_inventory_window_oracle.py: 5593 and 40 passes (poll, E559, 486D, E08B) on the machine code, replayed through OriginalInventoryWindow.</summary>
    private void InventoryWindowPassChecks()
    {
        using var fixture = GameData.Read<JsonDocument>("res://tests/fixtures/inventory-window-passes.json");
        int scenarios = fixture.RootElement.GetProperty("scenarios").GetInt32(), passes = fixture.RootElement.GetProperty("passes").GetInt32();
        var hashes = fixture.RootElement.GetProperty("hashes");
        var entries = new OriginalInventory().NewRules().Entries;
        uint[] flags40 = [0, 0x8000, 0x4, 0x10000, 0x18004, 0x20020];
        int matched = 0, uses = 0, aims = 0;
        var map = new InventoryMap();
        for (int s = 0; s < scenarios; s++)
        {
            byte owner = (byte)(2 + s % 3);
            var inventory = new byte[20];
            for (int j = 0; j < 20; j++) if ((j*3+s) % 4 != 0 && j < 4+s % 17) inventory[j] = (byte)((s*7+j*5) % 35+1);
            var window = new OriginalInventoryWindow();
            using var stream = new MemoryStream();
            using var writer = new BinaryWriter(stream);
            window.Open(owner, inventory, entries);
            void Calls() { foreach (var (a, v) in window.Log) { writer.Write(a); writer.Write(v); } }
            Calls(); writer.Flush();
            using var sha = IncrementalHash.CreateHash(HashAlgorithmName.SHA256);
            sha.AppendData(stream.ToArray());
            for (int p = 0; p < passes; p++)
            {
                stream.SetLength(0);
                ushort x = new ushort[] {440, 452, 300, 470, 445, 20}[(p/5+s) % 6], y = (ushort)((s*37+p*23) % 480);
                uint buttons = p % 7 is 2 or 3 ? 1u : p == 37 && s % 3 == 0 ? 2u : 0u;
                ushort key = (ushort)(p == 33 && s % 4 == 0 ? 1 : 0);
                (uint X, uint Y) view = ((uint)(s*3 % 32), (uint)(s*2 % 24));
                int t = s+p, cell = (int)((view.Y + Math.Max(0, y-16)/32) % InventoryMap.H * InventoryMap.W + (view.X + Math.Max(0, x-16)/32) % InventoryMap.W);
                map.Set(cell, (p+s) % 3 != 0 ? t % 3 : -1, t % 7 == 0 ? (byte)(1 << owner) : (byte)0, (uint)(t % 4), (byte)((s+p) % 4), (byte)(1 << t % 3),
                    (byte)(t % 11 == 0 ? 0 : 5), flags40[(s+p) % 6], (uint)((s*29) & 0xff));
                var use = window.Pass(owner, inventory, entries, (byte)(p % 4), buttons, x, y, view, (InventoryMap.W*32, InventoryMap.H*32), key, map);
                if (use != null) uses++;
                if (window.State is 0xc or 0xd) aims++;
                Calls();
                var ds = window.Ds; int end = (int)ReadUInt32LittleEndian(ds.AsSpan(0xdce));
                writer.Write(ds.AsSpan(0, 0x14)); writer.Write(ds.AsSpan(0xdce, 4)); writer.Write(ds.AsSpan(0x7f2, end - 0x7f2));
                writer.Write(ds.AsSpan(0x1946, 4)); writer.Write(ds.AsSpan(0x1965, 4));
                writer.Flush(); sha.AppendData(stream.ToArray());
            }
            if (Convert.ToHexStringLower(sha.GetHashAndReset()) == hashes[s].GetString()) matched++;
            else GD.PrintErr($"Inventory window scenario {s} differs from the machine code");
        }
        Check(matched == scenarios && uses > 0 && aims > 0, $"Inventory window passes: {matched}/{scenarios} scenarios like the machine code ({uses} uses, {aims} passes aiming)");
    }

    /// <summary>The map of tools/make_inventory_window_oracle.py: 64 × 48 cells, pool base 40000h, the object 40400h (army 2, template 3 at the table 48000h).</summary>
    private sealed class InventoryMap : OriginalInventoryWindow.IMap
    {
        public const int W = 64, H = 48;
        private const uint Pool = 0x40000, Obj = 0x40400, Table = 0x48000;
        private readonly byte[] _object = new byte[0x30], _template = new byte[0xab];
        private int _cell, _plane; private byte _fog; private uint _tile, _war;
        public void Set(int cell, int plane, byte fog, uint tile, byte owner, byte seen, byte health, uint flags, uint war)
        {
            _cell = cell; _plane = plane; _fog = fog; _tile = tile; _war = war;
            Array.Clear(_object); _object[0] = 2; _object[3] = owner; _object[0xe] = 3; _object[0x19] = health; _object[0x20] = seen;
            Array.Clear(_template); WriteUInt32LittleEndian(_template.AsSpan(0x40), flags);
        }
        public uint PoolBase => Pool;
        public uint ArmyTable(byte army) => army == 2 ? Table : throw new InvalidOperationException($"army {army}");
        public byte[] ObjectAt(uint pointer) => pointer == Obj ? _object : pointer == Table + 3*0xab ? _template : throw new InvalidOperationException($"object {pointer:X}");
        public uint PlaneRead(int plane, int cell) => plane == _plane && cell == _cell ? Obj - Pool : 0;
        public uint TileProperty(uint cell, int offset) => offset == 0 && cell == _cell ? _tile : 0;
        public byte Fog(int cell) => cell == _cell ? _fog : (byte)0;
        public byte Width => W;
        public byte Visible => 5;
        public uint War => _war;
        public byte Last => 7;
    }
}
