using System;
using System.IO;
using System.Security.Cryptography;
using System.Text.Json;
using Northwind;
using static System.Buffers.Binary.BinaryPrimitives;

public partial class TestRunner
{
    private sealed class ServiceBuilder(int i, Action<uint[]> log) : IBuilderWorld
    {
        public BuilderProbe Probe(byte template, byte army, uint x, uint y, out byte[]? blocker)
        {
            log([0xad5f, template, army, x, y]);
            blocker = null;
            return i%5 == 1 ? BuilderProbe.Rejected : BuilderProbe.Clear;
        }
        public byte[]? Create(byte army, byte owner, byte template, byte variant, uint x, uint y)
        {
            log([0xa758, army, owner, template, variant, x, y]);
            return i%5 == 2 ? null : new byte[64];
        }
        public void Register(byte[] o) => log([0x43e5, o[20], o[25], o[26]]);
        public void Complete(byte template, byte kind) => log([0xa6ae, template, kind]);
        public void Recount(byte[] builder) => log([0xd453, 0x20800]);
    }

    private void BuildingServicesChecks()
    {
        using var fixture = GameData.Read<JsonDocument>("res://tests/fixtures/building-services.json");
        static void Put(byte[] a, int offset, uint value) => WriteUInt32LittleEndian(a.AsSpan(offset), value);
        foreach (var slot in fixture.RootElement.GetProperty("hashes").EnumerateObject())
        for (int i = 0; i < 48; i++)
        {
            using var trace = new MemoryStream();
            using var writer = new BinaryWriter(trace);
            void Log(params uint[] values) { foreach (uint v in values) writer.Write(v); }
            byte[] r = new byte[64], dat = new byte[171], part = new byte[245];
            r[3] = (byte)(i%9);
            switch (slot.Name)
            {
                case "1D":
                    int x = 1+i%17, y = 1+i%11;
                    Put(r, 4, (uint)(x*32+11)); Put(r, 8, (uint)(y*32+24));
                    r[13] = (byte)(i%3); r[22] = (byte)(39+i%2);
                    dat[3] = (byte)(1+i%3); dat[4] = (byte)(1+i/3%3);
                    dat[71] = (byte)(i%5);
                    if (i%4 == 0) Put(dat, 64, 0x40000);
                    byte[] tiles = new byte[247*4], descriptors = new byte[48*8], fog = new byte[247];
                    Array.Fill(fog, (byte)255);
                    uint[] plane = new uint[247];
                    Put(tiles, (19*y+x)*4, (uint)(0x10000+i));
                    Put(descriptors, i*8, (uint)(0xabc000+i));
                    Log(OriginalBuildingServices.Register(r, dat, 0x800, 19, 13, fog, plane, tiles, descriptors));
                    Log(plane);
                    writer.Write(fog);
                    break;
                case "19":
                    var pool = new EffectMemory { Base = 0x40000, HighWater = 0x40000, LimitX = 512, LimitY = 512 };
                    Array.Fill(pool.WrkBase, 0x70000u);
                    if (i%7 != 0) pool.Pool[34*(i%4)] = 255;
                    var regs = new BuildingRegs { Eax = 2, Ebx = (uint)(0x11d+i%2*128), Esi = 0x20800,
                        Ecx = (uint)(i%5 == 0 ? 512 : 100+i), Edx = (uint)(i%11 == 0 ? 512 : 201+i) };
                    bool success = OriginalBuildingServices.Effect(pool, regs, [(uint)i,(uint)i+1,(uint)i+2],
                        (_, b, c, d, di, si) => Log(b, c, d, di, si));
                    Log(success ? 1u : 0, pool.HighWater);
                    writer.Write(pool.Pool, 0, 136);
                    break;
                case "19F":
                    Put(part, 14, 0x100); Put(part, 9, 0x300);
                    OriginalBuildingServices.TransferDistant(r, part, 9, p =>
                    {
                        int j = (int)(p-0x100)/64;
                        byte[] o = new byte[64];
                        o[14] = (byte)j;
                        Put(o, 16, 64); Put(o, 4, (uint)((24+j)*32)); Put(o, 8, (uint)(i*24));
                        o[25] = (byte)(j == 4 ? 255 : 10);
                        return o;
                    }, o =>
                    {
                        int j = o[14];
                        Put(dat, 64, (i+j)%3 == 0 ? 0u : 8u);
                        dat[78] = (byte)(j == 6 ? 255 : 0);
                        dat[70] = (byte)(j == 5 ? 10 : 1);
                        return dat;
                    }, (p, owner) => Log(p, owner));
                    break;
                case "197":
                    for (int j = 0; j < 20; j++) part[205+j] = (byte)((i+j)%8);
                    OriginalBuildingServices.DropInventory(new BuildingRegs { Eax = (uint)(r[3]*256+i),
                        Ecx = (uint)((i+2)*256+i) }, part, (item, owner, cx, cy) =>
                    {
                        Log(item, owner, cx, cy);
                        return item%2 == 0;
                    });
                    writer.Write(part, 205, 20);
                    break;
                case "51":
                    byte[] wrk = new byte[25], own = new byte[171];
                    wrk[20] = 2; wrk[24] = 3;
                    if (i%2 == 1) Put(own, 64, 8);
                    dat[3] = (byte)(1+i%3); dat[4] = (byte)(1+i/3%3); dat[119] = (byte)i;
                    for (int j = 0; j < 4; j++)
                    {
                        Put(dat, 124+4*j, (uint)(1+j));
                        Put(part, 24+4*j, j == 3 && i%5 == 0 ? 3u : 9u);
                    }
                    Put(part, 44, (uint)(39+i%13));
                    r[20] = 0x83; r[34] = 3; r[41] = (byte)(55+i); r[43] = 78;
                    r[50] = (byte)i; r[51] = (byte)(i+1);
                    int at = OriginalBuildingServices.Build(new OriginalBuilder([]), new ServiceBuilder(i, Log),
                        r, own, part, wrk, 0, new BuildingRegs { Edx = 13 }, (_, _) => dat);
                    Log((uint)at);
                    writer.Write(r);
                    writer.Write(part, 24, 16);
                    break;
                default: throw new InvalidDataException(slot.Name);
            }
            Check(Convert.ToHexStringLower(SHA256.HashData(trace.ToArray())) == slot.Value[i].GetString(),
                $"Building service FS:{slot.Name} case {i}");
        }
    }
}
