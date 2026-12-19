using System.Buffers.Binary;
using System.Security.Cryptography;
using System.Text.Json;
using Northwind;

public partial class TestRunner
{
    private void AttackOrderChecks()
    {
        ReplayAttackOrder(false);
        ReplayAttackOrder(true);
    }

    private void ReplayAttackOrder(bool context)
    {
        using var fixture = GameData.Read<JsonDocument>(context
            ? "res://tests/fixtures/context-order.json" : "res://tests/fixtures/attack-order.json");
        using var digest = IncrementalHash.CreateHash(HashAlgorithmName.SHA256);
        byte[] ds = new byte[0x60000];
        void Put(int at, int value) => BinaryPrimitives.WriteInt32LittleEndian(ds.AsSpan(at), value);
        const int queue = 0x9ae+3*245;
        (int,int)[] regions = [(2,17), (0x1946,4), (0x1965,4), (0x19c0,3),
            (0x1a1b,1), (0x40000,64), (0x509df,83), (queue,112)];
        int cases = 0, sounds = 0, messages = 0;
        byte[] message = new byte[2];
        void Send(ushort value)
        {
            BinaryPrimitives.WriteUInt16LittleEndian(message, value);
            messages++;
        }
        foreach (byte group in new byte[] { 0, 37, 38 })
        foreach (int target in new[] { 0, 0x40000, 0x41000, 0x42000 })
        foreach (byte kind in new byte[] { 1, 2, 3, 6, 8, 17 })
        foreach (byte buttons in context ? new byte[] { 5, 17 } : new byte[] { 0, 1, 8, 9, 16, 25 })
        foreach (ushort key in context ? new ushort[] { 0,1,2,3,4,5,6,7,8,9,10,11,12,13,14,15 } : new ushort[] { 0, 1, 257 })
        {
            ds[2] = ds[18] = 2;
            ds[3] = 7;
            ds[4] = buttons;
            Put(5, target);
            ds[13] = kind;
            Put(14, 0);
            Put(0x1946, 0);
            Put(0x1965, 0);
            Put(0x1969, 0x40000);
            ds.AsSpan(0x40000, 64).Fill(0xfe);
            foreach (int obj in new[] { 0x41000, 0x42000 })
            {
                ds[obj+3] = (byte)(obj == 0x41000 ? 3 : 4);
                Put(obj+4, 31);
                Put(obj+8, 0x1fe0);
                ds[obj+27] = 37;
            }
            ds[0x1972] = 3;
            ds[0x19c0] = 0x50;
            ds[0x19c2] = 0;
            ds[0x1a1b] = 0x42;
            ds[0x1c87] = group;
            ds[0x1c89] = (byte)(group == 0 ? 0 : 1);
            BinaryPrimitives.WriteUInt16LittleEndian(ds.AsSpan(0x1c35), key);
            Put(0x6aa, 0x30000);
            Put(0x18de, 21);
            Put(0x18e2, 19);
            Put(0xed20, 0x50000);
            ds[0x509df] = 1;
            ds.AsSpan(0x509e0, 82).Fill(0xa5);
            ds[0x509e1] = 37;
            ds.AsSpan(queue, 112).Clear();
            ds[queue+98] = 147;
            ds[queue+107] = 3;
            if (context)
            {
                ds[2] = 0;
                Put(9, 0x43000);
                Put(0x43040, (kind & 1) != 0 ? 0x400 : 0);
                ds[0x1c35] = ds[0x1c36] = 0;
                Put(0x1955, 95);
                Put(0x1959, 127);
                Put(0x18ee, 0x44000);
                Put(0x18fe, 0x45000);
                Put(0x44000+4*65, 7);
                Put(0x45038, kind == 1 ? 0x101 : 1);
                ds[0x1986] = (byte)(key & 1);
                ds[0x198a] = 1;
                ds[0x1992] = (byte)(key & 2);
                ds[0x1996] = 2;
                ds[0x199e] = (byte)(key & 4);
                ds[0x19a2] = (byte)((key & 1) != 0 ? 6 : 4);
                ds[0x19aa] = (byte)(key & 8);
                ds[0x19ae] = 8;
            }
            for (int i = 0; i == 0 || (i == 1 && ds[2] == 2); i++)
            {
                if (i > 0) ds[4] = 9;
                Array.Clear(message);
                int sound = context ? OriginalPointerCommands.ContextOrder(ds, Send) : OriginalPointerCommands.AttackOrder(ds, Send);
                if (sound != 0) { Check(sound == 4, "Attack sound"); sounds++; }
                foreach (var (at,size) in regions) digest.AppendData(ds, at, size);
                digest.AppendData(message);
                cases++;
            }
        }
        Check(cases == fixture.RootElement.GetProperty("cases").GetInt32() &&
            messages == fixture.RootElement.GetProperty("messages").GetInt32() &&
            sounds == fixture.RootElement.GetProperty("sounds").GetInt32() &&
            Convert.ToHexStringLower(digest.GetHashAndReset()) == fixture.RootElement.GetProperty("sha256").GetString(),
            "Attack confirmation and dispatch 4E40");
    }
}
