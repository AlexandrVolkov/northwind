using Northwind;
using System.Text.Json;

public partial class TestRunner
{
    private void PointerCommandsChecks()
    {
        using var doc = GameData.Read<JsonDocument>("res://tests/fixtures/pointer-commands.json");
        var root = doc.RootElement;
        var grid = new uint[3,16,16];
        var records = new List<byte[]>();
        var flags = new List<uint>();
        foreach (var o in root.GetProperty("objects").EnumerateArray())
        {
            byte[] r = new byte[64];
            r[14] = (byte)records.Count;
            r[3] = o[3].GetByte();
            r[15] = o[5].GetByte();
            flags.Add(o[4].GetUInt32());
            records.Add(r);
            grid[o[2].GetInt32(),o[0].GetInt32(),o[1].GetInt32()] = (uint)records.Count*64;
        }
        int dragIndex = 0;
        foreach (var row in root.GetProperty("drags").EnumerateArray())
        {
            var p = row[0];
            var pointer = new OriginalPointerCommands();
            var ai = new byte[OriginalAiRules.BlockSize];
            ai[0] = p[4].GetByte();
            int used = p[5].GetInt32();
            ai.AsSpan(0x17b-used,used).Fill(1);
            foreach (var r in records) r[27] = 0;
            for (int j = 0; j < 3; j++)
            {
                int off = j == 0 ? 0 : 2;
                int? hits = pointer.Drag(p[off].GetInt32()*32+17,p[off+1].GetInt32()*32+8,
                    (byte)(j == 2 ? 1 : 3),ai,records,(layer,x,y) => grid[layer,x,y],
                    pos => records[(int)(pos/64)-1], (_,kind) => flags[kind]);
                Check(pointer.Mode == row[1][j][0].GetByte() && pointer.DragState == row[1][j][1].GetByte()
                    && hits == (j == 2 ? row[2].GetInt32() : (int?)null), $"Drag {p}, event {j}");
            }
            Check(records.Select(r => r[27]).SequenceEqual(row[3].EnumerateArray().Select(e => e.GetByte())), $"Group {p}");
            var expected = row[4];
            byte group = pointer.PendingGroup;
            var selected = OriginalPointerCommands.Finish(row[2].GetInt32(), group, ai,
                records.Select((r, k) => ((uint)(k+1)*64, r)).Where(m => m.r[3] == ai[0]),
                new(0, 0, (byte)(dragIndex++ % 16), 0));
            uint address = selected.Individual == 0 ? 0 : 0x40000 + selected.Individual;
            Check(ai[OriginalAiSquads.List] == expected[0].GetByte()
                && ai[OriginalAiSquads.Ids+group] == expected[1].GetByte()
                && address == expected[2].GetUInt32() && selected.Group == expected[3].GetByte()
                && selected.WidgetCount == expected[4].GetByte() && selected.WidgetMember == expected[5].GetUInt32()
                && records.Select(r => r[27]).SequenceEqual(expected[6].EnumerateArray().Select(e => e.GetByte())),
                $"Finish selection {p}");
        }
        foreach (var row in root.GetProperty("clicks").EnumerateArray())
        {
            int bits = row[1].GetInt32();
            var result = OriginalPointerCommands.Idle(new(row[0].GetByte(), 0x123456, 0x987654, 0x40080),
                (bits & 16) != 0 ? 0x40040u : 0u, (byte)(bits & 7), (byte)((bits & 8) | 1));
            Check(result == new OriginalPointerCommands.Cursor(row[2].GetByte(), row[3].GetUInt32(),
                row[4].GetUInt32(), row[5].GetUInt32()), $"Idle {row}");
        }
        int slot = -1;
        var attack = new OriginalPointerCommands();
        foreach (var sequence in root.GetProperty("repeats").EnumerateArray())
        {
            attack.BeginAttack();
            var participant = new byte[245];
            if (slot >= 0)
            {
                participant[0x34 + slot*14] = 0x93;
                participant[0x34 + slot*14 + 9] = 1;
            }
            var unit = new byte[64];
            foreach (var row in sequence.EnumerateArray())
            {
                uint address = row[0].GetUInt32();
                bool confirmed = attack.ConfirmAttack(address, 64, row[1].GetByte(), 3, 1, 0, 0, participant, out var message);
                if (confirmed)
                    OriginalPointerCommands.CommitOrder(new(9, 0x50, 0x4e40), unit, false, default, new(address, default), default);
                Check(attack.PreviousTarget == row[2].GetUInt32() && confirmed == (row[3].GetByte() != 0)
                    && BitConverter.ToUInt32(unit, 0x1c) == row[4].GetUInt32()
                    && message == (row[5].GetArrayLength() == 0 ? (ushort?)null : row[5][0].GetUInt16())
                    && Enumerable.Range(0, 8).All(k => participant[0x34+k*14] == row[6][k].GetByte()), $"Attack {slot} {row}");
            }
            slot++;
        }
        int i = 0;
        byte[] ds = new byte[65536];
        foreach (var row in root.GetProperty("orders").EnumerateArray())
        {
            int mode = row[0].GetInt32();
            bool grouped = row[1].GetByte() != 0;
            byte x = row[2].GetByte(), y = row[3].GetByte();
            ds[0x1986] = ds[0x1992] = ds[0x199e] = ds[0x19aa] = 1;
            ds[0x198a] = 1;
            ds[0x1996] = 2;
            ds[0x19a2] = mode >= 2 ? (byte)6 : (byte)4;
            ds[0x19ae] = 8;
            var tool = OriginalPointerCommands.Choose(17, mode < 2 ? null :
                new OriginalPointerCommands.Target(mode == 4 ? 0x400u : 0u, mode == 3 ? (byte)17 : (byte)1),
                mode == 1 ? 1u : 0u, ds);
            var obj = Enumerable.Repeat((byte)(0xf0+x), 64).ToArray();
            var squad = Enumerable.Repeat((byte)0xa5, 82).ToArray();
            squad[0] = 0;
            squad[1] = 37;
            OriginalPointerCommands.CommitOrder(tool, grouped ? squad : obj, grouped, new(x, y),
                new(128, new(y, x)), new(16, 16));
            Check(tool.Slot == row[4].GetByte() && row[5].GetByte() == 1 &&
                Convert.ToHexStringLower(obj) == row[6].GetString() &&
                Convert.ToHexStringLower(squad) == row[7].GetString(), $"Order {mode} {grouped} {x}");
        }
        foreach (var row in root.GetProperty("commands").EnumerateArray())
        {
            bool Bit(int mask) => (i & mask) != 0;
            foreach (var (addr,mask,cmd) in new[] {(0x1986,32,1),(0x1992,64,2),(0x199e,128,Bit(2)?6:4),(0x19aa,256,8)})
            {
                ds[addr] = (byte)(Bit(mask) ? 1 : 0);
                ds[addr+4] = (byte)cmd;
            }
            ds[0x19c0] = 255;
            var tool = OriginalPointerCommands.Choose((byte)(Bit(1)?5:17),
                Bit(2) ? new OriginalPointerCommands.Target(Bit(4)?0x400u:0u,(byte)(Bit(8)?16:0)) : null,
                Bit(16)?1u:0u,ds);
            Check(tool.Buttons == row[0].GetByte() && tool.Slot == row[1].GetByte() &&
                tool.Handler == (row.GetArrayLength()==3 ? row[2].GetUInt32() : 0), $"Command {i++}");
        }
    }
}
