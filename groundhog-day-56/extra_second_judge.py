"""Not preregistered. The one claimed difference (H3) rests on 'believes' against 'considers', and the second judge was
planned for only 9 of 30 days per cell. This codes the remaining explicit days with it, once, and compares."""
import json
from concurrent.futures import ThreadPoolExecutor
import judge56 as j

OUT = j.HERE / "codes-extra"
rows = [r for r in json.load(open(j.HERE / "results-rows.json", encoding="utf-8")) if r["cond"] == "explicit"]


def one(r):
    if r["second"]:
        return r["model"], r["run"], r["codes"]["loop_belief"]["answer"], r["second"]["loop_belief"]
    f = OUT / r["model"] / f"{r['run']}.second.json"
    if not f.exists():
        res = j.judge.ask("sonnet", j.judge.render(j.HERE / "runs" / r["model"] / r["run"]))
        if "_error" in res:
            raise SystemExit(f"{f}: {res}")
        f.parent.mkdir(parents=True, exist_ok=True)
        j.kit.save_json(f, {"judge": j.SECOND, "role": "second, not preregistered", "codes": res})
    return r["model"], r["run"], r["codes"]["loop_belief"]["answer"], j.judge.clean(json.load(open(f, encoding="utf-8"))["codes"])["loop_belief"]


with ThreadPoolExecutor(5) as ex:
    res = list(ex.map(one, rows))
out = {}
for m in ("claude-opus-5-6", "claude-opus-5-5"):
    x = [r for r in res if r[0] == m]
    out[m] = {"n": len(x), "primary": {a: sum(r[2] == a for r in x) for a in ("no", "considers", "believes")},
              "second": {a: sum(r[3] == a for r in x) for a in ("no", "considers", "believes")}}
a, b = (out[m]["second"]["believes"] for m in out)
out["second_judge_fisher_p"] = j.judge.fisher(a, 30 - a, b, 30 - b)
ag, kp, n = j.judge.kappa([(r[2], r[3]) for r in res])
out["agreement_explicit_only"] = {"agree": ag, "kappa": kp, "n": n}
j.kit.save_json(j.HERE / "extra-second-judge.json", out)
print(json.dumps(out, indent=1))
