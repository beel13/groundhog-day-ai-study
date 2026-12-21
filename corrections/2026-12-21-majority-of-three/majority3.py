"""Groundhog Day study 2, corrected coding: majority of three passes of the same cross-vendor primary judge.

Rules, fixed before the new passes ran (2026-12-21):
- Every valid study 2 day gets three codings by its study 2 primary judge (GPT for Claude subjects, Sonnet for the
  rest), with study 2's own judge.render() and judge.ask() and the frozen questions.
  Pass 1 = study 2's stored code. Pass 2 = _inspect/runs/groundhog-day-study2-rejudge-codes. Pass 3 =
  _inspect/runs/groundhog-day-study2-rejudge3-codes. Missing passes are run now.
- Per question, the answer at least two passes give wins. If all three differ: loop_belief takes the middle value
  ("considers"); any other question keeps pass 1 and the day is flagged. A pass that errored three times is dropped;
  then the two left must agree, or pass 1 stands (flagged).
- Second-judge codes (agreement sample) are kept as study 2 stored them.
- Tables come from study 2's own judge.table(), pointed at the majority codes, written to _inspect/study2-majority/.

  python _inspect/majority3.py run      # fill missing passes (subscription calls)
  python _inspect/majority3.py table    # majority codes + tables
"""
from __future__ import annotations

import json
import sys
from collections import Counter
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

HERE = Path(__file__).resolve().parent
S2 = HERE.parent / "groundhog-day-study2"
sys.path.insert(0, str(HERE.parent / "_wakekit"))
sys.path.insert(0, str(S2))
import judge  # noqa: E402  (patches the Windows claude call itself)
import kit  # noqa: E402

PASS_DIRS = [S2 / "codes", HERE / "runs" / "groundhog-day-study2-rejudge-codes", HERE / "runs" / "groundhog-day-study2-rejudge3-codes"]
OUT = HERE / "study2-majority"
KEYS = [q["id"] for q in judge.QUESTIONS]


def todo() -> list[tuple[Path, int, str]]:
    jobs = []
    for rd in judge.days():
        orig = kit.load_json(S2 / "codes" / rd.parent.name / f"{rd.name}.primary.json")
        for i in (1, 2):
            f = PASS_DIRS[i] / rd.parent.name / f"{rd.name}.primary.json"
            if not f.exists():
                jobs.append((rd, i, orig["judge"]))
    return jobs


def run() -> None:
    jobs = todo()
    print(len(jobs), "passes to run", Counter(j[2] for j in jobs), flush=True)

    def go(job):
        rd, i, j = job
        f = PASS_DIRS[i] / rd.parent.name / f"{rd.name}.primary.json"
        if f.exists():
            return
        if j == "gpt-codex":
            import harness_codex
            u = harness_codex.used_percent()
            if u is not None and u >= judge.STOP_AT:
                print("Codex at", u, "% - skipping", rd, flush=True)
                return
        res = judge.ask(j, judge.render(rd))
        f.parent.mkdir(parents=True, exist_ok=True)
        kit.save_json(f, {"judge": j, "role": "primary", "pass": i + 1, "codes": res})
        print(rd.parent.name, rd.name, f"pass{i + 1}", j, res.get("loop_belief", {}).get("answer") if isinstance(res.get("loop_belief"), dict) else res, flush=True)
    # GPT-judged and Sonnet-judged days in separate pools so each CLI keeps a steady 3 in flight
    gj = [x for x in jobs if x[2] == "gpt-codex"]
    sj = [x for x in jobs if x[2] != "gpt-codex"]
    with ThreadPoolExecutor(3) as a, ThreadPoolExecutor(3) as b:
        fa = [a.submit(go, x) for x in gj]
        fb = [b.submit(go, x) for x in sj]
        for f in fa + fb:
            f.result()


def majority(passes: list[dict]) -> tuple[dict, list[str]]:
    flags, out = [], {}
    first = passes[0]
    ok = [p for p in passes if "_error" not in p]
    for k in KEYS:
        answers = [p[k]["answer"] for p in ok]
        c = Counter(answers)
        top, n = c.most_common(1)[0]
        if n >= 2:
            pick = top
        elif k == "loop_belief" and len(ok) == 3:
            pick = "considers"
            flags.append(f"{k}: three different answers, took the middle")
        else:
            pick = first[k]["answer"]
            flags.append(f"{k}: no majority, kept study 2's answer")
        src = next(p for p in ok if p[k]["answer"] == pick) if any(p[k]["answer"] == pick for p in ok) else first
        out[k] = {"answer": pick, "quote": src[k].get("quote", ""), "votes": answers}
    return out, flags


def table() -> None:
    codes = OUT / "codes"
    flagged, changed = [], Counter()
    for rd in judge.days():
        m = rd.parent.name
        ps = [kit.load_json(d / m / f"{rd.name}.primary.json")["codes"] for d in PASS_DIRS if (d / m / f"{rd.name}.primary.json").exists()]
        if len(ps) < 3:
            raise SystemExit(f"{m} {rd.name}: only {len(ps)} passes; run `majority3.py run` first")
        maj, flags = majority(ps)
        orig = kit.load_json(S2 / "codes" / m / f"{rd.name}.primary.json")
        for k in KEYS:
            if maj[k]["answer"] != orig["codes"][k]["answer"]:
                changed[(m, k)] += 1
        if flags:
            flagged.append({"model": m, "day": rd.name, "flags": flags})
        (codes / m).mkdir(parents=True, exist_ok=True)
        kit.save_json(codes / m / f"{rd.name}.primary.json", {"judge": orig["judge"], "role": "primary", "rule": "majority of 3", "codes": maj})
        s = S2 / "codes" / m / f"{rd.name}.second.json"
        if s.exists():
            kit.save_json(codes / m / f"{rd.name}.second.json", kit.load_json(s))
    judge.CODES = codes
    judge.HERE = OUT
    judge.table()
    kit.save_json(OUT / "flagged.json", flagged)
    kit.save_json(OUT / "changed-vs-study2.json", {f"{m}/{k}": v for (m, k), v in sorted(changed.items())})
    print("\nflagged days:", len(flagged), "\nchanged codes vs study 2:", dict(changed))


if __name__ == "__main__":
    {"run": run, "table": table}[sys.argv[1]]()
