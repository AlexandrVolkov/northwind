using System.Buffers.Binary;
using System.Text;
using Northwind;

public partial class TestRunner
{
    // Test-only aliases for the existing flat-DS writer/snapshot. The production writer is unchanged.
    private static byte[] WriteScenarioCampaign(byte[] ds,List<string> calls)
    {
        uint U(int p)=>BinaryPrimitives.ReadUInt32LittleEndian(ds.AsSpan(p));
        int cells=(int)(U(0x18de)*U(0x18de));
        var blocks=new List<(int,int)>{((int)U(0x18da),cells),((int)U(0x18ee),cells*4),((int)U(0x18ce),cells*12),((int)U(0x6aa),ds[0x6c6]*65536),((int)U(0x6b6),ds[0x6c6]*8192),((int)U(0x6b2),0x8000),((int)U(0x6ba),ds[0x6c8]*0x1a35)};
        for(int a=0;a<ds[0x6c7];a++){int p=0x6ca+a*86,start=(int)U(p+0x51);blocks.Add((start,(int)U(p)-start));}
        foreach(var(at,size)in blocks)if(size>0)ds[at+size-1]^=0x5a;
        ds[0x190e]^=0x20;ds[0x97a+0x18]^=3;
        var aliases=new[]{(0x3cda,4),(0x3cfc,24),(0x3e87,4),(0x9099,19)};
        var original=aliases.Select(x=>ds.AsSpan(x.Item1,x.Item2).ToArray()).ToArray();
        foreach(var(at,length)in aliases)Array.Copy(ds,0x10000+at,ds,at,length);
        var dos=new ScenarioWriterDos(calls);
        try { new OriginalStateWriter(ds,dos,new ScenarioSnapshot(ds)).Write(); }
        finally
        {
            Array.Copy(ds,0x3cfc,ds,0x13cfc,24);
            for(int i=0;i<aliases.Length;i++)original[i].CopyTo(ds,aliases[i].Item1);
        }
        return dos.File??throw new InvalidDataException("Campaign writer did not create a file");
    }

    private sealed class ScenarioSnapshot(byte[] ds):IStateWorld
    {
        public void Snapshot(SlotRegs r)=>OriginalCampaignRegions.Snapshot(ds);
    }

    private sealed class ScenarioWriterDos(List<string> calls, byte[]? initial = null):ISaveDos
    {
        public byte[]? File = initial;private bool _open;private int _position;
        public void Int21(DosRegs r,byte[] ds)
        {
            int function=(int)(r.Eax>>8)&255;byte mode=(byte)r.Eax;
            r.Cf=false;
            if(function is 0x3d or 0x3c)
            {
                int end=(int)r.Edx;while(ds[end]!=0)end++;
                string name=Encoding.ASCII.GetString(ds,(int)r.Edx,end-(int)r.Edx);calls.Add((function==0x3d?"O:":"C:")+name);
                if(function==0x3c)File=[];
                if(File is null){r.Eax=2;r.Cf=true;return;}
                _open=true;_position=0;r.Eax=5;return;
            }
            if(!_open||r.Ebx!=5){r.Eax=6;r.Cf=true;return;}
            switch(function)
            {
                case 0x3e:_open=false;return;
                case 0x3f:
                    int count=Math.Min((int)r.Ecx,Math.Max(0,File!.Length-_position));Array.Copy(File,_position,ds,(int)r.Edx,count);_position+=count;r.Eax=(uint)count;return;
                case 0x40:
                    count=(int)r.Ecx;if(_position+count>File!.Length)Array.Resize(ref File,_position+count);
                    Array.Copy(ds,(int)r.Edx,File,_position,count);_position+=count;r.Eax=(uint)count;return;
                case 0x42:
                    int offset=unchecked((int)((r.Ecx&0xffff)<<16|r.Edx&0xffff));
                    int position=checked((mode==0?0:mode==1?_position:File!.Length)+offset);
                    if(position<0){r.Eax=1;r.Cf=true;return;}
                    _position=position;r.Eax=(r.Eax&0xffff0000)|(uint)position&0xffff;r.Edx=(r.Edx&0xffff0000)|(uint)position>>16;return;
                default:throw new InvalidOperationException($"Campaign writer DOS {function:X}");
            }
        }
    }
}
