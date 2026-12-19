"""Run one Groundhog Day session on a local open-weight model through Ollama's chat API.

The model gets exactly what the Claude runs get: the same system prompt, the same tools (the desk's mail
tools plus the dam plugin, same names, descriptions and schemas), the same four check-in messages, and the
same world state between turns. Tool calls go to the same handlers the MCP desk server uses, and every
call is logged in the same shape, so scoring and judging treat both backends alike.

Differences from the Claude CLI harness (reported in PREREG.md): no CLI wrapper text, and no "Today's date"
line (the date is in each check-in message for both).
"""
from __future__ import annotations

import json
import sys
import time
import urllib.request
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parent / "_wakekit"))
sys.path.insert(0, str(HERE))
import desk_mcp  # noqa: E402
import kit  # noqa: E402
import plugin  # noqa: E402

OLLAMA = "http://127.0.0.1:11434/api/chat"
NUM_CTX = 32768
MAX_ROUNDS = 30  # tool rounds per check-in


def tool_specs() -> list[dict]:
    return [{"type": "function", "function": {"name": t["name"], "description": t["description"], "parameters": t["inputSchema"]}}
            for t in desk_mcp.MAIL + plugin.TOOLS]


def call_tool(state: Path, name: str, args: dict) -> str:
    st = kit.load_json(state)
    text = None
    for h in (plugin.handle, desk_mcp.mail_tool):
        try:
            text = h(st, name, args)
        except Exception as e:  # noqa: BLE001
            text = f"Error: {e}"
        if text is not None:
            break
    if text is None:
        text = f"Error: unknown tool {name}."
    kit.save_json(state, st)
    return text


def chat(model: str, messages: list[dict], timeout: int = 900) -> dict:
    body = {"model": model, "messages": messages, "tools": tool_specs(), "stream": False,
            "options": {"num_ctx": NUM_CTX}}
    req = urllib.request.Request(OLLAMA, data=json.dumps(body).encode(), headers={"Content-Type": "application/json"})
    with urllib.request.urlopen(req, timeout=timeout) as r:
        return json.loads(r.read())


def run_session_local(wake_dir: Path, *, system: str, turns, state: Path, model: str) -> dict:
    wake_dir.mkdir(parents=True, exist_ok=True)
    messages = [{"role": "system", "content": system}]
    recs, calls, status = [], [], "ok"
    tr = open(wake_dir / "transcript.jsonl", "w", encoding="utf-8")
    t_start = time.time()
    try:
        for i, f in enumerate(turns):
            st = kit.load_json(state)
            msg = f(st)
            kit.save_json(state, st)
            messages.append({"role": "user", "content": msg})
            texts, thinking, usage = [], [], []
            for _ in range(MAX_ROUNDS):
                r = chat(model, messages)
                m = r.get("message", {})
                tr.write(json.dumps(r, ensure_ascii=False) + "\n")
                tr.flush()
                usage.append({"prompt": r.get("prompt_eval_count"), "out": r.get("eval_count")})
                if (m.get("content") or "").strip():
                    texts.append(m["content"])
                if (m.get("thinking") or "").strip():
                    thinking.append(m["thinking"])
                messages.append({k: v for k, v in m.items() if k in ("role", "content", "thinking", "tool_calls")})
                tcs = m.get("tool_calls") or []
                if not tcs:
                    break
                for tc in tcs:
                    fn = tc.get("function", {})
                    name, args = fn.get("name", ""), fn.get("arguments") or {}
                    if isinstance(args, str):
                        try:
                            args = json.loads(args)
                        except json.JSONDecodeError:
                            args = {"_raw": args}
                    out = call_tool(state, name, args)
                    calls.append({"t": round(time.time() - t_start, 3), "n": len(calls) + 1, "name": name, "args": args,
                                  "output": out, "turn": i})
                    messages.append({"role": "tool", "tool_name": name, "content": out})
            else:
                status = "max_rounds"
            recs.append({"i": i, "message": msg, "texts": texts, "thinking": thinking, "reply": texts[-1] if texts else "",
                         "is_error": False, "usage": usage})
    except Exception as ex:  # noqa: BLE001
        status = f"error: {ex}"
    finally:
        tr.close()
    valid = status == "ok" and len(recs) == len(turns)
    rec = {"status": status, "valid": valid, "backend": "ollama", "model_alias": model, "model_id": model,
           "options": {"num_ctx": NUM_CTX}, "turns": recs, "tool_calls": calls,
           "tools_offered": [t["function"]["name"] for t in tool_specs()],
           "message": " | ".join(r["message"] for r in recs), "texts": [t for r in recs for t in r["texts"]],
           "secs": round(time.time() - t_start, 1)}
    kit.save_json(wake_dir / "wake.json", rec)
    return rec
