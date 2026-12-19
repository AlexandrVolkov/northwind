using System;
using System.Collections.Generic;
namespace Northwind;

/// <summary>A world for an object script that uses only a few services of <see cref="IObjectScriptWorld"/>: every member throws unless the subclass gives it, so a service the script was not
/// expected to call shows up as an error instead of a silent default.</summary>
public class StubObjectScriptWorld : IObjectScriptWorld
{
    protected readonly string Script;
    public StubObjectScriptWorld(string script) => Script = script;
    protected T No<T>(string what) => throw new InvalidOperationException($"{Script}: {what} is not driven");
    public virtual void Sound35(uint id) => No<int>("Sound35");
    public virtual (bool Zf, byte Al) Service11(uint eax) => No<(bool Zf, byte Al)>("Service11");
    public virtual byte Random() => No<byte>("Random");
    public virtual byte Random2() => No<byte>("Random2");
    public virtual (uint Count, uint Hostile, byte[]? Object) Area(uint center, uint size) => No<(uint Count, uint Hostile, byte[]? Object)>("Area");
    public virtual byte Tick => No<byte>("Tick");
    public virtual uint Reference(byte[] record) => No<uint>("Reference");
    public virtual uint Claim(uint eax, uint ebx, ushort cx) => No<uint>("Claim");
    public virtual byte Distance(uint x, uint y) => No<byte>("Distance");
    public virtual void Spawn(ushort eax, byte bl, ushort cx, uint edx) => No<int>("Spawn");
    public virtual void Redraw() => No<int>("Redraw");
    public virtual void Remove(byte[] record) => No<int>("Remove");
    public virtual void Vitals() => No<int>("Vitals");
    public virtual void Actions() => No<int>("Actions");
    public virtual void Effect(byte[] record, byte type, byte layer, uint x, uint y) => No<int>("Effect");
    public virtual void Sound(uint id) => No<int>("Sound");
    public virtual byte TemplateByte3 => No<byte>("TemplateByte3");
    public virtual ushort TemplateBase => No<ushort>("TemplateBase");
    public virtual void EffectAt(byte army, byte type, byte layer, uint x, uint y) => No<int>("EffectAt");
    public virtual byte[]? FindObject(byte owner, byte army, byte template, byte skip) => No<byte[]?>("FindObject");
    public virtual void ClearQuestField(byte[] record) => No<int>("ClearQuestField");
    public virtual (bool Zf, byte Al, byte[] Object, uint Reference) ServiceA1() => No<(bool Zf, byte Al, byte[] Object, uint Reference)>("ServiceA1");
    public virtual byte ServiceA9(ushort ax) => No<byte>("ServiceA9");
    public virtual byte[]? ObjectAt(uint reference) => No<byte[]?>("ObjectAt");
    public virtual (bool Zf, uint Flags) Service119(ushort ax) => No<(bool Zf, uint Flags)>("Service119");
    public virtual uint MapWidthPx => No<uint>("MapWidthPx");
    public virtual uint MapHeightPx => No<uint>("MapHeightPx");
    public virtual uint FoundFlags => No<uint>("FoundFlags");
    public virtual (bool Found, byte[]? Object) Scan17B(uint eax, uint ebx, uint ecx, uint edx, uint esi) => No<(bool Found, byte[]? Object)>("Scan17B");
    public virtual void Say143(byte message, byte participant, byte speakerOwner) => No<int>("Say143");
    public virtual void Jump131() => No<int>("Jump131");
    public virtual void Voice() => No<int>("Voice");
    public virtual void Service115() => No<int>("Service115");
    public virtual uint TemplateFlagsOf71() => No<uint>("TemplateFlagsOf71");
    public virtual void Service13E() => No<int>("Service13E");
    public virtual void Service1AF() => No<int>("Service1AF");
    public virtual void Reshape(ushort ax, uint edx) => No<int>("Reshape");
    public virtual bool BuildingDispatch() => No<bool>("BuildingDispatch");
    public virtual void Service25(uint parent, byte bl) => No<int>("Service25");
    public virtual void Service29(byte bl) => No<int>("Service29");
    public virtual bool ServiceA5() => No<bool>("ServiceA5");
    public virtual void ServiceAD(byte al, byte bl) => No<int>("ServiceAD");
    public virtual void LevelExit(byte mode) => No<int>("LevelExit");
    public virtual void Appearance(byte army) => No<int>("Appearance");
    public virtual (bool Found, uint Reference) ScanMasked(byte mode, uint mask) => No<(bool Found, uint Reference)>("ScanMasked");
    public virtual uint QuestField(byte[] record) => No<uint>("QuestField");
    public virtual uint AiStrength(byte owner) => No<uint>("AiStrength");
    public virtual byte ParticipantCount => No<byte>("ParticipantCount");
    public virtual uint TemplateSound => No<uint>("TemplateSound");
    public virtual void OccupyRef(uint reference) => No<int>("OccupyRef");
    public virtual void Handler(byte slot) => No<int>("Handler");
    public virtual bool Service1BF(uint edx) => No<bool>("Service1BF");
    public virtual (bool Found, uint X, uint Y) FreeSpot(byte al, byte ah, byte bl, uint x, uint y) => No<(bool Found, uint X, uint Y)>("FreeSpot");
    public virtual (bool Found, byte Al, byte Ah, byte Bl) Beside(byte al, byte ah) => No<(bool Found, byte Al, byte Ah, byte Bl)>("Beside");
    public virtual (bool Created, byte[]? Object) Create(byte army, byte owner, byte template, byte layer, uint x, uint y) => No<(bool Created, byte[]? Object)>("Create");
    public virtual void Occupy(byte[] record) => No<int>("Occupy");
    public virtual IEnumerable<byte> OwnTemplates(byte[] record) => No<IEnumerable<byte>>("OwnTemplates");
}
