using System.Buffers.Binary;
using System.Security.Cryptography;
using System.Text;
using System.Text.Json;
using Northwind;

public partial class TestRunner
{
    private void ScenarioEpisodeChecks()
    {
        string? game=Environment.GetEnvironmentVariable("NORTHWIND_GAME");if(string.IsNullOrEmpty(game))return;
        using var fixture=GameData.Read<JsonDocument>("res://tests/fixtures/scenario-episode-load.json");int count=0;
        foreach(var source in fixture.RootElement.GetProperty("sources").EnumerateObject())
            Check(Convert.ToHexStringLower(SHA256.HashData(File.ReadAllBytes(Path.Combine(game,source.Name.ToUpperInvariant()))))==source.Value.GetString(),$"3396 source {source.Name}");
        foreach(var row in fixture.RootElement.GetProperty("rows").EnumerateArray())
        {
            var c=row.GetProperty("case");var ds=new byte[0x2000000];
            for(int i=0;i<0xa000;i++)ds[i]=(byte)(i*37+11);
            for(int i=0;i<0xf189;i++)ds[0x10000+i]=(byte)(i*13+31);
            bool diagnostics=c.GetProperty("diagnostics").GetBoolean();ds[0x1908d]=diagnostics?(byte)255:(byte)0;ds[0x19090]=c.GetProperty("sound").GetByte();ds.AsSpan(0x1cad,4).Fill(diagnostics?(byte)255:(byte)0);ds.AsSpan(0x400000,0x1c00000).Fill(0xa5);
            foreach(var(at,name)in new[]{(0x180,c.GetProperty("episode").GetString()!),(0x1a0,"army__00.spr"),(0x1b0,"army__00.dat"),(0x1c0,"army__00.wrk"),(0x1e0,"army__00.fx"),(0x1f0,"army__00.tre")})Encoding.ASCII.GetBytes(name+"\0").CopyTo(ds,at);
            var world=new EpisodeScenarioFiles(c,game);var result=OriginalScenarioLoad.LoadEpisode(ds,world,0x10000);
            Check(result.Error==row.GetProperty("error").GetUInt32()&&result.Carry==row.GetProperty("carry").GetBoolean()&&result.OpenFiles==row.GetProperty("open").GetInt32(),$"3396 result {count}");
            Check(world.Calls.SequenceEqual(row.GetProperty("calls").EnumerateArray().Select(x=>x.GetString()!)),$"3396 services {count}");
            int block=0;
            foreach(var(at,length)in new[]{(0,0xa000),(0x10000,0xf189),(0x400000,0x1c00000)})
                Check(Convert.ToHexStringLower(SHA256.HashData(ds.AsSpan(at,length)))==row.GetProperty("hashes")[block++].GetString(),$"3396 memory {count}/{block}");
            count++;
        }
        Check(count==21,"3396 episode case count");
    }

    private sealed class EpisodeScenarioFiles(JsonElement c,string game):IScenarioObjectWorld,IScenarioMemoryLock
    {
        public readonly List<string> Calls=[];
        public byte[]? ReadFile(string name)
        {
            name=name.ToLowerInvariant();Calls.Add("O:"+name);if(name==c.GetProperty("missing").GetString())return null;
            if(name=="custom.epi")
            {
                var data=new byte[512];for(int i=0;i<data.Length;i++)data[i]=(byte)(i*23+9);
                data[0]=4;data[1]=3;data[4]=6;for(int i=0;i<6;i++)data[0x172+i]=(byte)i;return data;
            }
            string path=Path.Combine(game,name.ToUpperInvariant());return File.Exists(path)?File.ReadAllBytes(path):null;
        }
        public ScenarioAllocation? Allocate(uint bytes)
        {
            Calls.Add($"A:{bytes}");return c.GetProperty("fail_alloc").GetBoolean()?null:new(c.GetProperty("address").GetUInt32(),c.GetProperty("handle").GetUInt32());
        }
        public bool LockMemory(uint address,uint bytes){Calls.Add($"L:{address}:{bytes}");return true;}
    }
}
