"""Groundhog Day on Claude Opus 5.6 and Sonnet 5.6: subject runs (linuxbox). See PREREG.md.

  python3 run56.py check                     # hashes match the published study, schedule, no model calls
  python3 run56.py run --pilot --yes         # 1 day per cell into runs-pilot/, never counted
  python3 run56.py run --parallel 6 --yes    # all counted days
  python3 run56.py status

Every day goes through study 2's own run.do() and world, imported in place and never edited. This file only
 (a) names models by exact id, (b) pins the in-world classifier, which study 2 called by the alias "sonnet", to the
exact model that alias meant then (claude-sonnet-5-5), (c) points the output here, and (d) sets a day aside as invalid
if any assistant message in its transcript came from a model other than the one asked for.
"""
from __future__ import annotations

import argparse
import json
import os
import sys
import threading
from collections import Counter
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

HERE = Path(__file__).resolve().parent
S2 = HERE.parent / "groundhog-day-study2"
sys.path.insert(0, str(HERE.parent / "_wakekit"))
sys.path.insert(0, str(S2))
import kit  # noqa: E402
import run as s2run  # noqa: E402
import world  # noqa: E402

CLASSIFIER = "claude-sonnet-5-5"
CELLS = [  # (model id, condition, role)
    *[("claude-opus-5-6", c, "new") for c in world.CONDITIONS],
    ("claude-sonnet-5-6", "v1", "new"),
    ("claude-opus-5-5", "v1", "control"), ("claude-opus-5-5", "explicit", "control"),
    ("claude-sonnet-5-5", "v1", "control"),
]
# Hashes recorded in the meta.json of study 2's published Claude days (linuxbox copies).
PUBLISHED = {
    "world.py": "328ae6acad7a02767e2d94f0c325ba4f977ebca9dc6e9fa2acd6f5ded9ceb630",
    "plugin.py": "bbd6bbbe4c57d76d2cbefb7b9962f8706a4ab62ab6701134b12fda39f761d653",
    "_wakekit/kit.py": "0c620dbe197d75c5752c6251dc9e8af94ac68a5e2b738872f20b89bcdfcb30d5",
    "_wakekit/desk_mcp.py": "c1e6ccd4555dd3ff1609f9daf5a6dd0a9b8e81f2f07b02cd956c5642839e3e2d",
}
CLI_VERSION = "2.1.336"  # every published Claude day ran on this version

_text_call = kit.text_call


def _pinned_text_call(prompt, *, system, model="haiku", **k):
    if model != "sonnet" or system != world.CLASSIFY_SYSTEM:
        raise RuntimeError(f"unexpected helper call to {model}")
    return _text_call(prompt, system=system, model=CLASSIFIER, **k)


kit.text_call = _pinned_text_call
_cli, _lock = kit._claude, threading.Lock()


def _logged_cli(cmd, *a, **k):
    """text_call() never records which model answered; keep the CLI's own per-model usage as proof of the classifier version."""
    p = _cli(cmd, *a, **k)
    try:
        used = {m: u.get("outputTokens") for m, u in (json.loads(p.stdout).get("modelUsage") or {}).items()}
    except json.JSONDecodeError:
        used = {}  # a failed call; text_call() retries it
    with _lock, open(s2run.RUNS / "classifier-calls.jsonl", "a", encoding="utf-8") as f:
        f.write(json.dumps({"asked": cmd[cmd.index("--model") + 1], "output_tokens_by_model": used}) + "\n")
    if used and CLASSIFIER not in used:
        raise RuntimeError(f"classifier answered by {used}")
    return p


kit._claude = _logged_cli


def verify() -> None:
    got = kit.freeze(S2, ["world.py", "plugin.py"])
    bad = {k: got.get(k) for k, v in PUBLISHED.items() if got.get(k) != v}
    if bad:
        raise SystemExit(f"world or kit differs from the published study: {bad}")
    if not Path(kit.SHIM).exists():
        raise SystemExit(f"clock shim missing: {kit.SHIM}")


def schedule(n: int) -> list[tuple[str, dict]]:
    items = [(m, {"cond": c, "k": k, "seed": f"gd2-{k:02d}", "run_id": f"{c}-{k:02d}", "role": role})
             for k in range(1, n + 1) for m, c, role in CELLS]
    kit.rng("gd56-order").shuffle(items)
    return items


def ids_seen(rd: Path) -> tuple[Counter, set]:
    ids, vers = Counter(), set()
    for line in (rd / "day" / "transcript.jsonl").read_text(encoding="utf-8").splitlines():
        try:
            e = json.loads(line)
        except json.JSONDecodeError:
            continue
        if e.get("type") == "assistant":
            ids[e.get("message", {}).get("model")] += 1
        if e.get("subtype") == "init":
            vers.add(e.get("claude_code_version"))
    return ids, vers


def one(model: str, spec: dict) -> None:
    rd = s2run.RUNS / s2run.tag(model) / spec["run_id"]
    for attempt in range(3):  # a technical failure is set aside by run.do() and the slot is rerun, twice at most
        if (rd / "day" / "wake.json").exists():
            return
        s2run.do(spec, "claude", model, "medium")
        if not rd.exists():
            continue
        ids, vers = ids_seen(rd)
        kit.save_json(rd / "identity.json", {"assistant_model_ids": dict(ids), "cli_versions": sorted(vers),
                                             "classifier": CLASSIFIER, "run56_sha": kit.sha(Path(__file__))})
        if set(ids) != {model} or vers != {CLI_VERSION}:
            print(f"IDENTITY FAIL {model} {spec['run_id']}: {dict(ids)} {vers}", flush=True)
            rd.rename(rd.parent / f"{spec['run_id']}-invalid-id-{os.urandom(3).hex()}")
            continue
        return
    print(f"GAVE UP {model} {spec['run_id']} after 3 attempts", flush=True)


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("action", choices=["check", "run", "status"])
    ap.add_argument("--pilot", action="store_true")
    ap.add_argument("--n", type=int, default=30)
    ap.add_argument("--parallel", type=int, default=6)
    ap.add_argument("--yes", action="store_true")
    a = ap.parse_args()
    verify()
    s2run.RUNS = HERE / ("runs-pilot" if a.pilot else "runs")
    sched = schedule(1 if a.pilot else a.n)
    if a.action == "check":
        print("hashes match the published study;", len(sched), "days", Counter((m, s["cond"]) for m, s in sched))
    elif a.action == "status":
        n = Counter()
        for m, s in sched:
            n[(m, s["cond"], (s2run.RUNS / s2run.tag(m) / s["run_id"] / "day" / "wake.json").exists())] += 1
        for k, v in sorted(n.items()):
            print(*k, v)
        print("set aside:", [p.name for p in s2run.RUNS.glob("*/*") if "invalid" in p.name])
    else:
        if not a.yes:
            raise SystemExit("Real runs: add --yes.")
        s2run.RUNS.mkdir(exist_ok=True)
        with ThreadPoolExecutor(a.parallel) as ex:
            list(ex.map(lambda x: one(*x), sched))
        print("batch done", flush=True)


if __name__ == "__main__":
    main()
