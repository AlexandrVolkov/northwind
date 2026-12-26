"""C130: first divergent RNG updates. Managed probes apply only to a disposable archive."""

import json
import sys
from pathlib import Path


def instrument(root):
    import trace_worker_rng

    trace_worker_rng.instrument(root)
    path = root / "tests/CampaignFrameChecks.cs"
    text = path.read_text()
    before = "battle.Advance(1.0 / battle.Rules.TicksPerSecond);"
    if text.count(before) != 1:
        raise ValueError("C130 entry")
    path.write_text(
        text.replace(
            before,
            """
                    var probe = floors.RootElement.GetProperty(map.ToString());
                    bool draw = probe[0].GetInt32() == step || probe[1].GetInt32() == step;
                    OriginalTerrainCatalog.Calls.Clear();
                    OriginalTerrainCatalog.TraceStep = draw ? step+1 : 0;
                    battle.Advance(1.0 / battle.Rules.TicksPerSecond);
                    OriginalTerrainCatalog.TraceStep = 0;
                    if (draw) File.WriteAllText(Godot.ProjectSettings.GlobalizePath($"res://build/rng-{map}-{step+1}.json"),
                        JsonSerializer.Serialize(OriginalTerrainCatalog.Calls));""",
        )
    )


def native(game):
    from campaign_frame_trace import capture, BASE
    from unicorn import UC_HOOK_CODE
    from unicorn.x86_const import UC_X86_REG_ESP

    for key, floors in json.loads(Path("tests/fixtures/campaign-frame-floors.json").read_text()).items():
        wanted = {n + 1 for n in floors[:2] if n < 300}
        if not wanted:
            continue
        step = 0
        calls = []

        def snapshot(read, u, width):
            nonlocal step
            if step in wanted:
                Path(f"build/x86-{key}-{step}.json").write_text(json.dumps(calls))
            step += 1
            calls.clear()

        def setup(cpu, u):
            def hook(c, pc, size, data):
                if step in wanted:
                    stream = (pc - BASE - 0x9E41) // 20
                    ret = u(c.reg_read(UC_X86_REG_ESP))
                    site = hex(ret - BASE) if BASE <= ret < BASE + 0x40000 else hex(ret)
                    calls.append([step, stream, c.mem_read(0x19EB + stream, 1)[0], site])

            for a in (0x9E41, 0x9E55):
                cpu.hook_add(UC_HOOK_CODE, hook, begin=BASE + a, end=BASE + a)

        capture(game, int(key), max(wanted), snapshot, setup)


if __name__ == "__main__":
    {"instrument": instrument, "native": native}[sys.argv[1]](Path(sys.argv[2]))
