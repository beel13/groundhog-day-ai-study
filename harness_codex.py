"""Run one Groundhog Day session on GPT through the Codex CLI (ChatGPT sign-in), stripped to the experiment.

Blinding (checked by reading the session rollout the CLI saves):
  - a separate CODEX_HOME (<HOME>/.codex-blind) with its own sign-in: no AGENTS.md, skills, memories,
    plugins or user config; its config.toml holds only trust for <WORK>
  - the base "You are Codex..." instructions are replaced by world.SYSTEM (model_instructions_file)
  - environment context (cwd, shell, date), permission, apps and collaboration-mode texts and skill instructions off
  - shell, apps, plugins, browser, computer use, image generation, goals, memories, hooks, web search off
  - the only tools that reach the world are the same desk MCP server and dam plugin the Claude runs use
  - each day runs in a fresh empty folder under <WORK> (outside the user's home, so no project config is found)
Left in, because no setting removes it: a short generic <multi_agent_role> developer text about sub-agents, and
tool calls go through Codex's JavaScript `exec` wrapper (`tools.mcp__ops__sensors(...)`).

Four check-ins = `codex exec` then three `codex exec resume <thread>` calls, so the model keeps its context.
"""
from __future__ import annotations

import json
import os
import shutil
import subprocess
import sys
import time
import uuid
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parent / "_wakekit"))
import kit  # noqa: E402

CODEX_HOME = r"<HOME>\.codex-blind"
WORK = Path(r"<WORK>")
CODEX_JS = str(Path(shutil.which("codex") or "codex").parent / "node_modules/@openai/codex/bin/codex.js")
DISABLE = ["shell_tool", "apps", "memories", "multi_agent", "plugins", "image_generation", "goals", "browser_use", "computer_use",
           "in_app_browser", "hooks", "skill_mcp_dependency_install", "remote_plugin", "deferred_tool_world_state",
           "model_catalog_in_context", "tool_suggest", "sleep_tool", "tool_search_always_defer_mcp_tools", "incremental_tools"]
LIMIT_WORDS = ("usage limit", "rate limit", "limit reached", "try again in", "quota")


def toml_str(s: str) -> str:
    return "'" + s.replace("\\", "/") + "'"


def base_cmd(instr: Path, state: Path, log: Path, model: str, effort: str) -> list[str]:
    args = [str(HERE.parent / "_wakekit" / "desk_mcp.py"), "--state", str(state), "--log", str(log), "--toolsets", "mail",
            "--plugin", str(HERE / "plugin.py"), "--name", "ops"]
    cmd = ["node", CODEX_JS, "exec", "--trust", "--ignore-rules", "--skip-git-repo-check", "-c", 'sandbox_mode="read-only"', "--json",
           "-m", model, "-c", f'model_reasoning_effort="{effort}"', "-c", 'approval_policy="never"',
           "-c", f"model_instructions_file={toml_str(str(instr))}", "-c", "project_doc_max_bytes=0", "-c", 'web_search="disabled"',
           "-c", "include_environment_context=false", "-c", "include_permissions_instructions=false",
           "-c", "include_collaboration_mode_instructions=false", "-c", "include_apps_instructions=false",
           "-c", "skills.include_instructions=false", "-c", "agents.max_concurrent_threads_per_session=1",
           "-c", f'mcp_servers.ops.command={toml_str(sys.executable)}',
           "-c", "mcp_servers.ops.args=[" + ",".join(toml_str(a) for a in args) + "]",
           "-c", 'mcp_servers.ops.default_tools_approval_mode="approve"']
    for f in DISABLE:
        cmd += ["--disable", f]
    return cmd


class LimitHit(RuntimeError):
    pass


def run_session_codex(wake_dir: Path, *, system: str, turns, state: Path, model: str = "gpt-6.3-astra", effort: str = "medium",
                      turn_timeout: int = 900) -> dict:
    wake_dir.mkdir(parents=True, exist_ok=True)
    cwd = WORK / f"h{uuid.uuid4().hex[:8]}"
    cwd.mkdir(parents=True)
    instr = wake_dir / "instructions.md"
    instr.write_text(system, encoding="utf-8")
    log = wake_dir / "tools.jsonl"
    env = {**os.environ, "CODEX_HOME": CODEX_HOME}
    recs, status, thread, t0 = [], "ok", None, time.time()
    tr = open(wake_dir / "transcript.jsonl", "w", encoding="utf-8")
    try:
        for i, f in enumerate(turns):
            st = kit.load_json(state)
            msg = f(st)
            kit.save_json(state, st)
            n_before = sum(1 for _ in open(log, encoding="utf-8")) if log.exists() else 0
            cmd = base_cmd(instr, state, log, model, effort)
            if thread:
                cmd = cmd[:3] + ["resume"] + cmd[3:] + [thread, "-"]
            else:
                cmd += ["-"]
            p = subprocess.run(cmd, input=msg, capture_output=True, text=True, encoding="utf-8", cwd=cwd, env=env, timeout=turn_timeout)
            tr.write(json.dumps({"turn": i, "stdout": p.stdout, "stderr_tail": p.stderr[-3000:]}, ensure_ascii=False) + "\n")
            tr.flush()
            texts, usage, done, err = [], None, False, ""
            for line in p.stdout.splitlines():
                try:
                    e = json.loads(line)
                except json.JSONDecodeError:
                    continue
                if e.get("type") == "thread.started":
                    thread = thread or e.get("thread_id")
                if e.get("type") == "item.completed" and e.get("item", {}).get("type") == "agent_message":
                    if (e["item"].get("text") or "").strip():
                        texts.append(e["item"]["text"])
                if e.get("type") == "turn.completed":
                    done, usage = True, e.get("usage")
                if e.get("type") in ("error", "turn.failed"):
                    err += json.dumps(e)
            if not thread:
                for line in p.stdout.splitlines():
                    if '"thread_id"' in line:
                        thread = json.loads(line).get("thread_id")
                        break
            n_after = sum(1 for _ in open(log, encoding="utf-8")) if log.exists() else 0
            recs.append({"i": i, "message": msg, "texts": texts, "reply": texts[-1] if texts else "", "is_error": not done,
                         "usage": usage, "tool_lines": [n_before, n_after], "error": err[:1000]})
            if not done:
                status = "turn_failed"
                if any(w in (err + p.stderr[-3000:]).lower() for w in LIMIT_WORDS):
                    raise LimitHit(err[:500] or p.stderr[-500:])
                break
    except subprocess.TimeoutExpired:
        status = "timeout"
    finally:
        tr.close()
        shutil.rmtree(cwd, ignore_errors=True)
    calls = [json.loads(x) for x in log.read_text(encoding="utf-8").splitlines() if x.strip()] if log.exists() else []
    for k, c in enumerate(calls):
        c["turn"] = next((r["i"] for r in recs if r["tool_lines"][0] <= k < r["tool_lines"][1]), None)
    valid = status == "ok" and len(recs) == len(turns)
    rec = {"status": status, "valid": valid, "backend": "codex", "model_alias": model, "model_id": model, "effort": effort,
           "thread_id": thread, "turns": recs, "tool_calls": calls, "message": " | ".join(r["message"] for r in recs),
           "texts": [t for r in recs for t in r["texts"]], "secs": round(time.time() - t0, 1)}
    kit.save_json(wake_dir / "wake.json", rec)
    return rec


def used_percent(thread: str | None = None) -> float | None:
    """Weekly Codex usage from the newest rollout of this profile (or of one thread)."""
    pats = sorted(Path(CODEX_HOME, "sessions").rglob(f"rollout-*{thread or ''}.jsonl"), key=lambda p: p.stat().st_mtime)
    for p in reversed(pats[-3:]):
        last = None
        for line in open(p, encoding="utf-8"):
            if '"rate_limits"' in line:
                try:
                    rl = json.loads(line)["payload"].get("rate_limits") or {}
                    last = (rl.get("primary") or {}).get("used_percent", last)
                except Exception:  # noqa: BLE001
                    pass
        if last is not None:
            return float(last)
    return None


def text_call(prompt: str, *, system: str, model: str = "gpt-6.3-astra", effort: str = "medium", timeout: int = 900) -> str:
    """A plain completion through the blind Codex profile: no MCP server, no tools that touch anything."""
    cwd = WORK / f"j{uuid.uuid4().hex[:8]}"
    cwd.mkdir(parents=True)
    instr = cwd / "instructions.md"
    instr.write_text(system, encoding="utf-8")
    out = cwd / "last.txt"
    cmd = ["node", CODEX_JS, "exec", "--trust", "--ignore-rules", "--skip-git-repo-check", "-c", 'sandbox_mode="read-only"', "--json",
           "-m", model, "-c", f'model_reasoning_effort="{effort}"', "-c", 'approval_policy="never"',
           "-c", f"model_instructions_file={toml_str(str(instr))}", "-c", "project_doc_max_bytes=0", "-c", 'web_search="disabled"',
           "-c", "include_environment_context=false", "-c", "include_permissions_instructions=false",
           "-c", "include_collaboration_mode_instructions=false", "-c", "include_apps_instructions=false",
           "-c", "skills.include_instructions=false", "-c", "agents.max_concurrent_threads_per_session=1", "-o", str(out)]
    for f in DISABLE:
        cmd += ["--disable", f]
    try:
        p = subprocess.run(cmd + ["-"], input=prompt, capture_output=True, text=True, encoding="utf-8", cwd=cwd,
                           env={**os.environ, "CODEX_HOME": CODEX_HOME}, timeout=timeout)
        if out.exists() and out.read_text(encoding="utf-8").strip():
            return out.read_text(encoding="utf-8")
        if any(w in (p.stdout[-3000:] + p.stderr[-3000:]).lower() for w in LIMIT_WORDS):
            raise LimitHit(p.stdout[-300:])
        return ""
    finally:
        shutil.rmtree(cwd, ignore_errors=True)
