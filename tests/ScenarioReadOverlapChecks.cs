using System.Buffers.Binary;
using System.Security.Cryptography;
using System.Text;
using System.Text.Json;
using Northwind;

public partial class TestRunner
{
    private void ScenarioReadOverlapChecks()
    {
        using var fixture=GameData.Read<JsonDocument>("res://tests/fixtures/scenario-read-overlap.json");
        var expected=fixture.RootElement;
        var ds=new byte[0x500000];Array.Fill(ds,(byte)0xa5);
        for(int i=0;i<0x4000;i++)ds[i]=(byte)(i*37+11);
        void Put(int at,uint value)=>BinaryPrimitives.WriteUInt32LittleEndian(ds.AsSpan(at),value);
        Encoding.ASCII.GetBytes("scena_01.scn\0\0").CopyTo(ds,0x190);
        Encoding.ASCII.GetBytes("army__00.tre\0\0").CopyTo(ds,0x1f0);
        Encoding.ASCII.GetBytes("color_00.tab\0\0").CopyTo(ds,0x210);
        Put(0x696,0x190);ds[0x1ec5]=ds[0x6c7]=1;ds[0x6d2]=0;
        for(int j=1;j<=16;j++)Put(0x6ca+0x11+j*4,(uint)(0x200000+(j-1)*0x800));
        var world=new OverlappingScenarioFiles();
        var result=OriginalScenarioObjects.Load(ds,world);
        Check(result.Error==expected.GetProperty("error").GetUInt32()&&result.Carry==expected.GetProperty("carry").GetBoolean(),"overlapping SCN result");
        Check(world.Calls.SequenceEqual(expected.GetProperty("calls").EnumerateArray().Select(x=>x.GetString()!)),"overlapping SCN file operations");
        int block=0;
        foreach(var(at,length)in new[]{(0,0x4000),(0x30000,0x1200),(0x400000,0xc0000),(0x200000,0x60000)})
            Check(Convert.ToHexStringLower(SHA256.HashData(ds.AsSpan(at,length)))==expected.GetProperty("hashes")[block++].GetString(),$"overlapping SCN memory {block}");
    }

    private sealed class OverlappingScenarioFiles:IScenarioObjectWorld
    {
        private readonly Dictionary<string,byte[]> _files=[];
        public readonly List<string> Calls=[];
        public OverlappingScenarioFiles()
        {
            var scn=new byte[256];scn[0]=1;scn[1]=5;
            Encoding.ASCII.GetBytes("p00.obe\0").CopyTo(scn,22);
            Encoding.ASCII.GetBytes("army__00.tre\0").CopyTo(scn,0x60);
            Encoding.ASCII.GetBytes("color_00.tab\0").CopyTo(scn,0x80);
            _files.Add("scena_01.scn",scn);_files.Add("color_00.tab",[]);
            byte[] Pattern(int n,int seed)
            {
                var result=new byte[n];for(int i=0;i<n;i++)result[i]=(byte)(i*73+seed*17+(i>>8));return result;
            }
            _files.Add("p00.obe",Pattern(63,60));_files.Add("army__00.tre",Pattern(18,90));
        }
        public byte[]? ReadFile(string name){Calls.Add("O:"+name);return _files.GetValueOrDefault(name);}
        public ScenarioAllocation? Allocate(uint bytes){Calls.Add($"A:{bytes}");return new(0x400000,0x76543210);}
    }
}
