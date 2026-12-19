using System.Buffers.Binary;
using System.Security.Cryptography;
using System.Text.Json;
using Northwind;

public partial class TestRunner
{
    private void RegionOutcomeChecks()
    {
        ReplayRegionOutcome(false);
        ReplayRegionOutcome(true);
    }

    private void ReplayRegionOutcome(bool expanded)
    {
        using var fixture = GameData.Read<JsonDocument>(expanded
            ? "res://tests/fixtures/region-outcome-expanded.json" : "res://tests/fixtures/region-outcome.json");
        using var digest = IncrementalHash.CreateHash(HashAlgorithmName.SHA256);
        byte[] ds = new byte[0x100000];
        void Put(int at,uint value) => BinaryPrimitives.WriteUInt32LittleEndian(ds.AsSpan(at),value);
        int table=expanded ? 0x60000 : 0x50000;
        int states=expanded ? 0x90000 : 0x60000;
        int pool=expanded ? 0x50000 : 0x70000;
        const int dat=0x9000;
        Put(0x3e87,(uint)table);
        Put(0x6ba,(uint)states);
        Put(0x6aa,(uint)pool);
        ds[0x6c6]=3;
        ds[0x6c9]=9;
        ds[0x1cc5]=3;
        ds[0x1cc7]=ds[0x1cc8]=1;
        for(int army=0;army<3;army++)
        {
            Put(0x6ce+86*army,(uint)(dat+512*army));
            for(int obj=0;obj<3;obj++)
            {
                int template=dat+512*army+171*obj;
                Put(template+64,obj==1 ? 0xf08u : 0xf00u);
                ds[template+70]=20;
            }
        }
        int cases=0,wins=0;
        foreach(byte armies in expanded ? new byte[]{3,7,16} : new byte[]{3})
        foreach(int layout in expanded ? new[]{0,1,2,3} : new[]{0})
        foreach(var (row,column) in expanded
            ? new (byte,byte)[]{(0,1),(1,0),(2,2)} : new (byte,byte)[]{(1,1)})
        for(byte player=0;player<3;player++)
        foreach(byte hp in new byte[]{0,20,21,127,128})
        for(byte mode=0;mode<3;mode++)
        foreach(int clear in new[]{6,7,8})
        foreach(uint third in new uint[]{1999,2000,uint.MaxValue})
        {
            ds[0x6c6]=armies;
            ds[0x1cc7]=column;
            ds[0x1cc8]=row;
            ds.AsSpan(table,9*0x841).Clear();
            for(int r=0;r<clear;r++) ds[table+r*0x841]=1;
            Put(table+2*0x841+1+23,third);
            ds.AsSpan(states,armies*0x1a35).Clear();
            for(byte army=0;army<armies;army++)
            {
                int state=states+army*0x1a35;
                ds[state]=army;
                Put(state+0x19f1,2000);
                ds.AsSpan(0x97a+245*army+185,16).Clear();
                new byte[]{3,4,2}.CopyTo(ds,0x97a+245*army+185);
                int[] strides=layout==1 ? [48,80,64] : [64,64,64];
                int start=64+army*320;
                int end=start+strides.Sum();
                Put(0x988+245*army,(uint)(layout==2 ? end : start));
                Put(0x983+245*army,(uint)end);
                int offset=start;
                for(int index=0;index<3;index++)
                {
                    byte j=(byte)(layout==3 ? 2-index : index);
                    int at=pool+offset;
                    ds.AsSpan(at,48).Clear();
                    ds[at]=(byte)(army%3);
                    ds[at+3]=army;
                    Put(at+4,(uint)(0x12345+100*j));
                    Put(at+8,(uint)(0xffff+200*j));
                    Put(at+16,(uint)strides[index]);
                    ds[at+14]=j;
                    ds[at+20]=mode;
                    ds[at+25]=j==0 ? hp : j==1 ? (byte)127 : (byte)(mode==2 ? 0 : 21);
                    offset+=strides[index];
                }
            }
            ds[0x1972]=player;
            ds[0x1ec6]=2;
            OriginalCampaignRegions.Snapshot(ds);
            OriginalCampaignRegions.End(ds);
            digest.AppendData(ds,table,9*0x841);
            digest.AppendData(ds,0x1ec6,1);
            if(ds[0x1ec6]==3) wins++;
            cases++;
        }
        Check(cases==fixture.RootElement.GetProperty("cases").GetInt32() &&
            wins==fixture.RootElement.GetProperty("wins").GetInt32() &&
            Convert.ToHexStringLower(digest.GetHashAndReset())==fixture.RootElement.GetProperty("sha256").GetString(),
            "Live region snapshot through 1ECA0 and campaign victory");
    }
}
