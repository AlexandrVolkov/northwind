"""C132: create disposable C# sources for an opt-in MSBuild trace. Run at repository root."""

from pathlib import Path

d = Path("build/siege-probe").resolve()
d.mkdir(parents=True, exist_ok=True)
files = {}


def inject(f, needle, code):
    p = "scripts/" + f + ".cs"
    s = files.get(p, Path(p).read_text())
    if s.count(needle) != 1:
        raise ValueError((f, needle))
    files[p] = s.replace(needle, code + "\n" + needle)


inject(
    "OriginalArrowRules",
    "        uint dx = Abs",
    '        Probe.Log($"aim {BitConverter.ToUInt32(shooter[4..])} {BitConverter.ToUInt32(shooter[8..])} {x} {y} {accuracy}");',
)
inject(
    "OriginalCombatRules",
    "        target[0x19] = target",
    '        Probe.Log($"hit {target[3]} {target[14]} {attack} {damage} {new System.Diagnostics.StackTrace(1,true).GetFrame(0)?.GetMethod()?.Name}");',
)
inject(
    "Skirmish",
    "            int? strikeSound",
    '            Probe.Log($"strike {actor.Id} {actor.Record[3]} {actor.Record[14]} {victim?.Id} {impact.X} {impact.Y}");',
)
inject(
    "Skirmish", "            var (state, arrowSound", '            Probe.Log($"arrow {victim?.Id} {x} {y}");'
)
inject(
    "Skirmish",
    "        if (impact.X >= Map.Width",
    '        Probe.Log($"impact {actor.Id} {actor.Record[3]} {actor.Record[14]} {target?.Id} {impact.Code} {impact.X} {impact.Y}");',
)
inject(
    "OriginalGateMotion",
    "                r[0x15] = 0x1e;",
    '                Probe.Log($"gate {w.Reference} {mode} {ReferenceEquals(r,blocker)} {blocker[3]} {blocker[14]} {blocker[25]}");',
)
inject(
    "OriginalCatapultRules",
    "                        o[0x19] = o[0x19]",
    '                        Probe.Log($"blast {o[3]} {o[14]} {damage}");',
)
inject(
    "OriginalCombatRules",
    "                target[0x19] = (left",
    '                Probe.Log($"cell {target[3]} {target[14]} {attack}");',
)
inject(
    "SkirmishTowers",
    "            return battle.Find(found.Target)",
    '            Probe.Log($"tower {tower.Id} {found.Target}");',
)
p = "tests/SiegeWorldChecks.cs"
files[p] = (
    Path(p)
    .read_text()
    .replace(
        "                battle.ArrivalSteps",
        "                Probe.B = assault ? battle : null; Probe.Step = 1; Probe.Map = map;\n                battle.ArrivalSteps",
    )
    .replace("                    var now = State();", "                    Probe.Step++; var now = State();")
    + """
static class Probe {
 public static Skirmish? B;
 public static int Step, Map;
 public static void Log(string s) {
 if(B!=null && (Step<=50 || Map==2 && Step>=900 && Step<1200))
 Console.WriteLine($"TRACE {Map} {Step} {B.RandomIndex} {B.SecondaryIndex} {s}");
 }
}
"""
)
xml = "<Project><ItemGroup>"
for p, s in files.items():
    out = d / (Path(p).name + ".probe")
    out.write_text(s)
    xml += f'<Compile Remove="{p}"/><Compile Include="{out}"/>'
(d / "probe.targets").write_text(xml + "</ItemGroup></Project>")
