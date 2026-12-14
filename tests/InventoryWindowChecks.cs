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
    }
}
