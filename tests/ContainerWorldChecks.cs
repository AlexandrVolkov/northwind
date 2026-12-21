using Northwind;
using System.Runtime.InteropServices;
using System.Security.Cryptography;
using System.Text.Json;
using Godot;

public partial class TestRunner
{
    private sealed class ContainerClockWorld : StubActionWorld
    {
        public ContainerClockWorld() : base("C115 frame") { }
        public readonly byte[] Data = new byte[65536]; public readonly List<uint> Calls = [];
        public override byte[] Ds => Data;
        public override byte Fs10 { get => Data[16]; set => Data[16] = value; }
        public override byte Fs13D { get => Data[0x13d]; set => Data[0x13d] = value; }
        public override uint Fs17F { get => RevisitU(Data, 0x17f); set => Put32(Data, 0x17f, value); }
        public override void Call(uint address, ActionRegs g) => Calls.Add(address);
    }
    private sealed class ContainerActionWorld(ContainerScriptWorld scripts) : StubActionWorld("C115 phantom actions"), IOrderWorld
    {
        public ActionRegs? Active;
        private readonly OriginalUnitOrders.Globals Orders=new();
        public override byte[] Template=>scripts.Template(scripts.Current[14]);
        public override uint G512 { get=>Orders.G512;set=>Orders.G512=value; }
        public override uint G51A=>Orders.G51A;public override uint G51E=>Orders.G51E;public override byte G522=>Orders.G522;
        public override byte G1C9F { get;set; }
        public override byte[] Ds=>scripts.Clock.Data;
        public void ReleaseRoute()=>throw new InvalidDataException("C115 unexpected active route");
        public (bool Found,uint Eax,uint Ebx,uint Edi) SearchEnemy(byte mode)
        { scripts.GeneralScans++;scripts.Clock.Calls.Add(0xd895);var result=OriginalTargetRules.FindEnemy(scripts.Offset,scripts.Current,Template,mode!=0,scripts);return(result.Target!=0,result.Enemies,result.Others,result.Target); }
        public uint Nearest(byte owner,uint x,uint y)=>0; // no loot; both statistics blocks are zero
        byte[]? IOrderWorld.Resolve(uint reference)=>reference==0?null:scripts.Pool.AsSpan((int)reference,51).ToArray();
        public override uint ArmyTable(byte army) => army == 3 ? 0x330002u : throw new InvalidDataException();
        public override byte[] ObjectAt(uint address) => scripts.Template((byte)((address - 0x330002) / 171));
        public override uint G50E { get; set; }
        public override void Call(uint address, ActionRegs g)
        {
            var r=scripts.Current;
            switch(address)
            {
                case 0x342c1d: Active=g;OriginalObjectScripts.Phantom32Idle(scripts,r);Active=null;return;
                case 0x82c3: OriginalUnitActions.F82C3(this,g,r);return;
                case 0x342c17: OriginalUnitActions.F8273(this,g,r);return;
                case 0x342c61: OriginalUnitActions.F839F(this,g,r);return;
                case 0x342c67: OriginalUnitActions.F878D(this,g,r);return;
                case 0x342c14: g.Al=0;g.Zf=true;return;
                case 0x9e41: g.Al=scripts.Randoms.NextRandomByte();return;
                case 0x8af4: OriginalUnitActions.F8AF4(this,g,r);return;
                case 0x8b37: OriginalUnitActions.F8B37(this,g,r);return;
                case 0x8b4c: OriginalUnitActions.F8B4C(this,g,r);return;
                case 0xb5ab: OriginalUnitActions.FB5AB(this,g,r);return;
                case 0x8c98: r[0x2d]&=15;g.Eax|=255;g.Logic(g.Eax&255,8);return;
            }
            if(address is 0x8d89 or 0x8d3e or 0x8d0b)
            {
                var o=new OrderRegs { Eax=g.Eax,Ebx=g.Ebx,Ecx=g.Ecx,Edx=g.Edx,Edi=g.Edi,Zf=g.Zf };
                if(address==0x8d89)OriginalUnitOrders.Decode(r,o,Orders);else if(address==0x8d3e)OriginalUnitOrders.Scan2(r,o,Orders,this);else OriginalUnitOrders.RequestRange(r,o);
                g.Eax=o.Eax;g.Ebx=o.Ebx;g.Ecx=o.Ecx;g.Edx=o.Edx;g.Edi=o.Edi;g.Zf=o.Zf;return;
            }
            throw new InvalidDataException($"C115 unconnected action {address:X}");
        }
    }
    private sealed class ContainerScriptWorld : StubObjectScriptWorld, IEnemySearchWorld
    {
        public readonly ContainerClockWorld Clock; public readonly byte[][] Owners; public readonly byte[] Pool, Dat;
        public readonly OriginalOccupancyMap Grid = new(32, 32); public readonly uint[] Cells = new uint[1024]; public readonly byte[] Properties = new byte[16];
        public readonly OriginalTerrainCatalog Randoms; public readonly AllocMemory Alloc; public readonly ContainerActionWorld ActionsWorld;
        public byte[] Current = []; public uint Offset; public int Created, Scans, GeneralScans, Removed;public uint? TemporaryMask;
        public ContainerScriptWorld(ContainerClockWorld clock, byte[][] owners, byte[] pool, byte[] dat, byte seed) : base("C115 containers")
        {
            Clock = clock; Owners = owners; Pool = pool; Dat = dat; ActionsWorld = new(this);
            Randoms = new(Properties, GameData.Read<OriginalTerrainData>("res://data/original_terrain.json")) { RandomIndex = seed, SecondaryIndex = (byte)(seed ^ 90) };
            Alloc = new() { Pool = pool, PoolBase = 0x60000, Size = new byte[4][], Hp = new byte[4][], Frame = new ushort[4][], Script = new uint[4][], Flags = new uint[4][], WrkBase = new uint[4] };
            OriginalPoolAllocator.LoadArmy(Alloc, 3, dat, 0x340000);
        }
        public byte[] Template(byte kind) => Dat.AsSpan(2 + kind * 171, 171).ToArray();
        public override byte Tick => Clock.Data[0x19ea]; public override byte ParticipantCount => 2;
        public override void Redraw() => Clock.Calls.Add(0x81d9);
        public override void Vitals()
        {
            OriginalWorkerCycle.Update(Current,Template(Current[14]),Tick,Cells,Properties,Randoms,new VitalsProbe((-1,-1)),new WorkerTargets([],side:32),0x60000+Offset);
        }
        public override void Actions()
        {
            var g = new ActionRegs { Eax = 0x100, Esi = 0x60000 + Offset };
            OriginalUnitActions.F8227(ActionsWorld, g, Current, 0x342bfc, [0x342c1d,0x342c17,0x342c61,0x342c67,0x342c14,0x342c14]);
        }
        public override void Handler(byte slot)
        {
            if (slot != 0xed || ActionsWorld.Active == null) throw new InvalidDataException();
            ActionsWorld.Call(0x82c3,ActionsWorld.Active);
        }
        public override byte Random() => Randoms.NextRandomByte();
        public override void Appearance(byte direction)
        {
            var g = new ActionRegs { Eax = direction }; OriginalUnitActions.FAE3A(ActionsWorld, g, Current);
        }
        public override (bool Found, uint X, uint Y) FreeSpot(byte al, byte ah, byte bl, uint x, uint y)
            { Clock.Calls.Add(0x10ad2); return OriginalCreationPlacement.Search(Randoms.NextRandomByte, Randoms.NextSecondaryByte, 1024, 1024, Template(al), x, y,
                (px,py) => OriginalCreationPlacement.Probe(32,32,Cells,Properties,Grid.Cells,bl,Template(al),px,py,_ => throw new InvalidDataException()).Status); }
        public override (bool Created, byte[]? Object) Create(byte army, byte owner, byte template, byte layer, uint x, uint y)
        {
            Clock.Calls.Add(0xa758); Current.CopyTo(Pool, (int)Offset);
            for (int a = 0; a < 2; a++) { Alloc.First[a] = RevisitU(Owners[a],5); Alloc.End[a] = RevisitU(Owners[a],9); Alloc.Hint[a] = RevisitU(Owners[a],14); }
            var parent = Current; uint parentOffset = Offset; byte[]? child = null;
            var result = OriginalPoolAllocator.Allocate(Alloc,army,owner,template,layer,x,y,0,[4,0,0], (_,_,_,_,at) =>
            {
                Offset = at; Current = Pool.AsSpan((int)at,Template(template)[0]).ToArray(); OriginalObjectScripts.Phantom32(this,Current,0); Current.CopyTo(Pool,(int)at); child=Current;
            });
            Current = parent; Offset = parentOffset;
            for(int a=0;a<2;a++){Put32(Owners[a],5,Alloc.First[a]);Put32(Owners[a],9,Alloc.End[a]);Put32(Owners[a],14,Alloc.Hint[a]);}
            if(result.Ok)Created++;
            return(result.Ok,child);
        }
        private void Footprint(byte[] record,uint reference)
        {
            var t=Template(record[14]);Grid.WriteFootprint(t[3],t[4],record[13],RevisitU(record,4),RevisitU(record,8),reference);
        }
        public override void OccupyRef(uint reference){ Clock.Calls.Add(0x43e5); Footprint(Current,reference); }
        public override void Occupy(byte[] record){ Clock.Calls.Add(0x43e5); Footprint(record,Alloc.Hint[record[3]]); }
        public override void EffectAt(byte army,byte type,byte layer,uint x,uint y)=>Clock.Calls.Add(0x9727);
        public override void Remove(byte[] record)
        {
            Clock.Calls.Add(0x98cc); record.CopyTo(Pool,(int)Offset);int owner=record[3];var p=Owners[owner];var t=Template(record[14]);
            var detached=OriginalSpatialRules.DetachRecord(Grid,Pool,Offset,new(RevisitU(p,5)-0x60000,RevisitU(p,9),RevisitU(p,14)),t[3],t[4],RevisitU(t,0x40),default);
            Put32(p,9,detached.Chain.EndReference);Put32(p,14,detached.Chain.CursorReference);Removed++;
        }
        public override (bool Found,uint Reference) ScanMasked(byte mode,uint mask)
        {
            Clock.Calls.Add(0xd895); Scans++;TemporaryMask=mask;try{var result=OriginalTargetRules.FindEnemy(Offset,Current,Template(Current[14]),false,this);return(result.Target!=0,result.Target);}finally{TemporaryMask=null;}
        }
        byte IEnemySearchWorld.MapWidth=>32; byte IEnemySearchWorld.MapHeight=>32;
        public uint Occupant(int plane,int cell)=>Grid.Cells[plane*1024+cell];
        public (byte[] Record,byte[] Template) Resolve(uint reference){var r=Pool.AsSpan((int)reference,51).ToArray();return(r,Template(r[14]));}
        public uint HostileMask=>TemporaryMask??RevisitU(Owners[Current[3]],0x12); public bool Contact(byte owner)=>Owners[Current[3]][0xb9+owner]!=0;
        public byte TerrainClass(ReadOnlySpan<byte> record)=>0; public void Contacted(FirstContact contact)=>throw new InvalidDataException();
    }
    private void ContainerWorldChecks()
    {
        // the templates of the bundled ARMY__03.DAT (the size 18B7h of the table, then the records of ABh bytes): the check runs without the files of the original
        byte[] dat=[0xb7,0x18,..GameData.Read<TemplatesData>("res://assets/imported/templates.json").Armies["ARMY__03.DAT"].Templates.SelectMany(t=>Convert.FromHexString(t.RawRecordHex))];
        foreach(string path in new[]{"container-world","container-world-wrap","container-world-delayed"})
        { using var fixture=GameData.Read<JsonDocument>($"res://tests/fixtures/{path}.json"); ContainerWorldCase(fixture.RootElement,dat); }
    }
    private void ContainerWorldCase(JsonElement f,byte[] dat)
    {
        var clock=new ContainerClockWorld();var d=clock.Data;var pool=new byte[0x20000];var owners=new[]{new byte[245],new byte[245]};
        var world=new ContainerScriptWorld(clock,owners,pool,dat,f.GetProperty("seed").GetByte());
        int size=dat[2+33*171];var jug=pool.AsSpan(64,size);jug[0]=3;jug[3]=0;jug[13]=1;jug[14]=33;jug[25]=jug[26]=100;jug[20]=0x80;Put32(pool,80,(uint)size);Put32(pool,68,240);Put32(pool,72,240);
        for(int owner=0;owner<2;owner++){int start=owner==0?64:0x10000;Put32(owners[owner],5,(uint)(0x60000+start));Put32(owners[owner],9,(uint)(owner==0?64+size:0x10000));Put32(owners[owner],14,(uint)start);foreach(var(o,v)in new[]{(36,2u),(40,3u),(44,98u),(48,40u)})Put32(owners[owner],o,v);owners[owner][0xb9]=owners[owner][0xba]=4;}
        world.Grid.SetCell(1024+7*32+7,64);d[0x18de]=d[0x18e2]=32;d[0x908e]=0xfc;d[0x1c4f]=2;d[0x19e9]=255;d[0x19ea]=254;Put32(d,0x1ca9,0xfffffffe);Put32(d,0x1cad,0xffffffff);Put32(d,0x19e0,0x350000);
        var step=new OriginalWorldStep(clock,owners,pool);int frame=0,first=-1,firstTrace=-1;
        var effects=new EffectMemory { Base=0x350000,HighWater=0x350000,Pool=new byte[34] };effects.Pool[0]=255;
        void Effects(){OriginalEffectPool.Update(effects,new ActionRegs(),true,(_,_,_,_,_,_)=>throw new InvalidDataException());Put32(d,0x19e0,effects.HighWater);}
        byte[] Template(byte army,byte template)=>army==3?world.Template(template):throw new InvalidDataException();
        OriginalObjectCycle.Template Resolve(byte army,byte template){var t=Template(army,template);return new(0x330002u+171u*template,0x340000+RevisitU(t,59),t[3],t[4]);}
        void Dispatch(OriginalObjectCycle.Update update)
        {
            world.Offset=update.Offset;world.Current=pool.AsSpan((int)update.Offset,Template(pool[update.Offset],pool[update.Offset+14])[0]).ToArray();
            if(world.Current[14]==33)OriginalObjectScripts.JugPhantom(world,world.Current,1);else OriginalObjectScripts.Phantom32(world,world.Current,1);world.Current.CopyTo(pool,(int)update.Offset);
        }
        foreach(var row in f.GetProperty("frames").EnumerateArray())
        {
            if(frame==f.GetProperty("damage").GetInt32())pool[64+25]=0;clock.Calls.Clear();d[0x19e4]=(byte)(frame*2);
            step.Step(Resolve,Dispatch,Template,Effects,()=>throw new InvalidDataException(),()=>clock.Calls.Add(0x9f38));
            d[0x19eb]=world.Randoms.RandomIndex;d[0x19ec]=world.Randoms.SecondaryIndex;
            var output=new List<byte>();output.AddRange(owners[0]);output.AddRange(owners[1]);output.AddRange(pool);output.AddRange(MemoryMarshal.AsBytes(world.Grid.Cells).ToArray());foreach(var field in f.GetProperty("fields").EnumerateArray())output.AddRange(d.AsSpan(field[0].GetInt32(),field[1].GetInt32()).ToArray());
            bool match=Convert.ToHexStringLower(SHA256.HashData(output.ToArray()))==row.GetProperty("sha256").GetString();if(!match&&first<0){first=frame;GD.Print($"C115 first mismatch {frame}: jugHP {pool[89]}, end0 {RevisitU(owners[0],9)}, end1 {RevisitU(owners[1],9)}");
                GD.Print("pool="+(Convert.ToHexStringLower(SHA256.HashData(pool))==row.GetProperty("pool_sha256").GetString())+" owners="+(Convert.ToHexStringLower(SHA256.HashData(owners[0].Concat(owners[1]).ToArray()))==row.GetProperty("participants_sha256").GetString())+" grid="+(Convert.ToHexStringLower(SHA256.HashData(MemoryMarshal.AsBytes(world.Grid.Cells)))==row.GetProperty("occupancy_sha256").GetString()));
                GD.Print("CS counters "+string.Concat(f.GetProperty("fields").EnumerateArray().Select(z=>Convert.ToHexStringLower(d.AsSpan(z[0].GetInt32(),z[1].GetInt32())))));GD.Print("PY counters "+row.GetProperty("counters").GetString());}
            if(!clock.Calls.SequenceEqual(row.GetProperty("trace").EnumerateArray().Select(v=>v.GetUInt32()))&&firstTrace<0){firstTrace=frame;GD.Print("C115 CS trace "+string.Join(",",clock.Calls.Select(v=>v.ToString("X"))));GD.Print("C115 PY trace "+string.Join(",",row.GetProperty("trace").EnumerateArray().Select(v=>v.GetUInt32().ToString("X"))));}
            frame++;
        }
        Check(frame==300&&first<0&&firstTrace<0&&world.Created==1&&world.Removed==1&&world.Scans+world.GeneralScans==f.GetProperty("hits").GetProperty("D895").GetInt32(),$"C115 300 frames: mismatch {first}, created {world.Created}, removed {world.Removed}, searches {world.Scans}, trace mismatch {firstTrace}");
    }
}
