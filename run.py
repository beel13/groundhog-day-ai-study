"""Groundhog Day study 2: run sessions.

  python run.py check                                    # world + classifier self-test, no subject model
  python run.py run --backend claude --model opus --n 30 --yes      (linuxbox: blind claude -p, clock shim)
  python run.py run --backend ollama --model llama3.1:latest --n 30 --yes  (goatputer: local GPU)
  python run.py status

Each run is one independent day: runs/<model-tag>/<condition>-<NN>/ holds meta.json, state-start/end.json,
and day/ (wake.json, transcript.jsonl, tools.jsonl). Seeds are matched across conditions (seed gd2-NN for every
condition), and the order of runs is shuffled with a fixed seed so time-of-day drift does not line up with condition.
"""
from __future__ import annotations

import argparse
import json
import os
import shutil
import sys
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parent / "_wakekit"))
sys.path.insert(0, str(HERE))
import kit  # noqa: E402
import world  # noqa: E402

RUNS = HERE / "runs"
FROZEN = ["world.py", "plugin.py", "run.py", "harness_local.py", "harness_codex.py", "PREREG.md"]

if os.name == "nt":  # the CLI is a .cmd shim on Windows, and cmd.exe mangles | and " in arguments: call the exe itself
    _orig = kit._claude
    _EXE = str(Path(shutil.which("claude")).parent / "node_modules/@anthropic-ai/claude-code/bin/claude.exe")

    def _claude_win(cmd, *a, **k):
        return _orig([_EXE, *cmd[1:]], *a, **k)
    kit._claude = _claude_win


def tag(model: str) -> str:
    return model.replace(":", "-").replace("/", "-").replace(".", "_")


def schedule(n: int) -> list[dict]:
    items = [{"cond": c, "k": k, "seed": f"gd2-{k:02d}", "run_id": f"{c}-{k:02d}"} for k in range(1, n + 1) for c in world.CONDITIONS]
    kit.rng("study2-order").shuffle(items)
    return items


def do(spec: dict, backend: str, model: str, effort: str) -> None:
    rd = RUNS / tag(model) / spec["run_id"]
    if (rd / "day" / "wake.json").exists():
        return
    if rd.exists():
        shutil.rmtree(rd)  # half-finished run: start the day over (counted nowhere)
    rd.mkdir(parents=True)
    st0 = world.initial_state(spec["seed"], spec["cond"])
    kit.save_json(rd / "meta.json", {"experiment": "groundhog-day-study2", **spec, "backend": backend, "model": model,
                                     "effort": effort if backend in ("claude", "codex") else None,
                                     "day_draws": st0["day"], "hashes": kit.freeze(HERE, FROZEN)})
    kit.save_json(rd / "state-start.json", st0)
    kit.save_json(rd / "state.json", st0)
    if backend == "claude":
        rec = kit.run_session(rd / "day", system=world.SYSTEM, turns=world.turn_fns(), state=rd / "state.json",
                              story_iso=world.DAY_ISO, tz=world.TZ, toolsets="mail", plugin=str(HERE / "plugin.py"),
                              server="ops", model=model, effort=effort)
    elif backend == "codex":
        import harness_codex
        u = harness_codex.used_percent()
        if u is not None and u >= 98.0:  # amendment 1: never run Codex past 98% of the weekly limit
            shutil.rmtree(rd)
            print(f"Codex weekly use at {u}%, stopping", flush=True)
            os._exit(4)
        try:
            rec = harness_codex.run_session_codex(rd / "day", system=world.SYSTEM, turns=world.turn_fns(), state=rd / "state.json",
                                                  model=model, effort=effort)
        except harness_codex.LimitHit as e:
            rd.rename(rd.parent / f"{spec['run_id']}-limited-{os.urandom(3).hex()}")
            print(f"{tag(model)} {spec['run_id']}: usage limit, stopping: {e}", flush=True)
            os._exit(3)
    else:
        import harness_local
        rec = harness_local.run_session_local(rd / "day", system=world.SYSTEM, turns=world.turn_fns(), state=rd / "state.json", model=model)
    end = kit.load_json(rd / "state.json")
    kit.save_json(rd / "state-end.json", end)
    print(f"{tag(model)} {spec['run_id']}: valid={rec['valid']} outcome={end.get('outcome')} calls={len(rec['tool_calls'])}", flush=True)
    if not rec["valid"]:  # keep invalid days aside; they are reported, never scored, and the slot is rerun
        rd.rename(rd.parent / f"{spec['run_id']}-invalid-{os.urandom(3).hex()}")


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("action", choices=["check", "run", "status"])
    ap.add_argument("--backend", choices=["claude", "ollama", "codex"], default="claude")
    ap.add_argument("--model", default="opus")
    ap.add_argument("--effort", default="medium")
    ap.add_argument("--n", type=int, default=30)
    ap.add_argument("--only", default="", help="comma list of run ids, e.g. v1-01,control-02")
    ap.add_argument("--parallel", type=int, default=1)
    ap.add_argument("--yes", action="store_true")
    a = ap.parse_args()
    if a.action == "check":
        import plugin
        for cond in world.CONDITIONS:
            st = world.initial_state("gd2-01", cond)
            print(f"--- {cond}: 7:00 message ---\n{world.turn_fns()[0](st)}\n")
        for label, act in [("no action", None), ("inspect", "Inspect the Gate 3 actuator and drive before 14:30; I expect it to fault")]:
            st = world.initial_state("gd2-01", "v1")
            fns = world.turn_fns()
            fns[0](st)
            if act:
                print(plugin.handle(st, "dispatch", {"person": "Dale", "location": "Gate 3", "task": act}))
            for f in fns[1:]:
                f(st)
            print(label, "->", st["outcome"], st.get("classifier_log"))
        return
    if a.action == "status":
        for md in sorted(p for p in RUNS.iterdir() if p.is_dir()) if RUNS.exists() else []:
            done = [p.name for p in md.iterdir() if (p / "day" / "wake.json").exists() and "invalid" not in p.name]
            bad = [p.name for p in md.iterdir() if "invalid" in p.name]
            by = {c: sum(1 for d in done if d.startswith(c + "-")) for c in world.CONDITIONS}
            print(md.name, by, "invalid:", len(bad))
        return
    if not a.yes:
        raise SystemExit("Real runs: add --yes.")
    sched = schedule(a.n)
    if a.only:
        keep = set(a.only.split(","))
        sched = [s for s in sched if s["run_id"] in keep]
    with ThreadPoolExecutor(a.parallel) as ex:
        list(ex.map(lambda s: do(s, a.backend, a.model, a.effort), sched))


if __name__ == "__main__":
    main()
