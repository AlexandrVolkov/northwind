using System.Buffers.Binary;
using System.Security.Cryptography;
using System.Text;
using System.Text.Json;
using Northwind;

public partial class TestRunner
{
    private void ScenarioFullLoadChecks()
    {
        string? game=Environment.GetEnvironmentVariable("NORTHWIND_GAME");
        if(string.IsNullOrEmpty(game))return;
        using var fixture=GameData.Read<JsonDocument>("res://tests/fixtures/scenario-full-load.json");
        foreach(var source in fixture.RootElement.GetProperty("sources").EnumerateObject())
            Check(Convert.ToHexStringLower(SHA256.HashData(File.ReadAllBytes(Path.Combine(game,source.Name.ToUpperInvariant()))))==source.Value.GetString(),$"2D9E source {source.Name}");
        int count=0;
        foreach(var row in fixture.RootElement.GetProperty("rows").EnumerateArray())
        {
            var c=row.GetProperty("case");int map=c.GetProperty("map").GetInt32(),seed=c.GetProperty("seed").GetInt32();
            var ds=SeedFullScenario(c,game);
            var world=new FullScenarioFiles(game,c.GetProperty("fail").GetInt32(),c.GetProperty("missing").GetString()!);
            var result=OriginalScenarioLoad.Load(ds,world,0x10000,0xf00000);
            Check(result.Error==row.GetProperty("error").GetUInt32()&&result.Carry==row.GetProperty("carry").GetBoolean()&&result.OpenFiles==row.GetProperty("open").GetInt32(),$"2D9E result {count}");
            Check(world.Calls.SequenceEqual(row.GetProperty("calls").EnumerateArray().Select(x=>x.GetString()!)),$"2D9E services {count}");
            int block=0;
            foreach(var(at,length)in new[]{(0,0xa000),(0x10000,0xf189),(0x30000,0x4000),(0x200000,0x60000),(0x280000,0x60000),(0x400000,0xa00000),(0xf00000,0x1000)})
                Check(Convert.ToHexStringLower(SHA256.HashData(ds.AsSpan(at,length)))==row.GetProperty("hashes")[block++].GetString(),$"2D9E memory {count}/{block}");
            count++;
        }
        Check(count==37,"2D9E full case count");
    }

    private static byte[] SeedFullScenario(JsonElement c,string game)
    {
        int map=c.GetProperty("map").GetInt32(),seed=c.GetProperty("seed").GetInt32();
        var ds=new byte[0x1000000];Array.Fill(ds,(byte)0xa5);
        for(int i=0;i<0xa000;i++)ds[i]=(byte)(i*37+11);
        for(int i=0;i<0xf189;i++)ds[0x10000+i]=(byte)(i*13+seed*31);
        void Put(int a,uint v)=>BinaryPrimitives.WriteUInt32LittleEndian(ds.AsSpan(a),v);
        void Name(int a,string name)=>Encoding.ASCII.GetBytes(name+"\0").CopyTo(ds,a);
        Put(0x1018c,60);Put(0x10190,0xe65a);ds[0x10194]=7;
        for(int i=0;i<60;i++)ds[0x10195+i]=(byte)(i*11+seed);
        ds[0x1908d]=0;ds[0x19090]=ds[0x19092]=c.GetProperty("sound").GetByte();Name(0x16bc6,"map_1.fx");
        Name(0x168,"work.spr");Name(0x190,"scena_01.scn");Name(0x1f0,"army__00.tre");Name(0x210,"color_00.tab");Name(0x254,"work.fx");
        Put(0x1cad,0);Put(0x696,0x30000);Put(0x64c,0x33000);ds[0x6c7]=6;ds[0x1ec5]=(byte)map;
        ds[0x1972]=(byte)(c.GetProperty("last").GetInt32()!=0?File.ReadAllBytes(Path.Combine(game,$"SCENA_{map:00}.SCN"))[0]-1:0);ds[0x19e8]=(byte)(seed&1);ds[0x19ea]=1;
        for(int army=0;army<6;army++)
        {
            int at=0x280000+army*0x10000;File.ReadAllBytes(Path.Combine(game,$"ARMY__{army:00}.DAT")).CopyTo(ds,at);Put(0x6ce+army*86,(uint)at+2);ds[0x6ca+army*86+8]=(byte)army;
            for(int owner=0;owner<16;owner++)Put(0x6ca+army*86+0x15+owner*4,(uint)(0x200000+army*0x10000+owner*0x800));
        }
        return ds;
    }

    private sealed class FullScenarioFiles(string game,int fail,string missing):IScenarioObjectWorld,IScenarioMemoryLock,IScenarioFileWriter
    {
        public readonly List<string> Calls=[];
        private readonly Dictionary<string,byte[]> _files=[];
        public int Fail=fail;public string Missing=missing;
        public byte[] Save=>_files["save"];
        public void BeginPhase(uint address){_cursor=address;_ordinal=0;}
        public void Reload(byte[] save,int failed,string absent,uint address=0x900000,bool clearCalls=true){_files["save"]=save;BeginPhase(address);Fail=failed;Missing=absent;if(clearCalls)Calls.Clear();}
        private uint _cursor=0x400000;private int _ordinal;
        public byte[]? ReadFile(string name)
        {
            name=name.ToLowerInvariant();Calls.Add("O:"+name);
            int dot=name.IndexOf('.');if(dot>=0)name=name[..dot].TrimEnd()+name[dot..];
            string path=Path.Combine(game,name.ToUpperInvariant());
            return name==Missing?null:_files.TryGetValue(name,out var data)?data:!File.Exists(path)?null:File.ReadAllBytes(path);
        }
        public ScenarioAllocation? Allocate(uint bytes)
        {
            Calls.Add($"A:{bytes}");_ordinal++;if(_ordinal==Fail)return null;
            _cursor=(_cursor+4095)&~4095u;var allocation=new ScenarioAllocation(_cursor,0x12340000u+(uint)_ordinal);_cursor+=bytes;return allocation;
        }
        public byte[]? WriteFile(string name,int position,ReadOnlySpan<byte> bytes)
        {
            if(!_files.TryGetValue(name,out var data))return null;
            if(position+bytes.Length>data.Length)Array.Resize(ref data,position+bytes.Length);
            bytes.CopyTo(data.AsSpan(position));_files[name]=data;return data;
        }
        public bool LockMemory(uint address,uint bytes){Calls.Add($"L:{address}:{bytes}");return true;}
    }
}
