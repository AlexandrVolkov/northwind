using System.Buffers.Binary;
using System.Security.Cryptography;
using System.Text.Json;
using Northwind;

public partial class TestRunner
{
    private void ScenarioInitializeChecks()=>ScenarioInitializeFixture(false);
    private void ScenarioObjectInitializeChecks()=>ScenarioInitializeFixture(true);
    private void ScenarioInitializeFixture(bool objects)
    {
        using var fixture=GameData.Read<JsonDocument>(objects?"res://tests/fixtures/scenario-object-initialize.json":"res://tests/fixtures/scenario-initialize.json");
        int count=0;
        foreach(var row in fixture.RootElement.EnumerateArray())
        {
            var c=row.GetProperty("case");
            int players=c.GetProperty("players").GetInt32(),width=c.GetProperty("width").GetInt32(),height=c.GetProperty("height").GetInt32(),seed=c.GetProperty("seed").GetInt32();
            var ds=new byte[0xa00000];
            var ranges=new[]{(0,0xa000),(0x10000,0xf189),(0x600000,0x20000),(0x700000,0x20000),(0x740000,0x8000),(0x780000,0x4b0),(0x800000,0x40000),(0x900000,0x1000)};
            if(objects)ranges=[..ranges,(0x400000,0x100000),(0x520000,0x2000),(0x540000,0x8000)];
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
            if(objects)SeedScenarioObjects(ds,c);
            var result=objects?OriginalScenarioInitialize.Objects(ds,0x10000,0x900000):OriginalScenarioInitialize.Empty(ds,0x10000,0x900000);
            Check(result.DirectionFlag==row.GetProperty("df").GetBoolean(),$"2480 direction flag {count}");
            int block=0;
            foreach(var(at,length)in ranges)
                Check(Convert.ToHexStringLower(SHA256.HashData(ds.AsSpan(at,length)))==row.GetProperty("hashes")[block++].GetString(),$"2480 separated memory {count}/{block}");
            count++;
        }
        Check(count==(objects?50:48),"2480 initialization case count");
    }

    private static void SeedScenarioObjects(byte[] ds,JsonElement c)
    {
        ds[0x19e8]=c.GetProperty("timer").GetByte();ds[0x297e]=c.GetProperty("rng").GetByte();
        void Put(int at,uint value)=>BinaryPrimitives.WriteUInt32LittleEndian(ds.AsSpan(at),value);
        int players=c.GetProperty("players").GetInt32(),mode=c.GetProperty("mode").GetInt32(),count=c.GetProperty("objects").GetInt32();
        int width=c.GetProperty("width").GetInt32(),height=c.GetProperty("height").GetInt32();
        for(int army=0;army<2;army++)
        {
            int table=0x520000+army*0x1000;Put(0x6ce+army*86,(uint)table);
            for(int kind=0;kind<3;kind++)
            {
                var data=new byte[171];
                BinaryPrimitives.WriteUInt32LittleEndian(data.AsSpan(0x40),new uint[]{0x108,0xf00,0x100}[kind]);
                data[0x46]=20;BinaryPrimitives.WriteUInt32LittleEndian(data.AsSpan(0x78),(uint)(100+kind*20));
                BinaryPrimitives.WriteUInt32LittleEndian(data.AsSpan(0x88),(uint)(7+kind*3));data.CopyTo(ds,table+kind*171);
            }
            for(int owner=0;owner<players;owner++)
            {
                int tree=0x540000+army*0x4000+owner*0x200;Put(0x6ca+army*86+0x15+owner*4,(uint)tree);
                var data=new byte[54];data[0]=data[20]=data[36]=1;data[21]=1;data[37]=2;data[22]=1;data[38]=(byte)(mode&1);data[15]=2;
                new byte[]{1,1,1,2}.CopyTo(data,16);data[52]=data[53]=0xff;data.CopyTo(ds,tree);
            }
        }
        for(int owner=0;owner<players;owner++)
        {
            int start=owner*65536+1,p=0x97a+owner*245;
            Put(p+5,(uint)(0x400000+start));Put(p+9,(uint)(start+count*64));Put(p+14,(uint)start);
            for(int j=0;j<count;j++)
            {
                int at=0x400000+start+j*64;ds.AsSpan(at,64).Clear();
                ds[at]=(byte)((owner+mode)%2);ds[at+3]=(byte)owner;
                Put(at+4,(uint)(((owner+j+1)%height)*32+16));Put(at+8,(uint)(((owner+2*j+1)%width)*32+16));
                ds[at+0xe]=(byte)((j+(mode&1))%3);ds[at+0x14]=(byte)((mode+j)%2);
                ds[at+0x19]=new byte[]{0,20,21,127,128,255}[(mode+j)%6];Put(at+0x10,64);
            }
        }
    }
}
