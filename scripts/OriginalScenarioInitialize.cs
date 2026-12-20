using System;
using System.Buffers.Binary;

namespace Northwind;

/// <summary>2480 with separate LE:3/FS regions, existing services and validated object-chain views.</summary>
public static class OriginalScenarioInitialize
{
    public readonly record struct Result(bool DirectionFlag);
    public static Result Empty(byte[] ds, uint l3Base, uint fsBase)
        =>Run(ds,l3Base,fsBase,true);
    public static Result Objects(byte[] ds,uint l3Base,uint fsBase)
        =>Run(ds,l3Base,fsBase,false);
    private static Result Run(byte[] ds,uint l3Base,uint fsBase,bool emptyOnly)
    {
        uint U(int p)=>BinaryPrimitives.ReadUInt32LittleEndian(ds.AsSpan(p));
        for(int n=0;n<ds[0x6c6];n++)
            if(emptyOnly&&U(0x97a+n*245+9)!=U(0x97a+n*245+14)) throw new ArgumentException("Use the object-chain initialization entry",nameof(ds));
        if(ds[0x6c6]==0||(emptyOnly&&ds[0x19e8]==0)) throw new ArgumentException("This entry requires participants and, for Empty, a nonzero wind timer",nameof(ds));
        _=ds.AsSpan(checked((int)l3Base),0xf189);_=ds.AsSpan(checked((int)fsBase),0x1000);
        uint Map(uint a)=>a<=2||a is >=5 and <=8||a==0x12||a==0x4c||a is >=0x3cda and <=0x3cdd||a is 0x9090 or 0x9091?l3Base+a:a;
        var s=new X86State{M=new X86Memory(ds,Map),Df=true};
        s.SegBase[4]=fsBase;
        s.R[4]=X86Memory.StackHigh-256;s.Push(0);
        try
        {
            Execute(s,ds,l3Base);
            return new(s.Df);
        }
        finally{s.M.Flush();}
    }

    internal static void Execute(X86State s,byte[] ds,uint l3Base)
    {
        var previous=s.W;s.W=new Services(ds,l3Base);
        try { OriginalEntryFragments.Run(0x2480,s);OriginalBlockG2481.F2481(s); }
        finally { s.M.Flush();s.W=previous; }
    }

    private sealed class Services(byte[] ds,uint l3Base):IX86World
    {
        private readonly byte[] _l3=new byte[0xf189];
        private uint U(int p)=>BinaryPrimitives.ReadUInt32LittleEndian(ds.AsSpan(p));
        private void Put(int p,uint value)=>BinaryPrimitives.WriteUInt32LittleEndian(ds.AsSpan(p),value);
        public void Call(uint target,X86State s)
        {
            s.M.Flush();ds.AsSpan((int)l3Base,_l3.Length).CopyTo(_l3);
            var world=new MessageWorld(ds,_l3);
            var g=new ActionRegs{Eax=s.R[0],Ecx=s.R[1],Edx=s.R[2],Ebx=s.R[3],Ebp=s.R[5],Esi=s.R[6],Edi=s.R[7],Cf=s.Cf,Zf=s.Zf,Sf=s.Sf,Of=s.Of};
            switch(target)
            {
                case 0xdec8:OriginalUnitActions.FDEC8(world,g);Copy();break;
                case 0xdee4:OriginalUnitActions.FDEE4(world,g);Copy();break;
                case 0x6eb2:OriginalUnitActions.F6EB2(world,g);Copy();break;
                case 0xa6ae:
                    int obj=(int)s.R[6];
                    uint tree=U(0x6ca+ds[obj]*86+0x15+ds[obj+3]*4);
                    OriginalTechRules.Complete(ds.AsSpan((int)tree),g.Ah,g.Al);
                    break;
                case 0x6885:
                    OriginalUnitActions.F6885(world,g,ds.AsSpan((int)s.R[6],0x20).ToArray());Copy();break;
                case 0x1e53a:
                    for(byte n=0;n<ds[0x6c6];n++)
                        OriginalAiRules.Initialize(ds.AsSpan((int)U(0x6ba)+n*0x1a35,0x1a35),ds.AsSpan(0x97a+n*245,245),n,ds[0x1972],_l3.AsSpan(0xed43,9*0x53),Chain(n),U(0x18de),U(0x18e2));
                    break;
                case 0x9e7d:
                    var wind=new WindState{X=(int)U(0x1c8e),Y=(int)U(0x1c92),Direction=ds[0x1c96],AccelerationX=(int)U(0x1c97),AccelerationY=(int)U(0x1c9b)};
                    var random=new OriginalTerrainCatalog(new byte[8],new OriginalTerrainData{PatchMasks=new uint[9],RandomValues=[..ds.AsSpan(0x297e,256)]})
                        {RandomIndex=ds[0x19eb],SecondaryIndex=ds[0x19ec]};
                    OriginalWindRules.Step(ref wind,ds[0x19e8],random.NextRandomByte,random.NextSecondaryByte);
                    ds[0x19eb]=random.RandomIndex;ds[0x19ec]=random.SecondaryIndex;
                    Put(0x1c8e,(uint)wind.X);Put(0x1c92,(uint)wind.Y);ds[0x1c96]=wind.Direction;Put(0x1c97,(uint)wind.AccelerationX);Put(0x1c9b,(uint)wind.AccelerationY);
                    break;
                default:throw new InvalidOperationException($"Initialization call {target:X}");
            }
            _l3.CopyTo(ds,(int)l3Base);
            void Copy(){s.R[0]=g.Eax;s.R[1]=g.Ecx;s.R[2]=g.Edx;s.R[3]=g.Ebx;s.R[5]=g.Ebp;s.R[6]=g.Esi;s.R[7]=g.Edi;s.Cf=g.Cf;s.Zf=g.Zf;s.Sf=g.Sf;s.Of=g.Of;}
        }
        private System.Collections.Generic.IEnumerable<(byte[],byte[])> Chain(byte owner)
        {
            uint at=U(0x6aa)+U(0x97a+owner*245+14),end=U(0x6aa)+U(0x97a+owner*245+9);
            while(at!=end)
            {
                uint length=U((int)at+0x10);
                if(length<0x20||at>end||length>end-at)throw new ArgumentException("Invalid object chain");
                var record=ds.AsSpan((int)at,(int)length).ToArray();
                uint table=U(0x6ce+86*record[0]);
                yield return(record,ds.AsSpan((int)table+171*record[0xe],171).ToArray());
                at+=length;
            }
        }
        public void Int(byte n,X86State s)=>throw new InvalidOperationException("Initialization interrupt");
        public uint In(ushort p,int z,X86State s)=>throw new InvalidOperationException("Initialization IN");
        public void Out(ushort p,int z,uint v,X86State s)=>throw new InvalidOperationException("Initialization OUT");
    }

    private sealed class MessageWorld(byte[] ds,byte[] l3):StubActionWorld("2480 messages")
    {
        public override byte[] Ds=>ds;
        public override byte[] L3=>l3;
        public override uint ArmyTable(byte army)=>BinaryPrimitives.ReadUInt32LittleEndian(ds.AsSpan(0x6ce+86*army));
        public override byte Peek(uint a)=>l3[checked((int)a)];
        public override void Call(uint address,ActionRegs g)
        {
            if(address!=0xe65a)throw new InvalidOperationException($"Initialization message handler {address:X}");
            var s=new X86State();s.R[4]=X86Memory.StackHigh-256;s.Push(0);
            OriginalEntryFragments.Run(address,s);
        }
    }
}
