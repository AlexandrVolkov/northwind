using Northwind;
using System.Text.Json;

public partial class TestRunner
{
    private void PointerCommandsChecks()
    {
        MinimapPointerChecks();
        MinimapMoveChecks();
        MinimapTargetChecks();
        MinimapSequenceChecks();
        MapToolDispatchChecks();
        ViewportSelectionChecks();
        LeaderFocusChecks();
        RepeatedSelectionChecks();
        DirectSquadOrderChecks();
        PointOrderChecks();
        ObjectOrderChecks();
        AttackOrderChecks();
        AttackDiplomacyChecks();
        ItemOrderChecks();
        using var doc = GameData.Read<JsonDocument>("res://tests/fixtures/pointer-commands.json");
        var root = doc.RootElement;
        foreach (int size in new[] { 0, 1, 2, 17, 50 })
        foreach (byte number in new byte[] { 0, 1, 2, 17, 49, 50, 255 })
        {
            byte[] participant = Enumerable.Repeat((byte)0xa5, 0x1a35).ToArray();
            participant[0x9df] = (byte)size;
            for (int index = 0; index < size; index++) participant[0x9e1+index*82] = (byte)(index+1);
            var expected = (byte[])participant.Clone();
            byte x = (byte)(number ^ 85), y = (byte)(size+9);
            bool found = number != 0 && number <= size;
            if (found)
            {
                int at = 0x9e0+(number-1)*82;
                expected[at+2] = 1;
                expected[at+4] = 128;
                expected[at+5] = 0;
                expected[at+13] = x;
                expected[at+14] = y;
            }
            bool applied = OriginalPointerCommands.TryCommitSquadOrder(new(9, 0x48, 0x4d50),
                participant, number, new(x, y), default, default);
            Check(applied == found && participant.SequenceEqual(expected), $"Squad move {number} of {size}");
        }
        byte[] map = new byte[0x51000];
        void Put(int p, int value) => System.Buffers.Binary.BinaryPrimitives.WriteInt32LittleEndian(map.AsSpan(p), value);
        Put(0x18de, 16);
        Put(0x18e6, 512);
        Put(0x18ea, 512);
        Put(0x18da, 0x32000);
        Put(0x18ee, 0x33000);
        Put(0x18fe, 0x34000);
        Put(0x1906, 2);
        Put(0x190a, 1);
        Put(0x190e, 64);
        Put(0x1912, 32);
        Put(0x1965, 0xf000f);
        Put(0x6aa, 0x40000);
        Put(0x6ce, 0x50000);
        map[0x1971] = 3;
        map[0x1ca8] = 1;
        map[0x98c] = 4;
        int sample = 0;
        foreach (var row in root.GetProperty("samples").EnumerateArray())
        {
            ushort x = row[0].GetUInt16(), y = row[1].GetUInt16();
            map[0] = row[2].GetByte();
            Put(0x193a, row[3].GetByte());
            int cell = Math.Max(0,x-16)/32+2 + (Math.Max(0,y-16)/32+1)*16;
            for (int layer = 0; layer < 3; layer++)
            {
                int plane = 0x30000 + 1024*layer;
                Put(0x18ce+4*layer, plane);
                Put(plane+cell*4, (sample*37/13 & (1<<layer)) != 0 ? 64*(layer+1) : 0);
                int obj = 0x40040 + 64*layer;
                map[obj+3] = (byte)(layer+1);
                map[obj+14] = (byte)layer;
                map[obj+25] = (byte)(sample%5 == 0 ? 0 : 1);
                map[obj+32] = 1;
                Put(0x50040+171*layer, new[] {0,4,0x8000,0x10000}[sample/7%4]);
            }
            map[0x32000+cell] = (byte)(sample%7 == 0 ? 1 : 0);
            map[0x34000] = (byte)(sample%11 == 0 ? 1 : 0);
            var e = OriginalPointerCommands.Poll(map, row[4].GetByte(), x, y);
            Check(e.X == row[5].GetUInt32() && e.Y == row[6].GetUInt32() &&
                e.CursorX == row[7].GetUInt32() && e.CursorY == row[8].GetUInt32() &&
                e.Buttons == row[9].GetByte() && e.Address == row[10].GetUInt32() &&
                (e.Object?.Kind ?? 0) == row[11].GetByte(), $"Map input {sample++}");
        }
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
            if (grouped)
            {
                var participant = new byte[0x1a35];
                participant[0x9df] = 1;
                squad.CopyTo(participant, 0x9e0);
                Check(OriginalPointerCommands.TryCommitSquadOrder(tool, participant, 37, new(x, y),
                    new(128, new(y, x)), new(16, 16)), $"Find squad for order {mode}");
                participant.AsSpan(0x9e0, 82).CopyTo(squad);
            }
            else OriginalPointerCommands.CommitOrder(tool, obj, false, new(x, y),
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
