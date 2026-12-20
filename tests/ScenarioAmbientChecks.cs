using System.Security.Cryptography;
using System.Text;
using System.Text.Json;
using Northwind;

public partial class TestRunner
{
    private void ScenarioAmbientChecks()
    {
        using var fixture=GameData.Read<JsonDocument>("res://tests/fixtures/scenario-ambient.json");
        string? game=Environment.GetEnvironmentVariable("NORTHWIND_GAME");
        if(!string.IsNullOrEmpty(game))
            foreach(var source in fixture.RootElement.GetProperty("sources").EnumerateObject())
                Check(Convert.ToHexStringLower(SHA256.HashData(File.ReadAllBytes(Path.Combine(game,source.Name.ToUpperInvariant()))))==source.Value.GetString(),$"14771 source {source.Name}");
        int count=0;
        foreach(var row in fixture.RootElement.GetProperty("rows").EnumerateArray())
        {
            var c=row.GetProperty("case");
            if(c.GetProperty("kind").GetString()=="real"&&string.IsNullOrEmpty(game))continue;
            var ds=new byte[0x800000];Array.Fill(ds,(byte)0xa5);
            for(int i=0;i<0xa000;i++)ds[i]=(byte)(i*37+11);
            ds[0x908d]=0;ds[0x9090]=c.GetProperty("sound").GetByte();ds[0x9092]=c.GetProperty("ambient").GetByte();
            string name=c.GetProperty("kind").GetString()=="real"?"map_1.fx":"ambient.fx";
            Encoding.ASCII.GetBytes(name+"\0").CopyTo(ds,0x6bc6);
            var world=new AmbientFiles(c,game,name);
            var result=OriginalScenarioAmbient.Load(ds,world);
            Check(result.Error==row.GetProperty("error").GetUInt32()&&result.Carry==row.GetProperty("carry").GetBoolean(),$"14771 EAX/CF {count}");
            Check(world.Calls.SequenceEqual(row.GetProperty("calls").EnumerateArray().Select(x=>x.GetString()!)),$"14771 files/allocation/lock {count}");
            int block=0;
            foreach(var(at,length)in new[]{(0,0xa000),(0x400000,0x300000)})
                Check(Convert.ToHexStringLower(SHA256.HashData(ds.AsSpan(at,length)))==row.GetProperty("hashes")[block++].GetString(),$"14771 memory {count}/{block}");
            count++;
        }
        Check(count==(string.IsNullOrEmpty(game)?40:42),"14771 case count");
    }

    private sealed class AmbientFiles:IScenarioObjectWorld,IScenarioMemoryLock
    {
        private readonly JsonElement _case;
        private readonly string _name;
        private readonly byte[] _data;
        private int _seen;
        public readonly List<string> Calls=[];

        public AmbientFiles(JsonElement c,string? game,string name)
        {
            _case=c;_name=name;
            if(c.GetProperty("kind").GetString()=="real")_data=File.ReadAllBytes(Path.Combine(game!,"MAP_1.FX"));
            else
            {
                int seed=c.GetProperty("seed").GetInt32();_data=new byte[c.GetProperty("size").GetInt32()];
                for(int i=0;i<_data.Length;i++)_data[i]=(byte)(i*73+seed*17+(i>>8));
            }
        }

        public byte[]? ReadFile(string name)
        {
            name=name.ToLowerInvariant();Calls.Add("O:"+name);_seen++;
            return _case.GetProperty("missing").GetBoolean()||(_case.GetProperty("vanish").GetBoolean()&&_seen>1)||name!=_name?null:_data;
        }

        public ScenarioAllocation? Allocate(uint bytes)
        {
            Calls.Add($"A:{bytes}");bool moved=_case.GetProperty("moved").GetBoolean();
            return _case.GetProperty("fail_alloc").GetBoolean()?null:
                new((moved?0x440000u:0x400000u)+_case.GetProperty("offset").GetUInt32(),moved?0xfedcba98u:0x76543210u);
        }

        public bool LockMemory(uint address,uint bytes)
        {
            Calls.Add($"L:{address}:{bytes}");return !_case.GetProperty("fail_lock").GetBoolean();
        }
    }
}
