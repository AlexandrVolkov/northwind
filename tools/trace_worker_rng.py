"""C129. Instrument only an isolated, disposable git archive with no .git directory."""

import json
from pathlib import Path
import sys


def instrument(root):
    if (root / ".git").exists() or not (root / ".c129-scratch").exists():
        raise ValueError("requires a marked scratch archive")

    def replace(name, old, new):
        path = root / name
        text = path.read_text()
        if text.count(old) != 1:
            raise ValueError((name, old))
        path.write_text(text.replace(old, new))

    terrain = "scripts/OriginalForestryRules.cs"
    replace(
        terrain,
        "public byte RandomIndex {",
        """
    internal static int TraceStep;
    internal static List<object> Calls = [];
    internal static byte TraceIndex(int stream, byte index)
    {
        if (TraceStep > 0)
        {
            var frames = new System.Diagnostics.StackTrace(1, true).GetFrames().Take(8);
            Calls.Add(new object[] { TraceStep, stream, index, string.Join("/", frames.Select(f =>
                $"{f.GetMethod()?.DeclaringType?.Name}.{f.GetMethod()?.Name}:{f.GetFileLineNumber()}")) });
        }
        return index;
    }
    public byte RandomIndex {""",
    )
    for i, field in enumerate(("RandomIndex", "SecondaryIndex")):
        replace(terrain, f"_random[{field}]", f"_random[TraceIndex({i}, {field})]")
    for name, prefix in (("Skirmish", ""), ("SkirmishAi", "battle.")):
        replace(
            f"scripts/{name}.cs",
            f"[{prefix}_aiRandom3++]",
            f"[OriginalTerrainCatalog.TraceIndex(2, {prefix}_aiRandom3++)]",
        )
    replace(
        "scripts/OriginalOreRules.cs",
        "if (worker[0x0e] != EmptyWorker)",
        """
        if (OriginalTerrainCatalog.TraceStep > 0)
            OriginalTerrainCatalog.Calls.Add(new object[] { OriginalTerrainCatalog.TraceStep, -1, (int)worker[0xe], "Grant" });
        if (worker[0x0e] != EmptyWorker)""",
    )
    test = "tests/WorkerSquadWorldChecks.cs"
    replace(
        test,
        "var loaded = Snapshot();",
        """
            if (System.Environment.GetEnvironmentVariable("C129_PHASE") == "1")
            {
                using var input = JsonDocument.Parse(File.ReadAllText(ProjectSettings.GlobalizePath("res://build/c129.json")));
                var profile = input.RootElement[rows.Count / 2];
                foreach (var i in Enumerable.Range(0, 8)) battle.VoicePhase[i] = profile.GetProperty("voice")[i].GetByte();
                Check(!battle.HalfStep && profile.GetProperty("countdown").GetInt32() == 1 &&
                    battle.GlobalTick == profile.GetProperty("tick").GetByte(), "C129 object phase");
            }
            OriginalTerrainCatalog.Calls.Clear();
            var loaded = Snapshot();""",
    )
    replace(
        test,
        "battle.ArrivalSteps(1);",
        """
                OriginalTerrainCatalog.TraceStep = step;
                battle.ArrivalSteps(1);
                OriginalTerrainCatalog.TraceStep = 0;""",
    )
    replace(
        test,
        "rows.Add(new { army, job, stress, references",
        "rows.Add(new { calls = OriginalTerrainCatalog.Calls.ToArray(), army, job, stress, references",
    )


if __name__ == "__main__":
    if sys.argv[1] == "instrument":
        instrument(Path(sys.argv[2]))
    elif sys.argv[1] == "native":
        import verify_worker_squad_world as world

        trace = []
        world.generate(Path(sys.argv[2]), profiles=world.PROFILES[::2], trace=trace)
        Path("build").mkdir(exist_ok=True)
        Path("build/c129.json").write_text(json.dumps(trace))
    elif sys.argv[1] == "check":
        from worker_squad_world_report import first_difference, ROOT

        def load(path):
            return json.loads(Path(path).read_text())

        def require(condition, label):
            if not condition:
                raise ValueError(label)

        native = load(ROOT / "tests/fixtures/worker-squad-world.json")["rows"][::2]
        frozen = load(ROOT / "tests/fixtures/worker-squad-world-scene.json")["rows"][::2]
        for trace, n, old, b, p in zip(
            load("build/c129.json"),
            native,
            frozen,
            load(sys.argv[2])["rows"][::2],
            load(sys.argv[3])["rows"][::2],
            strict=True,
        ):
            require(b["frames"] == old["frames"], "C128 changed")
            ore = n["job"] == "ore"
            require(trace["countdown"] == 1 and trace["tick"] == 0, "phase")
            for row, calls in ((n, trace["calls"]), (b, b["calls"]), (p, p["calls"])):
                require(all(row[k] == trace[k] for k in ("army", "job")), "profile")
                idx = trace["indices"].copy()
                frames = row["frames"]
                require(len(frames) == 300, "length")
                for s, i, v, a in calls:
                    if i < 0:
                        continue
                    require(idx[i] == v, (s, i, v, idx))
                    idx[i] = (v + 1) % 256
                require(idx[:2] == frames[-1]["rng"], "missing calls")
                voices = [(s, v) for s, i, v, a in calls if s <= 13 and (a == "0xa472" or "ObjectVoice" in a)]
                idle = [
                    v for s, i, v, a in calls if s == 32 and (a == "0x206f9" or "OriginalAiWorkers.Idle" in a)
                ]
                grants = [(s, v) for s, i, v, a in calls if i == -1]
                stock = int.from_bytes(bytes.fromhex(frames[-1]["receivers"][2])[36:40], "little")
                diff = [first_difference(n, row, k) for k in ("rng", "workers", "squad")]
                print(n["army"], n["job"], voices, idle, grants, stock, diff)
                if row is n:
                    expected = voices
                if row is p:
                    require(voices == expected and diff[0] == ("118" if ore else "67"), "voice replay")
                if ore:
                    require(idle == ([68] if row is b else [69]), "idle selection")
                    if row is not n and n["army"] == 1:
                        require(grants and all(v == 15 for s, v in grants) and stock == 8192, "grant")
    else:
        raise SystemExit("native GAME | instrument SCRATCH | check BASELINE CORRECTED")
