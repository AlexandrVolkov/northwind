using System.Buffers.Binary;
using System.Security.Cryptography;
using System.Text.Json;
using Northwind;

public partial class TestRunner
{
    private void ScenarioInitializeChecks()
    {
        using var fixture=GameData.Read<JsonDocument>("res://tests/fixtures/scenario-initialize.json");
        int count=0;
        foreach(var row in fixture.RootElement.EnumerateArray())
        {
            var c=row.GetProperty("case");
            int players=c.GetProperty("players").GetInt32(),width=c.GetProperty("width").GetInt32(),height=c.GetProperty("height").GetInt32(),seed=c.GetProperty("seed").GetInt32();
            var ds=new byte[0xa00000];
            var ranges=new[]{(0,0xa000),(0x10000,0xf189),(0x600000,0x20000),(0x700000,0x20000),(0x740000,0x8000),(0x780000,0x4b0),(0x800000,0x40000),(0x900000,0x1000)};
            foreach(var(at,length)in ranges)ds.AsSpan(at,length).Fill(0xa5);
            for(int i=0;i<0xa000;i++)ds[i]=(byte)(i*37+11);
            for(int i=0;i<0xf189;i++)ds[0x10000+i]=(byte)(i*13+seed*31);
            void Put(int at,uint value)=>BinaryPrimitives.WriteUInt32LittleEndian(ds.AsSpan(at),value);
            Put(0x10000+0x18c,60);Put(0x10000+0x190,0xe65a);ds[0x10000+0x194]=7;
            for(int i=0;i<60;i++)ds[0x10000+0x195+i]=(byte)(i*11+seed);
            ds[0x10000+0x9090]=(byte)(seed&1);
            Put(0x6aa,0x400000);Put(0x6ba,0x600000);Put(0x6b6,0x700000);Put(0x6b2,0x740000);Put(0x64c,0x780000);
            ds[0x6c6]=(byte)players;ds[0x1971]=(byte)(players-1);ds[0x1972]=c.GetProperty("player").GetByte();
            Put(0x18de,(uint)height);Put(0x18e2,(uint)width);Put(0x18e6,(uint)(height*32));Put(0x18ea,(uint)(width*32));
            int cells=width*height;
            for(int k=0;k<3;k++)Put(0x18ce+k*4,(uint)(0x800000+cells*4*k));
            Put(0x18da,(uint)(0x800000+cells*12));ds[0x19e8]=ds[0x19ea]=1;Put(0x1c97,(uint)(3*seed));Put(0x1c9b,unchecked((uint)(-2*seed)));
            for(int owner=0;owner<players;owner++)
            {
                int p=0x97a+owner*245;Put(p+9,(uint)(owner*65536+1));Put(p+14,(uint)(owner*65536+1));ds[p+0x16]=(byte)((owner+seed)%9);
            }
            Check(OriginalScenarioInitialize.Empty(ds,0x10000,0x900000).DirectionFlag==row.GetProperty("df").GetBoolean(),$"2480 direction flag {count}");
            int block=0;
            foreach(var(at,length)in ranges)
                Check(Convert.ToHexStringLower(SHA256.HashData(ds.AsSpan(at,length)))==row.GetProperty("hashes")[block++].GetString(),$"2480 separated memory {count}/{block}");
            count++;
        }
        Check(count==48,"2480 empty-chain case count");
    }
}
