using System.Buffers.Binary;
using System.Security.Cryptography;
using System.Text;
using System.Text.Json;
using Northwind;

public partial class TestRunner
{
    private void ScenarioReadMapChecks()
    {
        string? game=Environment.GetEnvironmentVariable("NORTHWIND_GAME");if(string.IsNullOrEmpty(game))return;
        using var fixture=GameData.Read<JsonDocument>("res://tests/fixtures/scenario-save-read.json");int count=0;
        foreach(var row in fixture.RootElement.EnumerateArray())
        {
            var c=row.GetProperty("case");var ds=SeedFullScenario(c,game);var world=new FullScenarioFiles(game,0,"");
            var initial=OriginalScenarioLoad.Load(ds,world,0x10000,0xf00000);
            Check(initial.Error==0&&!initial.Carry,"FC63 initial map");
            void Put(int at,uint v)=>BinaryPrimitives.WriteUInt32LittleEndian(ds.AsSpan(at),v);
            for(int army=0;army<6;army++)
            {
                int start=0x200000+army*0x10000;Put(0x6ca+army*86,(uint)(start+0x8000));Put(0x6ca+army*86+0x51,(uint)start);
            }
            Encoding.ASCII.GetBytes("save\0").CopyTo(ds,0x2b8);ds[0x1cc7]=1;ds[0x1cc8]=2;
            var saved=MakeScenarioSave(ds);
            if(c.GetProperty("spoil").GetString()=="key")saved[8]^=1;
            if(c.GetProperty("spoil").GetString()=="width")saved[12+0x22]^=1;
            int cut=c.GetProperty("cut").GetInt32();if(cut!=0)Array.Resize(ref saved,cut>0?cut:saved.Length+cut);
            world.Reload(saved,c.GetProperty("read_fail").GetInt32(),c.GetProperty("read_missing").GetString()!);
            if(!row.GetProperty("carry").GetBoolean())
            {
                var loaded=OriginalSaveLoad.ReadMap(ds,world,0x10000,0xf00000);
                Check(loaded is not null&&loaded.Blocks.Count==14&&loaded.ExtraCursor==(int)BinaryPrimitives.ReadUInt32LittleEndian(ds.AsSpan(0x6b2))+0x7fdf,$"FC63 map views {count}");
            }
            else
            {
                var result=OriginalScenarioLoad.ReadState(ds,world,0x10000,0xf00000);
                Check(result.Error==row.GetProperty("error").GetUInt32()&&result.Carry&&result.OpenFiles==row.GetProperty("open").GetInt32(),$"FC63 error {count}");
            }
            Check(world.Calls.SequenceEqual(row.GetProperty("calls").EnumerateArray().Select(x=>x.GetString()!)),$"FC63 shared services {count}");
            Check(Convert.ToHexStringLower(SHA256.HashData(world.Save))==row.GetProperty("save").GetString(),$"FC63 save file {count}");
            int block=0;
            foreach(var(at,length)in new[]{(0,0xa000),(0x10000,0xf189),(0x30000,0x4000),(0x200000,0x60000),(0x280000,0x60000),(0x400000,0xa00000),(0xf00000,0x1000)})
                Check(Convert.ToHexStringLower(SHA256.HashData(ds.AsSpan(at,length)))==row.GetProperty("hashes")[block++].GetString(),$"FC63 map memory {count}/{block}");
            count++;
        }
        Check(count==32,"FC63 real map case count");
    }

    private static byte[] MakeScenarioSave(byte[] ds,bool actualArmies=false)
    {
        uint U(int a)=>BinaryPrimitives.ReadUInt32LittleEndian(ds.AsSpan(a));
        var header=new byte[0xf9d];Array.Copy(ds,0x19099,header,0,19);header[19]=255;Array.Copy(ds,0x180,header,20,13);Array.Copy(ds,0x97a,header,0x4d,0xf50);
        header[0x21]=ds[0x1ec5];header[0x22]=(byte)U(0x18de);header[0x23]=(byte)U(0x18e2);
        foreach(var(to,from)in new[]{(0x24,0x190e),(0x28,0x1912),(0x2f,0x1ca9),(0x33,0x13cda)})BinaryPrimitives.WriteUInt32LittleEndian(header.AsSpan(to),U(from));
        Array.Copy(ds,0x6c6,header,0x2c,3);Array.Copy(ds,0x19e8,header,0x37,5);Array.Copy(ds,0x1c8e,header,0x3c,9);Array.Copy(ds,0x1c97,header,0x45,8);
        int n=(int)(U(0x18de)*U(0x18de));
        var blocks=new List<(int,int)>{((int)U(0x18da),n),((int)U(0x18ee),4*n),((int)U(0x18ce),12*n),((int)U(0x6aa),ds[0x6c6]*65536),((int)U(0x6b6),ds[0x6c6]*8192),((int)U(0x6b2),0x8000),((int)U(0x6ba),ds[0x6c8]*0x1a35)};
        if(actualArmies)
            for(int army=0;army<ds[0x6c7];army++){int at=0x6ca+army*86,start=(int)U(at+0x51);blocks.Add((start,(int)U(at)-start));}
        else for(int army=0;army<6;army++)blocks.Add((0x200000+army*0x10000,0x8000));
        header[0x24]^=0x20;header[0x4d+0x18]^=3;
        using var stream=new MemoryStream();stream.Write(new byte[12]);stream.Write(header);
        foreach(var(at,length)in blocks)
        {
            var data=ds.AsSpan(at,length).ToArray();if(data.Length>0)data[^1]^=0x5a;stream.Write(data);
        }
        var saved=stream.ToArray();BinaryPrimitives.WriteUInt32LittleEndian(saved,1);BinaryPrimitives.WriteUInt32LittleEndian(saved.AsSpan(4),(uint)saved.Length-12);BinaryPrimitives.WriteUInt32LittleEndian(saved.AsSpan(8),0x02010011);return saved;
    }
}
