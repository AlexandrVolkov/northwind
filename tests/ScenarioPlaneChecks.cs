using System.Buffers.Binary;
using System.Security.Cryptography;
using System.Text.Json;
using Northwind;

public partial class TestRunner
{
    private void ScenarioPlaneChecks()
    {
        using var fixture=GameData.Read<JsonDocument>("res://tests/fixtures/scenario-planes.json");
        var expected=fixture.RootElement;
        using var digest=IncrementalHash.CreateHash(HashAlgorithmName.SHA256);
        var ds=new byte[0x800000];Array.Fill(ds,(byte)0xa5);
        var meta=new byte[9];int cases=0,requests=0,failures=0;
        for(int width=0;width<256;width++)
        foreach(int height in new[]{0,1,128,255,300,65536})
        foreach(bool fail in new[]{false,true})
        foreach(bool moved in new[]{false,true})
        {
            for(int i=0;i<0x4000;i++)ds[i]=(byte)(i*37+11);
            ds[0x18de]=(byte)width;
            BinaryPrimitives.WriteInt32LittleEndian(ds.AsSpan(0x18e2),height);
            var world=new PlaneAllocation(fail,moved);
            var result=OriginalScenarioPlanes.Load(ds,world);
            digest.AppendData(ds.AsSpan(0,0x4000));
            BinaryPrimitives.WriteUInt32LittleEndian(meta,result.Error);meta[4]=result.Carry?(byte)1:(byte)0;
            BinaryPrimitives.WriteUInt32LittleEndian(meta.AsSpan(5),world.Requested);digest.AppendData(meta);
            cases++;requests+=world.Calls;if(result.Carry)failures++;
        }
        Check(cases==expected.GetProperty("cases").GetInt32(),"420D dimensions");
        Check(requests==expected.GetProperty("requests").GetInt32(),"420D always allocates padding");
        Check(failures==expected.GetProperty("failures").GetInt32(),"420D failure count");
        Check(Convert.ToHexStringLower(digest.GetHashAndReset())==expected.GetProperty("sha256").GetString(),"420D globals, handles and result");
        Check(ds.AsSpan(0x400000).IndexOfAnyExcept((byte)0xa5)<0,"420D does not clear planes");
    }

    private sealed class PlaneAllocation(bool fail,bool moved):IScenarioObjectWorld
    {
        public uint Requested;public int Calls;
        public byte[]? ReadFile(string name)=>throw new InvalidOperationException("420D opens no files");
        public ScenarioAllocation? Allocate(uint bytes)
        {
            Calls++;Requested=bytes;
            return fail?null:new(moved?0x440000u:0x400000u,moved?0xfedcba98u:0x76543210u);
        }
    }
}
