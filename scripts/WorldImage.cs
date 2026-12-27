using System.Collections;
using System.Reflection;
using System.Runtime.CompilerServices;
using System.Runtime.InteropServices;
using Godot;
namespace Northwind;

/// <summary>The image of a whole <see cref="Skirmish"/> in memory (docs/port-saves.md): every field of every object the world can reach, so that a save is loaded at once instead of running its journal again. A tool of the port
/// (the original has the record 0x11 instead); the journal stays in the save as the source of truth.
/// <para>No field is left out silently: a type without a rule stops the writing (<see cref="NotSupportedException"/>) and the save has no image. The shared objects stay shared (a record is the same array for its actor, the pool and the
/// maps by reference). The hash tables keep the places of their entries and of the holes, because the world walks some of them.</para>
/// <para>The image outlives a rebuild of the game: types, fields and methods go by their names, and the image lists the fields of every type it holds (<see cref="Shape"/>). A build that has other fields, other tables (<see cref="Tables"/>) or
/// another <see cref="Format"/> refuses the image (<see cref="Refused"/> says why) and the journal runs again. Two differences are taken: a new rule of <see cref="SkirmishRules"/> (its value for an old save is in the save itself) and a new
/// field marked <see cref="ImageDefaultAttribute"/>. Closures have no lasting names, so the writer does not take them. A save comes from a file, so the reader makes only
/// types of the game and the collections of <see cref="Generic"/>, and delegates only of methods of the game.</para></summary>
public static class WorldImage
{
    private static readonly Module Own = typeof(WorldImage).Module;
    /// <summary>To be raised when the MEANING of a field changes while its name and type stay (the images of the builds before then run their journals). The save of an older build in tests/fixtures (<c>world-image.sav</c>) is checked against its journal.</summary>
    private const int Epoch = 1;
    /// <summary>The format of the image together with the versions of the runtime and of the engine's types (the inside of their collections and structures).</summary>
    public static string Format { get; } = $"image 2.{Epoch}/{System.Environment.Version.Major}.{System.Environment.Version.Minor}/{typeof(Vector2I).Assembly.GetName().Version}/{IntPtr.Size}";
    /// <summary>Why the last image was not taken ("": it was).</summary>
    public static string Refused { get; private set; } = "";
    private sealed class RefusedException(string why) : Exception(why);

    /// <summary>The types from outside the game an image may hold, by their numbers in it: new ones go to the end.</summary>
    private static readonly Type[] Generic =
    [
        typeof(bool), typeof(byte), typeof(sbyte), typeof(short), typeof(ushort), typeof(int), typeof(uint), typeof(long), typeof(ulong), typeof(float), typeof(double), typeof(char), typeof(string), typeof(object),
        typeof(List<>), typeof(Dictionary<,>), typeof(HashSet<>), typeof(Queue<>), typeof(Stack<>), typeof(Nullable<>), typeof(KeyValuePair<,>),
        typeof(ValueTuple<,>), typeof(ValueTuple<,,>), typeof(ValueTuple<,,,>), typeof(ValueTuple<,,,,>), typeof(ValueTuple<,,,,,>), typeof(ValueTuple<,,,,,,>),
        typeof(Action), typeof(Action<>), typeof(Action<,>), typeof(Action<,,>), typeof(Action<,,,>), typeof(Action<,,,,>), typeof(Action<,,,,,>), typeof(Func<>), typeof(Func<,>), typeof(Func<,,>), typeof(Func<,,,>), typeof(Func<,,,,>), typeof(Func<,,,,,>), typeof(Func<,,,,,,>),
        typeof(Vector2), typeof(Vector2I), typeof(Rect2), typeof(Rect2I), typeof(Color), typeof(AStarGrid2D),
    ];
    private static readonly Dictionary<Type, int> GenericIndex = Generic.Select((t, i) => (t, i)).ToDictionary(p => p.t, p => p.i);

    /// <summary>What is not a part of the world: the journal (the save has it), the measurements, the stamp of the clock of the running update.</summary>
    private static readonly HashSet<string> Skipped = ["<Journal>k__BackingField", "<Profile>k__BackingField", "<ProfilePeak>k__BackingField", "_tickStartStamp", "<LoadedFromImage>k__BackingField"];
    /// <summary>What <see cref="Differ"/> does not look at: a list of its own, so that a field left out of the image by mistake is found by the comparison.</summary>
    private static readonly HashSet<string> NotCompared = ["<Journal>k__BackingField", "<Profile>k__BackingField", "<ProfilePeak>k__BackingField", "_tickStartStamp", "<LoadedFromImage>k__BackingField"];

    private const BindingFlags Instance = BindingFlags.Instance | BindingFlags.Public | BindingFlags.NonPublic | BindingFlags.DeclaredOnly;
    private static readonly Dictionary<Type, FieldInfo[]> FieldCache = [];
    private static FieldInfo[] Fields(Type type)
    {
        if (FieldCache.TryGetValue(type, out var known)) return known;
        var chain = new List<Type>(); for (Type? t = type; t != null && t != typeof(object) && t != typeof(ValueType); t = t.BaseType) chain.Insert(0, t);
        return FieldCache[type] = [.. chain.SelectMany(t => t.GetFields(Instance).Where(f => f.GetCustomAttribute<ImageSkipAttribute>() == null).OrderBy(f => f.MetadataToken))];
    }
    /// <summary>A type as the images name it: without the versions of the libraries.</summary>
    private static string NameOf(Type type) => type.IsArray ? $"{NameOf(type.GetElementType()!)}[{new string(',', type.GetArrayRank() - 1)}]"
        : type.IsConstructedGenericType ? $"{type.GetGenericTypeDefinition().FullName}<{string.Join(",", type.GetGenericArguments().Select(NameOf))}>" : type.FullName ?? type.Name;
    private static string Signature(MethodInfo method) => $"{NameOf(method.ReturnType)}({string.Join(",", method.GetParameters().Select(p => NameOf(p.ParameterType)))}){(method.IsStatic ? " static" : "")}";
    private static bool Rules(Type type) => type == typeof(SkirmishRules);
    private static bool InImage(Type type, FieldInfo field) => type != typeof(Skirmish) || !Skipped.Contains(field.Name);
    /// <summary>What an image says about a type of the game: its kind (with the size of a structure that is written as raw bytes) and its fields with their types, or the names of an enumeration with their values.</summary>
    private static (string Kind, (string Name, string Type)[] Parts) Shape(Type type)
    {
        if (type.IsEnum) return ($"enum {NameOf(Enum.GetUnderlyingType(type))}", [.. Enum.GetNames(type).Select(n => (n, Convert.ToDecimal(Enum.Parse(type, n)).ToString(System.Globalization.CultureInfo.InvariantCulture)))]);
        return (type.IsValueType ? $"struct {Blit(type)}" : "class", [.. Fields(type).Where(f => InImage(type, f)).Select(f => (FieldName(type, f), NameOf(f.FieldType)))]);
    }
    private static string FieldName(Type type, FieldInfo field) => field.DeclaringType == type ? field.Name : $"{field.DeclaringType!.Name}/{field.Name}";
    /// <summary>The types of the game behind <paramref name="types"/>: themselves, the elements of the arrays, the arguments of the collections and the structures and enumerations in the fields (a class is named by its objects).</summary>
    private static List<Type> OwnTypes(IEnumerable<Type> types)
    {
        var found = new List<Type>(); var seen = new HashSet<Type>(); foreach (var type in types) Visit(type); return found;
        void Visit(Type type)
        {
            if (!seen.Add(type)) return;
            if (type.IsArray) { Visit(type.GetElementType()!); return; }
            if (type.IsConstructedGenericType) foreach (var a in type.GetGenericArguments()) Visit(a);
            if (type.Module != Own) { if (type.IsValueType && !type.IsPrimitive && !type.IsEnum) foreach (var f in Fields(type)) if (f.FieldType.IsValueType) Visit(f.FieldType); return; }
            found.Add(type); if (!type.IsEnum) foreach (var f in Fields(type)) if (InImage(type, f) && f.FieldType.IsValueType) Visit(f.FieldType);
        }
    }
    private static FieldInfo Inside(Type type, string name) => type.GetField(name, Instance) ?? throw new NotSupportedException($"{type} has no {name}");
    private static bool Is(Type type, Type generic) => type.IsGenericType && type.GetGenericTypeDefinition() == generic;
    private static bool Table(Type type) => Is(type, typeof(Dictionary<,>)) || Is(type, typeof(HashSet<>));
    private static bool Sequence(Type type) => Is(type, typeof(List<>)) || Is(type, typeof(Queue<>)) || Is(type, typeof(Stack<>));

    private static readonly Dictionary<Type, int> BlitCache = [];
    /// <summary>The bytes of an element of an array that holds no references; 0: it does.</summary>
    private static int Blit(Type element)
    {
        if (BlitCache.TryGetValue(element, out int size)) return size;
        size = (int)typeof(WorldImage).GetMethod(nameof(SizeOf), BindingFlags.Static | BindingFlags.NonPublic)!.MakeGenericMethod(element).Invoke(null, null)!;
        return BlitCache[element] = size;
    }
    private static int SizeOf<T>() => RuntimeHelpers.IsReferenceOrContainsReferences<T>() ? 0 : Unsafe.SizeOf<T>();
    private static Span<byte> Bytes(Array array, int count, int size) => MemoryMarshal.CreateSpan(ref MemoryMarshal.GetArrayDataReference(array), checked(count * size));

    /// <summary>The one empty array of a type ([] in the program): all the empty ones are the same object.</summary>
    private static Array Empty(Type element) => (Array)typeof(Array).GetMethod(nameof(Array.Empty))!.MakeGenericMethod(element).Invoke(null, null)!;
    private static int[] Place(Array array, int i) => array.Rank == 1 ? [i] : [i / array.GetLength(1), i % array.GetLength(1)];

    private enum Head : byte { Plain, Text, Array, Table, Delegate, Grid, Outside }
    private enum Comparer : byte { Default, Reference, Ordinal }

    /// <summary>What the world shares with the game: the one <see cref="SkirmishActor.Nobody"/> (known by its reference) and the objects of <paramref name="templates"/> (the tables of the armies, never written by the game), in a fixed order: an image names them by their number.</summary>
    private static List<object> Outside(TemplatesData templates)
    {
        var list = new List<object> { SkirmishActor.Nobody, templates, templates.Armies };
        foreach (var army in templates.Armies.OrderBy(a => a.Key, StringComparer.Ordinal)) { list.Add(army.Value); list.Add(army.Value.Templates); list.AddRange(army.Value.Templates); }
        return list;
    }

    /// <summary>The files the world is made from: their contents lie in the image, so a build with other ones has to run the journal.</summary>
    private static readonly string[] DataFiles = ["line_neighbors", "original_ai", "original_diplomacy", "original_effect_types", "original_episodes", "original_items", "original_producers", "original_production", "original_tech", "original_terrain", "original_wrk_init"];
    private static readonly Dictionary<string, byte[]> Sums = [];
    private static byte[] SumOf(string path) => Sums.TryGetValue(path, out var sum) ? sum : Sums[path] = System.Security.Cryptography.SHA256.HashData(Godot.FileAccess.GetFileAsBytes(path));
    /// <summary>The sum of the tables of the armies (the image names their entries by numbers), of the data files and of the files of the current map.</summary>
    private static byte[] Tables(TemplatesData templates) => System.Security.Cryptography.SHA256.HashData([.. System.Security.Cryptography.SHA256.HashData(System.Text.Json.JsonSerializer.SerializeToUtf8Bytes(templates)),
        .. DataFiles.SelectMany(name => SumOf($"res://data/{name}.json")), .. SumOf(MapAssets.Path("map.json")), .. SumOf(MapAssets.Path("scenario.json"))]);
    /// <summary>The image: the format, the sum of the tables, the sum of what follows, then the types with their shapes, the objects, the calls and the bodies.</summary>
    public static byte[] Write(Skirmish battle)
    {
        byte[] world = new Writer(battle.TemplatesOfWorld, false, []).Run(battle); using var all = new System.IO.MemoryStream(world.Length + 0x100); using var w = new System.IO.BinaryWriter(all);
        w.Write(Format); w.Write(Tables(battle.TemplatesOfWorld)); w.Write(System.Security.Cryptography.SHA256.HashData(world)); w.Write(world); w.Flush(); return all.ToArray();
    }
    /// <summary>What a world that has run its journal again has different from the one that was played, and what does not act on the world: the rest of the time of the frame and the limits of the frame (they decide how the updates fall into the
    /// frames of the screen) and the place the player looks at (the craters it kept from healing are in the save, <see cref="Skirmish.HealKept"/>).</summary>
    public static readonly string[] OfReplay = ["_accumulator", "<FrameBudgetMs>k__BackingField", "<SearchTimeLimitMs>k__BackingField", "<ViewCorner>k__BackingField"];
    /// <summary>The first difference between two worlds, as the way to it from the battle ("" when they are the same); <paramref name="without"/>: the fields of the battle that are not looked at.</summary>
    public static string Differ(Skirmish a, Skirmish b, params string[] without)
    {
        var first = new Writer(a.TemplatesOfWorld, true, without); var second = new Writer(b.TemplatesOfWorld, true, without); byte[] x = first.Run(a), y = second.Run(b);
        return x.AsSpan().SequenceEqual(y) ? "" : first.Against(second);
    }
    /// <summary>The objects of the world that are also the values of static fields of the game (for the test: such an object needs a place in <see cref="Outside"/> when it is known by its reference).</summary>
    public static List<string> SharedWithStatics(Skirmish battle)
    {
        var writer = new Writer(battle.TemplatesOfWorld, true, []); writer.Run(battle); var found = new List<string>();
        foreach (var type in Own.GetTypes().Where(t => !t.ContainsGenericParameters))
            foreach (var field in type.GetFields(BindingFlags.Static | BindingFlags.Public | BindingFlags.NonPublic | BindingFlags.DeclaredOnly).Where(f => !f.IsLiteral && !f.FieldType.IsValueType && f.FieldType != typeof(string)))
                if (field.GetValue(null) is { } value && value is not Array { Length: 0 } && writer.WayTo(value) is { } way) found.Add($"{type.FullName}.{field.Name}: {way}");
        return found;
    }
    /// <summary>The world of the image, or null when a build with other fields or tables has written it (<see cref="Refused"/>). <paramref name="rules"/>: the rules of the save, for those that are newer than the image.</summary>
    public static Skirmish? Read(byte[] image, TemplatesData templates, SkirmishRules? rules = null)
    {
        if (rules?.Grades == true) Skirmish.LightenChurch(templates);   // the tables as the world of these rules has them
        Refused = ""; try { return new Reader(image, templates, rules).Run(); } catch (RefusedException e) { Refused = e.Message; return null; }
    }

    private sealed class Writer(TemplatesData templates, bool trace, string[] without)
    {
        private readonly System.IO.MemoryStream _headStream = new(), _callStream = new(), _bodyStream = new();
        private System.IO.BinaryWriter _head = null!, _calls = null!, _body = null!;
        private readonly Dictionary<object, int> _ids = new(ReferenceEqualityComparer.Instance);
        private readonly List<object> _objects = []; private readonly Dictionary<string, int> _texts = [];
        private readonly Dictionary<Type, int> _types = []; private readonly List<Type> _typeList = [];
        // for Differ: the way to every object and the values in the order they are written
        private readonly List<string> _ways = []; private readonly List<(string Way, int At)> _marks = []; private string _way = "battle";

        public byte[] Run(Skirmish battle)
        {
            _head = new(_headStream, System.Text.Encoding.Unicode); _calls = new(_callStream); _body = new(_bodyStream);
            foreach (var known in WorldImage.Outside(templates)) { _ids[known] = _objects.Count; _objects.Add(known); _ways.Add("templates"); _head.Write((byte)Head.Outside); }
            Id(battle);
            for (int i = 0; i < _objects.Count; i++) { _way = _ways[i]; if (_ids.Count > 0 && !Known(i)) Body(_objects[i]); }
            using var all = new System.IO.MemoryStream(); using var w = new System.IO.BinaryWriter(all);
            w.Write(_typeList.Count); foreach (var type in _typeList) TypeName(w, type);
            var own = OwnTypes(_typeList); w.Write(own.Count);
            foreach (var type in own) { var (kind, parts) = Shape(type); w.Write(type.FullName!); w.Write(kind); w.Write(parts.Length); foreach (var (name, of) in parts) { w.Write(name); w.Write(of); } }
            _head.Flush(); _calls.Flush(); _body.Flush(); w.Write(_objects.Count); w.Write((int)_headStream.Length); w.Write((int)_callStream.Length); w.Write(_headStream.GetBuffer(), 0, (int)_headStream.Length);
            w.Write(_callStream.GetBuffer(), 0, (int)_callStream.Length); w.Write(_bodyStream.GetBuffer(), 0, (int)_bodyStream.Length);
            return all.ToArray();
        }
        private int _outside = -1;
        private bool Known(int i) { if (_outside < 0) _outside = WorldImage.Outside(templates).Count; return i < _outside; }

        private int TypeId(Type type)
        {
            if (_types.TryGetValue(type, out int id)) return id;
            Allowed(type); _types[type] = id = _typeList.Count; _typeList.Add(type); return id;
        }
        private void Allowed(Type type)
        {
            if (type.IsArray && (type.IsSZArray || type.GetArrayRank() == 2)) { Allowed(type.GetElementType()!); return; }
            if (type.IsConstructedGenericType) { foreach (var a in type.GetGenericArguments()) Allowed(a); type = type.GetGenericTypeDefinition(); }
            if (type.IsArray || type.Module != Own && !GenericIndex.ContainsKey(type) || typeof(GodotObject).IsAssignableFrom(type) && type != typeof(AStarGrid2D)) throw new NotSupportedException($"{_way}: no rule for the type {type}");
            if (type.Name.Contains('<')) throw new NotSupportedException($"{_way}: a closure has no lasting name ({type}): make it a named method");
        }
        private static void TypeName(System.IO.BinaryWriter w, Type type)
        {
            if (type.IsArray) { w.Write((byte)(type.IsSZArray ? 2 : 2 + type.GetArrayRank())); TypeName(w, type.GetElementType()!); return; }   // 2: a plain array; 4: of two dimensions
            var plain = type.IsConstructedGenericType ? type.GetGenericTypeDefinition() : type;
            if (plain.Module == Own) { w.Write((byte)0); w.Write(plain.FullName!); } else { w.Write((byte)1); w.Write(GenericIndex[plain]); }
            if (type.IsConstructedGenericType) foreach (var a in type.GetGenericArguments()) TypeName(w, a);
        }

        private int Id(object? value)
        {
            if (value is null) return 0;
            if (value is Delegate call && Listeners(call) is var kept && !ReferenceEquals(kept, call)) { if (kept == null) return 0; value = kept; }
            if (value is Array { Length: 0, Rank: 1 }) value = Empty(value.GetType().GetElementType()!);
            int id; if (value is string same) { if (_texts.TryGetValue(same, out id)) return id + 1; _texts[same] = _objects.Count; }   // the texts by their letters: the literals of the program are one object, those of a read world are not
            else if (_ids.TryGetValue(value, out id)) return id + 1;
            _ids[value] = id = _objects.Count; _objects.Add(value); _ways.Add(trace ? _way : ""); var type = value.GetType();
            switch (value)
            {
                case string text: _head.Write((byte)Head.Text); _head.Write(text); break;
                case Array array: _head.Write((byte)Head.Array); _head.Write(TypeId(type)); for (int d = 0; d < array.Rank; d++) _head.Write(array.GetLength(d)); break;
                case Delegate one:
                    _head.Write((byte)Head.Delegate); _head.Write(TypeId(type)); var calls = one.GetInvocationList(); _head.Write(calls.Length);
                    foreach (var c in calls)
                    {
                        if (c.Method.Module != Own || c.Method.IsGenericMethod || c.Method.DeclaringType is not { } holder) throw new NotSupportedException($"{_way}: no rule for the call {c.Method}");
                        if (c.Method.Name.Contains('<')) throw new NotSupportedException($"{_way}: a closure has no lasting name ({holder}.{c.Method.Name}): make it a named method");
                        _head.Write(TypeId(holder)); _head.Write(c.Method.Name); _head.Write(Signature(c.Method));
                    }
                    break;
                case AStarGrid2D: _head.Write((byte)Head.Grid); break;
                default:
                    if (Table(type)) { _head.Write((byte)Head.Table); _head.Write(TypeId(type)); _head.Write((byte)ComparerOf(value, type)); }
                    else if (type.IsPrimitive || type.IsEnum) throw new NotSupportedException($"{_way}: no rule for a boxed {type}");
                    else { _head.Write((byte)Head.Plain); _head.Write(TypeId(type)); }
                    break;
            }
            return id + 1;
        }
        /// <summary>The listeners outside the world (the scene) are not a part of it: the game subscribes them again (BeginBattle).</summary>
        private static Delegate? Listeners(Delegate call)
        {
            var calls = call.GetInvocationList(); if (!calls.Any(c => c.Target is GodotObject)) return call;
            return Delegate.Combine([.. calls.Where(c => c.Target is not GodotObject)]);
        }
        private Comparer ComparerOf(object table, Type type)
        {
            object? comparer = type.GetProperty("Comparer")!.GetValue(table); var key = type.GetGenericArguments()[0];
            if (comparer is ReferenceEqualityComparer) return Comparer.Reference;
            if (key == typeof(string) && ReferenceEquals(comparer, StringComparer.Ordinal)) return Comparer.Ordinal;
            if (ReferenceEquals(comparer, typeof(EqualityComparer<>).MakeGenericType(key).GetProperty("Default")!.GetValue(null))) return Comparer.Default;
            throw new NotSupportedException($"{_way}: no rule for the comparer {comparer}");
        }
        private void Ref(object? value) => _body.Write7BitEncodedInt(Id(value));

        private void Body(object value)
        {
            var type = value.GetType(); string way = _way;
            switch (value)
            {
                case string: return;
                case Array array: Items(array, array.Length); return;
                case Delegate one: foreach (var c in one.GetInvocationList()) _calls.Write7BitEncodedInt(Id(c.Target)); return;   // apart from the bodies: the reader makes the calls before any field that holds them
                case AStarGrid2D grid: Grid(grid); return;
            }
            if (Table(type)) { TableBody(value, type); return; }
            if (Sequence(type))
            {
                var items = (Array)type.GetMethod("ToArray")!.Invoke(value, null)!; if (Is(type, typeof(Stack<>))) Array.Reverse(items);
                _body.Write(items.Length); Items(items, items.Length); return;
            }
            if (type.Module != Own && !type.IsValueType && type != typeof(object)) throw new NotSupportedException($"{_way}: no rule for {type}");
            foreach (var field in Fields(type)) { if (value is Skirmish && ((trace ? NotCompared : Skipped).Contains(field.Name) || without.Contains(field.Name))) continue; _way = trace ? $"{way}.{field.Name}" : way; Value(field.FieldType, field.GetValue(value)); }
        }
        private void Mark() { if (trace) _marks.Add((_way, (int)_bodyStream.Position)); }
        private void Items(Array array, int count)
        {
            var element = array.GetType().GetElementType()!; string way = _way;
            if (Blit(element) is > 0 and var size) { Mark(); _body.Write(Bytes(array, count, size)); return; }
            for (int i = 0; i < count; i++) { if (trace) _way = $"{way}[{i}]"; Value(element, array.GetValue(Place(array, i))); }
        }
        private void Value(Type type, object? value)
        {
            Mark();
            if (!type.IsValueType) { Ref(value); return; }
            if (type.IsEnum) { type = Enum.GetUnderlyingType(type); value = Convert.ChangeType(value, type); }
            switch (value)
            {
                case null: _body.Write(false); return;   // an empty Nullable
                case bool v: _body.Write(v); return; case byte v: _body.Write(v); return; case sbyte v: _body.Write(v); return; case short v: _body.Write(v); return; case ushort v: _body.Write(v); return;
                case int v: _body.Write(v); return; case uint v: _body.Write(v); return; case long v: _body.Write(v); return; case ulong v: _body.Write(v); return;
                case float v: _body.Write(v); return; case double v: _body.Write(v); return; case char v: _body.Write((ushort)v); return;
            }
            if (Nullable.GetUnderlyingType(type) is { } inner) { _body.Write(true); Value(inner, value); return; }
            Allowed(type); string way = _way; foreach (var field in Fields(type)) { if (trace) _way = $"{way}.{field.Name}"; Value(field.FieldType, field.GetValue(value)); }
        }
        private void TableBody(object table, Type type)
        {
            var arguments = type.GetGenericArguments(); int count = (int)Inside(type, "_count").GetValue(table)!, holes = (int)Inside(type, "_freeCount").GetValue(table)!; string way = _way;
            var entries = (Array?)Inside(type, "_entries").GetValue(table);
            _body.Write(count); _body.Write(holes); _body.Write(holes > 0 ? (int)Inside(type, "_freeList").GetValue(table)! : -1);
            if (count == 0) return;
            var layout = new Entry(entries!.GetType().GetElementType()!);
            for (int i = 0; i < count; i++)
            {
                var entry = entries.GetValue(i)!; int next = (int)layout.Next.GetValue(entry)!;
                if (holes > 0) { bool live = next >= -1; _body.Write(live); if (!live) { _body.Write(next); continue; } }
                if (trace) _way = $"{way}[#{i}]"; Value(arguments[0], layout.Key.GetValue(entry)); if (layout.Value != null) { if (trace) _way = $"{way}[{layout.Key.GetValue(entry)}]"; Value(arguments[1], layout.Value.GetValue(entry)); }
            }
        }
        private void Grid(AStarGrid2D grid)
        {
            Mark(); int width = grid.Region.Size.X, height = grid.Region.Size.Y; _body.Write(width); _body.Write(height); var solid = new byte[(width * height + 7) / 8];
            for (int i = 0; i < width * height; i++)
            {
                var cell = new Vector2I(i % width, i / width); if (grid.IsPointSolid(cell)) solid[i >> 3] |= (byte)(1 << (i & 7));
            }
            _body.Write(solid);
        }

        public string? WayTo(object value) => _ids.TryGetValue(value, out int id) && !Known(id) ? _ways[id] : null;
        public string Against(Writer other)
        {
            byte[] a = _bodyStream.ToArray(), b = other._bodyStream.ToArray(); int at = a.AsSpan().CommonPrefixLength(b);
            string Way(Writer w) => w._marks.LastOrDefault(m => m.At <= at).Way ?? "?";
            if (at == a.Length && at == b.Length) return "the types, the kinds of the objects or the calls";
            string first = Way(this), second = Way(other);
            return $"{first}{(first == second ? "" : $" / {second}")} (byte {at} of {a.Length}/{b.Length}, objects {_objects.Count}/{other._objects.Count})";
        }
    }

    /// <summary>The fields of an entry of the hash tables of the runtime.</summary>
    private sealed class Entry(Type type)
    {
        private static FieldInfo Field(Type type, params string[] names) => names.Select(n => type.GetField(n, Instance)).FirstOrDefault(f => f != null) ?? throw new NotSupportedException($"{type} has no {names[0]}");
        public readonly FieldInfo Next = Field(type, "next", "Next"), Hash = Field(type, "hashCode", "HashCode"), Key = type.DeclaringType!.Name.StartsWith("HashSet") ? Field(type, "Value", "value") : Field(type, "key");
        public readonly FieldInfo? Value = type.DeclaringType!.Name.StartsWith("HashSet") ? null : Field(type, "value");
    }

    private sealed class Reader(byte[] image, TemplatesData templates, SkirmishRules? rules)
    {
        /// <summary>The fields of the types of the game in the order of the image, and those the image does not have.</summary>
        private readonly Dictionary<Type, FieldInfo[]> _fields = [], _later = [];
        private FieldInfo[] FieldsOf(Type type) => _fields.TryGetValue(type, out var known) ? known : type.Module == Own ? throw new System.IO.InvalidDataException($"the image does not describe {type}") : Fields(type);
        /// <summary>The types of the image against those of this build: everything has to be the same but the places of the fields of a class, new names of an enumeration, new rules and the new fields that say themselves what an older image means.</summary>
        private void Shapes(System.IO.BinaryReader r)
        {
            for (int n = Count(r.ReadInt32()); n > 0; n--)
            {
                string name = r.ReadString(), kind = r.ReadString(); var parts = new (string Name, string Type)[Count(r.ReadInt32())]; for (int i = 0; i < parts.Length; i++) parts[i] = (r.ReadString(), r.ReadString());
                var type = Own.Assembly.GetType(name) ?? throw new RefusedException($"there is no {name}"); var now = Shape(type);
                if (now.Kind != kind) throw new RefusedException($"{name}: {kind}, now {now.Kind}");
                foreach (var part in parts) if (!now.Parts.Contains(part)) throw new RefusedException($"{name}.{part.Name} ({part.Type}) is gone or another one");
                if (type.IsEnum) continue;
                if (type.IsValueType && !now.Parts.SequenceEqual(parts)) throw new RefusedException($"{name} has another layout");
                var fields = Fields(type).Where(f => InImage(type, f)).ToDictionary(f => FieldName(type, f)); _fields[type] = [.. parts.Select(p => fields[p.Name])];
                var later = fields.Where(f => !parts.Any(p => p.Name == f.Key)).Select(f => f.Value).ToArray(); if (later.Length > 0) _later[type] = later;
                foreach (var field in later) if (!(Rules(type) && rules != null) && field.GetCustomAttribute<ImageDefaultAttribute>() == null) throw new RefusedException($"{name}.{field.Name} is new");
            }
        }
        private void Later(object value, FieldInfo[] fields)
        {
            foreach (var field in fields)
            {
                if (Rules(field.DeclaringType!)) field.SetValue(value, field.GetValue(rules));
                else if (field.GetCustomAttribute<ImageDefaultAttribute>()!.Empty) field.SetValue(value, Table(field.FieldType) && field.FieldType.GetGenericArguments()[0].IsArray
                    ? Activator.CreateInstance(field.FieldType, ReferenceEqualityComparer.Instance) : Activator.CreateInstance(field.FieldType));
            }
        }
        private System.IO.BinaryReader _head = null!, _calls = null!, _body = null!;
        private object[] _objects = []; private Type[] _types = [];

        public Skirmish? Run()
        {
            using var stream = new System.IO.MemoryStream(image); using var r = new System.IO.BinaryReader(stream);
            if (r.ReadString() != Format) throw new RefusedException("another format");
            if (!r.ReadBytes(32).AsSpan().SequenceEqual(Tables(templates))) throw new RefusedException("other tables of the armies, data files or files of the map");
            var sum = r.ReadBytes(32); if (!System.Security.Cryptography.SHA256.HashData(image.AsSpan((int)stream.Position)).AsSpan().SequenceEqual(sum)) throw new System.IO.InvalidDataException("the sum of the image does not agree");
            _types = new Type[Count(r.ReadInt32())]; for (int i = 0; i < _types.Length; i++) _types[i] = TypeOf(r);
            Shapes(r);
            _objects = new object[Count(r.ReadInt32())]; int heads = Count(r.ReadInt32()), targets = Count(r.ReadInt32()), at = (int)stream.Position;
            _head = new(new System.IO.MemoryStream(image, at, heads), System.Text.Encoding.Unicode); _calls = new(new System.IO.MemoryStream(image, at + heads, targets)); _body = new(new System.IO.MemoryStream(image, at + heads + targets, image.Length - at - heads - targets));
            var outside = WorldImage.Outside(templates); var kinds = new Head[_objects.Length]; var calls = new List<(int Index, Type Type, (Type Holder, MethodInfo Method)[] Calls)>(); var tables = new List<Action>(); int known = 0;
            for (int i = 0; i < _objects.Length; i++)
            {
                switch (kinds[i] = (Head)_head.ReadByte())
                {
                    case Head.Outside: _objects[i] = outside[known++]; break;
                    case Head.Text: _objects[i] = _head.ReadString(); break;
                    case Head.Array: { var type = _types[_head.ReadInt32()]; var sizes = new int[type.GetArrayRank()]; long all = 1; for (int d = 0; d < sizes.Length; d++) all *= sizes[d] = Count(_head.ReadInt32());
                        if (all > image.Length * 8L) throw new System.IO.InvalidDataException("a wrong length in the image"); _objects[i] = sizes is [0] ? Empty(type.GetElementType()!) : Array.CreateInstance(type.GetElementType()!, sizes); break; }
                    case Head.Delegate: { var type = _types[_head.ReadInt32()]; var list = new (Type, MethodInfo)[Count(_head.ReadInt32())]; for (int k = 0; k < list.Length; k++) { var holder = _types[_head.ReadInt32()]; list[k] = (holder, MethodOf(holder, _head.ReadString(), _head.ReadString())); } calls.Add((i, type, list)); break; }
                    case Head.Grid: _objects[i] = new AStarGrid2D(); break;
                    case Head.Table:
                    {
                        var type = _types[_head.ReadInt32()]; var key = type.GetGenericArguments()[0]; if (!Table(type)) throw new System.IO.InvalidDataException("not a table");
                        object? comparer = (Comparer)_head.ReadByte() switch { Comparer.Reference => ReferenceEqualityComparer.Instance, Comparer.Ordinal => StringComparer.Ordinal, _ => null };
                        _objects[i] = comparer == null ? Activator.CreateInstance(type)! : type.GetConstructor([typeof(IEqualityComparer<>).MakeGenericType(key)])!.Invoke([comparer]); break;
                    }
                    case Head.Plain: { var type = _types[_head.ReadInt32()]; _objects[i] = Sequence(type) ? Activator.CreateInstance(type)! : RuntimeHelpers.GetUninitializedObject(type); break; }
                    default: throw new System.IO.InvalidDataException("an unknown object in the image");
                }
            }
            if (known != outside.Count) throw new System.IO.InvalidDataException("the tables of the armies are not those of the image");
            foreach (var (index, type, list) in calls)
                _objects[index] = Delegate.Combine([.. list.Select(c =>
                {
                    int target = _calls.Read7BitEncodedInt(); return Delegate.CreateDelegate(type, Object(target), c.Method);
                })])!;
            for (int i = 0; i < _objects.Length; i++) if (kinds[i] is not (Head.Outside or Head.Text or Head.Delegate)) Body(_objects[i], kinds[i], tables);
            foreach (var fill in tables) fill();   // the keys are whole by now
            var battle = (Skirmish)_objects[outside.Count];
            foreach (string name in Skipped) { var field = Inside(typeof(Skirmish), name); if (!field.FieldType.IsValueType) field.SetValue(battle, Activator.CreateInstance(field.FieldType)); }
            return battle;
        }
        private int Count(int n) => n >= 0 && n <= image.Length * 8L ? n : throw new System.IO.InvalidDataException("a wrong length in the image");

        private static MethodInfo MethodOf(Type holder, string name, string signature) => holder.Module != Own ? throw new System.IO.InvalidDataException("a wrong call in the image")
            : holder.GetMethods(Instance | BindingFlags.Static).SingleOrDefault(m => m.Name == name && !m.IsGenericMethod && Signature(m) == signature) ?? throw new RefusedException($"there is no {holder}.{name} {signature}");
        private static Type TypeOf(System.IO.BinaryReader r)
        {
            byte kind = r.ReadByte(); if (kind >= 2) return kind == 2 ? TypeOf(r).MakeArrayType() : TypeOf(r).MakeArrayType(kind - 2);
            Type type; if (kind == 0) { string name = r.ReadString(); type = Own.Assembly.GetType(name) ?? throw new RefusedException($"there is no {name}"); } else type = Generic[r.ReadInt32()];
            if (typeof(GodotObject).IsAssignableFrom(type) && type != typeof(AStarGrid2D)) throw new System.IO.InvalidDataException("a type an image does not hold");
            return type.IsGenericTypeDefinition ? type.MakeGenericType([.. type.GetGenericArguments().Select(_ => TypeOf(r))]) : type;
        }

        private void Body(object value, Head kind, List<Action> tables)
        {
            var own = value.GetType();
            switch (kind)
            {
                case Head.Array: Items((Array)value); return;
                case Head.Grid: Grid((AStarGrid2D)value); return;
                case Head.Table: TableBody(value, own, tables); return;
            }
            if (Sequence(own))
            {
                var items = Array.CreateInstance(own.GetGenericArguments()[0], Count(_body.ReadInt32())); Items(items);
                var add = own.GetMethod(Is(own, typeof(List<>)) ? "AddRange" : Is(own, typeof(Queue<>)) ? "Enqueue" : "Push")!;
                if (Is(own, typeof(List<>))) add.Invoke(value, [items]); else foreach (var item in items) add.Invoke(value, [item]);
                return;
            }
            foreach (var field in FieldsOf(own)) field.SetValue(value, Value(field.FieldType));
            if (_later.TryGetValue(own, out var later)) Later(value, later);
        }
        private object? Object(int id) => id == 0 ? null : _objects[id - 1] ?? throw new System.IO.InvalidDataException("an object of the image is used before it is made");
        private void Items(Array array)
        {
            var element = array.GetType().GetElementType()!;
            if (Blit(element) is > 0 and var size) { var into = Bytes(array, array.Length, size); if (_body.Read(into) != into.Length) throw new System.IO.EndOfStreamException(); return; }
            for (int i = 0; i < array.Length; i++) array.SetValue(Value(element), Place(array, i));
        }
        private object? Value(Type type)
        {
            if (!type.IsValueType) return Object(_body.Read7BitEncodedInt());
            if (type.IsEnum) return Enum.ToObject(type, Value(Enum.GetUnderlyingType(type))!);
            switch (Type.GetTypeCode(type))
            {
                case TypeCode.Boolean: return _body.ReadBoolean(); case TypeCode.Byte: return _body.ReadByte(); case TypeCode.SByte: return _body.ReadSByte(); case TypeCode.Int16: return _body.ReadInt16(); case TypeCode.UInt16: return _body.ReadUInt16();
                case TypeCode.Int32: return _body.ReadInt32(); case TypeCode.UInt32: return _body.ReadUInt32(); case TypeCode.Int64: return _body.ReadInt64(); case TypeCode.UInt64: return _body.ReadUInt64();
                case TypeCode.Single: return _body.ReadSingle(); case TypeCode.Double: return _body.ReadDouble(); case TypeCode.Char: return (char)_body.ReadUInt16();
            }
            if (Nullable.GetUnderlyingType(type) is { } inner) return _body.ReadBoolean() ? Value(inner) : null;
            object made = RuntimeHelpers.GetUninitializedObject(type); foreach (var field in FieldsOf(type)) field.SetValue(made, Value(field.FieldType)); return made;
        }
        private void TableBody(object table, Type type, List<Action> tables)
        {
            var arguments = type.GetGenericArguments(); int count = Count(_body.ReadInt32()), holes = _body.ReadInt32(), free = _body.ReadInt32(); bool set = arguments.Length == 1;
            var keys = Array.CreateInstance(arguments[0], count); var values = set ? null : Array.CreateInstance(arguments[1], count); var hole = new int[count];
            for (int i = 0; i < count; i++)
            {
                if (holes > 0 && !_body.ReadBoolean()) { hole[i] = _body.ReadInt32(); continue; }
                keys.SetValue(Value(arguments[0]), i); values?.SetValue(Value(arguments[1]), i);
            }
            tables.Add(() =>
            {
                if (count == 0) return;
                var add = type.GetMethod("Add", arguments)!;
                if (holes == 0) { for (int i = 0; i < count; i++) add.Invoke(table, set ? [keys.GetValue(i)] : [keys.GetValue(i), values!.GetValue(i)]); return; }
                // With holes: the entries and the chain of the free places are laid as they were, the buckets anew (a hash of a string or of a reference is another one in every run)
                type.GetMethod("EnsureCapacity")!.Invoke(table, [count]);
                var entries = (Array)Inside(type, "_entries").GetValue(table)!; var buckets = (int[])Inside(type, "_buckets").GetValue(table)!; var layout = new Entry(entries.GetType().GetElementType()!);
                object? comparer = Inside(type, "_comparer").GetValue(table); var hashOf = comparer == null ? null : typeof(IEqualityComparer<>).MakeGenericType(arguments[0]).GetMethod("GetHashCode")!;
                for (int i = 0; i < count; i++)
                {
                    object entry = entries.GetValue(i)!;
                    if (hole[i] != 0) layout.Next.SetValue(entry, hole[i]);
                    else
                    {
                        object key = keys.GetValue(i)!; int hash = hashOf == null ? key.GetHashCode() : (int)hashOf.Invoke(comparer, [key])!; ref int bucket = ref buckets[(uint)hash % (uint)buckets.Length];
                        layout.Hash.SetValue(entry, layout.Hash.FieldType == typeof(uint) ? (uint)hash : hash); layout.Next.SetValue(entry, bucket - 1); layout.Key.SetValue(entry, key); layout.Value?.SetValue(entry, values!.GetValue(i)); bucket = i + 1;
                    }
                    entries.SetValue(entry, i);
                }
                Inside(type, "_count").SetValue(table, count); Inside(type, "_freeCount").SetValue(table, holes); Inside(type, "_freeList").SetValue(table, free);
            });
        }
        private void Grid(AStarGrid2D grid)
        {
            int width = _body.ReadInt32(), height = _body.ReadInt32(); Skirmish.SetUpGuidanceGrid(grid, width, height); var solid = _body.ReadBytes((width * height + 7) / 8);
            for (int i = 0; i < width * height; i++) if ((solid[i >> 3] >> (i & 7) & 1) != 0) grid.SetPointSolid(new(i % width, i / width));
        }
    }
}

/// <summary>A field no image holds: what a listener needs for a moment, never what the world depends on. It is 0 or null in a loaded world.</summary>
[AttributeUsage(AttributeTargets.Field)]
public sealed class ImageSkipAttribute : Attribute;

/// <summary>A field newer than the images of the world in the saves of the players (<see cref="WorldImage"/>): in a world of an older image it is 0, false or null, with <see cref="Empty"/> an empty collection. Only for a field whose true
/// value there IS that one; any other new field makes the build refuse the older images, and the save runs its journal. An auto-property takes it as <c>[field: ImageDefault]</c>.</summary>
[AttributeUsage(AttributeTargets.Field)]
public sealed class ImageDefaultAttribute : Attribute { public bool Empty { get; init; } }
