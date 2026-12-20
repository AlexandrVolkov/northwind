using System.Security.Cryptography;
using System.Text;
using System.Text.Json;
using Northwind;

public partial class TestRunner
{
    private void ScenarioCampaignReadChecks()=>ScenarioCampaignReadFixture(false);
    private void ScenarioCampaignRoundTripChecks()=>ScenarioCampaignReadFixture(true);
    private void ScenarioCampaignReadFixture(bool writer)
    {
        string? game=Environment.GetEnvironmentVariable("NORTHWIND_GAME");if(string.IsNullOrEmpty(game))return;
        using var fixture=GameData.Read<JsonDocument>(writer?"res://tests/fixtures/scenario-campaign-roundtrip.json":"res://tests/fixtures/scenario-campaign-read.json");int count=0;
        foreach(var row in fixture.RootElement.EnumerateArray())
        {
            var c=row.GetProperty("case");var ds=new byte[0x4000000];Array.Fill(ds,(byte)0xa5);SeedFullScenario(c,game).CopyTo(ds,0);
            ds.AsSpan(0x200000,0xe0000).Fill(0xa5);
            for(int i=0x6ca;i<0x6ca+6*86;i++)ds[i]=(byte)(i*37+11);
            foreach(var(at,name)in new[]{(0x180,c.GetProperty("episode").GetString()!),(0x1a0,"army__00.spr"),(0x1b0,"army__00.dat"),(0x1c0,"army__00.wrk"),(0x1e0,"army__00.fx"),(0x1f0,"army__00.tre")})Encoding.ASCII.GetBytes(name+"\0").CopyTo(ds,at);
            var world=new FullScenarioFiles(game,0,"");var episode=OriginalScenarioLoad.LoadEpisode(ds,world,0x10000);
            Check(!episode.Carry&&episode.OpenFiles==0&&ds[0x6c7]==5,$"Campaign episode {count}");
            world.BeginPhase(0x2000000);var map=OriginalScenarioLoad.Load(ds,world,0x10000,0x3f00000);
            Check(!map.Carry&&map.Error==0&&map.OpenFiles==0,$"Campaign map {count}");
            Encoding.ASCII.GetBytes("save\0").CopyTo(ds,0x2b8);ds[0x1cc7]=1;ds[0x1cc8]=2;
            byte[] saved;
            if(writer)
            {
                var epi=File.ReadAllBytes(Path.Combine(game,c.GetProperty("episode").GetString()!.ToUpperInvariant()));
                int cell=Array.IndexOf(epi,c.GetProperty("map").GetByte(),0x166,epi[0]*epi[1])-0x166;
                ds[0x1cc7]=(byte)(cell%epi[0]);ds[0x1cc8]=(byte)(cell/epi[0]);
                saved=WriteScenarioCampaign(ds,world.Calls);
            }
            else saved=MakeScenarioSave(ds,true);
            world.Reload(saved,0,"",0x3000000,false);
            var loaded=OriginalSaveLoad.ReadMap(ds,world,0x10000,0x3f00000);
            Check(loaded is not null&&loaded.Blocks.Count==13,$"Campaign restored blocks {count}");
            Check(world.Calls.SequenceEqual(row.GetProperty("calls").EnumerateArray().Select(x=>x.GetString()!)),$"Campaign loading services {count}");
            Check(Convert.ToHexStringLower(SHA256.HashData(world.Save))==row.GetProperty("save").GetString(),$"Campaign save file {count}");
            int block=0;
            foreach(var(at,length)in new[]{(0,0xa000),(0x10000,0xf189),(0x30000,0x4000),(0x400000,0x3800000),(0x3f00000,0x1000)})
                Check(Convert.ToHexStringLower(SHA256.HashData(ds.AsSpan(at,length)))==row.GetProperty("hashes")[block++].GetString(),$"Campaign restored memory {count}/{block}");
            count++;
        }
        Check(count==24,"Campaign loader/readback case count");
    }
}
