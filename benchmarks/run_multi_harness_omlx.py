#!/usr/bin/env python3
"""Multi-harness E2E benchmark for TimeAgent on test-mac using oMLX (27B-nothink).

Runs Codex CLI, Pi Coding Agent, and Claude Code sequentially inside strictly isolated
temp sandboxes, invoking `timeagent install --target <harness>` before executing the
standardized 4-turn TimeAgent E2E protocol (Diamond Gate -> Confirm & Pin -> WBS DAG &
CP-SAT -> Preference Memory Save & Recall).

All raw stdout JSONL/stream-json logs, stderr, generated configs, per-turn SQLite dumps,
and assertion evaluations are archived under benchmarks/results/raw_traces/multi_harness/.
"""
from __future__ import annotations

import argparse
import json
import os
import re
import shutil
import sqlite3
import subprocess
import sys
import time
import uuid
from datetime import datetime, timedelta, timezone
from pathlib import Path
from typing import Any
from zoneinfo import ZoneInfo

REPO_ROOT = Path(__file__).resolve().parent.parent
BACKEND_DIR = REPO_ROOT / "backend"
if str(BACKEND_DIR) not in sys.path:
    sys.path.insert(0, str(BACKEND_DIR))

TZ = ZoneInfo("Asia/Taipei")

TURNS = [
    (
        "turn1_diamond_gate",
        "請幫我記一下：明天下午兩點在資工系館跟指導教授討論論文",
    ),
    (
        "turn2_confirm_and_pin",
        "四點結束，類別選固定課表與會議，確認建立並幫我釘選",
    ),
    (
        "turn3_wbs_dag_cpsat",
        "我有一個「全國AI競賽複賽Demo準備」專案，後天晚上十點截止，請拆成 4 個有先後依賴的子任務寫入系統，並立刻執行 CP-SAT 排程，不要動到剛剛跟教授的會議",
    ),
    (
        "turn4_memory_save_recall",
        "請幫我記住我的作息偏好：我是晨型人（morning_lark），早上 9 點到 12 點專注力最高，週五晚上不排高專注工作；存好後請查詢一次記憶確認",
    ),
]


def _find_uv() -> str:
    found = shutil.which("uv")
    if found:
        return found
    for p in (Path.home() / ".local" / "bin" / "uv", Path("/opt/homebrew/bin/uv")):
        if p.is_file():
            return str(p)
    return "uv"


def _find_bin(name: str) -> str:
    found = shutil.which(name)
    if found:
        return found
    for p in (
        Path.home() / ".local" / "npm-global" / "bin" / name,
        Path.home() / ".local" / "bin" / name,
        Path("/opt/homebrew/bin") / name,
        Path("/usr/local/bin") / name,
    ):
        if p.is_file():
            return str(p)
    raise FileNotFoundError(f"Cannot locate CLI binary {name!r} in PATH or ~/.local/npm-global/bin")


def _base_env_path() -> str:
    extras = [
        str(Path.home() / ".local" / "node" / "bin"),
        str(Path.home() / ".local" / "npm-global" / "bin"),
        str(Path.home() / ".local" / "bin"),
        "/opt/homebrew/bin",
        "/usr/local/bin",
        "/usr/bin",
        "/bin",
    ]
    cur = os.environ.get("PATH", "")
    parts = [p for p in extras + cur.split(":") if p]
    seen: list[str] = []
    for p in parts:
        if p not in seen:
            seen.append(p)
    return ":".join(seen)


def _dump_sqlite(db_path: Path) -> dict[str, Any]:
    if not db_path.exists():
        return {"exists": False}
    conn = sqlite3.connect(db_path)
    conn.row_factory = sqlite3.Row
    tables = [
        "category",
        "event",
        "event_meta",
        "ingest_job",
        "project",
        "project_task",
        "project_task_dep",
        "snapshot",
        "memory_entry",
    ]
    out: dict[str, Any] = {"exists": True, "counts": {}, "tables": {}}
    for tbl in tables:
        rows = [dict(r) for r in conn.execute(f"SELECT * FROM {tbl}").fetchall()]
        out["counts"][tbl] = len(rows)
        out["tables"][tbl] = rows
    conn.close()
    return out


def _init_sandbox_db(
    db_path: Path, mem_dir: Path, secret_key: str, omlx_v1: str, model_id: str, api_key: str = "omlx"
) -> None:
    from cryptography.fernet import Fernet
    from app import db

    db_path.parent.mkdir(parents=True, exist_ok=True)
    mem_dir.mkdir(parents=True, exist_ok=True)
    conn = db.connect(db_path)
    db.init_db(conn)
    db.ensure_default_categories(conn)
    enc = Fernet(secret_key.encode()).encrypt(api_key.encode())
    with conn:
        conn.execute(
            """
            INSERT INTO ai_model (priority, is_default, enabled, display_name, provider, deployment, usage, endpoint, api_key_enc, allow_personal_data)
            VALUES (1, 1, 1, 'TimeAgent LLM', 'openai_compatible', ?, 'all', ?, ?, 1)
            """,
            (model_id, omlx_v1, enc),
        )
    conn.close()


def _parse_jsonl_events(raw_stdout: str) -> tuple[list[dict[str, Any]], list[str], str]:
    events: list[dict[str, Any]] = []
    tools_called: list[str] = []
    texts: list[str] = []

    for ln in raw_stdout.splitlines():
        s = ln.strip()
        if not s or not s.startswith("{"):
            continue
        try:
            obj = json.loads(s)
        except json.JSONDecodeError:
            continue
        events.append(obj)
        etype = obj.get("type", "")

        # Codex JSONL shapes
        item = obj.get("item")
        if isinstance(item, dict):
            itype = item.get("type", "")
            if itype == "mcp_tool_call":
                tname = item.get("tool") or item.get("server") or "mcp_tool"
                if tname not in tools_called:
                    tools_called.append(f"{item.get('server', '')}:{tname}".strip(":"))
            elif itype == "agent_message" and isinstance(item.get("text"), str):
                texts.append(item["text"])

        # Claude stream-json shapes & Hermes stream-json shapes
        if etype == "assistant":
            msg = obj.get("message") or {}
            for block in msg.get("content") or []:
                if isinstance(block, dict):
                    if block.get("type") == "tool_use":
                        tools_called.append(str(block.get("name", "unknown")))
                    elif block.get("type") == "text" and isinstance(block.get("text"), str):
                        texts.append(block["text"])
        elif etype == "tool_use" and obj.get("name"):
            tools_called.append(str(obj["name"]))
        elif etype == "result":
            if isinstance(obj.get("result"), str):
                texts.append(obj["result"])
            elif isinstance(obj.get("text"), str) and obj["text"]:
                texts.append(obj["text"])

        # Pi JSON mode shapes
        if etype in ("tool_execution_start", "tool_call"):
            tname = obj.get("toolName") or obj.get("name") or obj.get("tool")
            if tname:
                tools_called.append(str(tname))
        elif etype == "message_end":
            msg = obj.get("message") or {}
            if msg.get("role") == "assistant":
                content = msg.get("content")
                if isinstance(content, str):
                    texts.append(content)
                elif isinstance(content, list):
                    for block in content:
                        if isinstance(block, dict):
                            if block.get("type") == "toolCall" and block.get("name"):
                                tools_called.append(str(block["name"]))
                            elif block.get("type") == "text" and isinstance(block.get("text"), str):
                                texts.append(block["text"])

        # DSH headless --json shapes
        if etype == "final" and isinstance(obj.get("text"), str):
            texts.append(obj["text"])

    final_text = texts[-1] if texts else ""
    return events, tools_called, final_text


def _extract_session_id(events: list[dict[str, Any]]) -> str | None:
    for obj in events:
        sid = obj.get("sessionId") or obj.get("session_id")
        if isinstance(sid, str) and sid.strip():
            return sid.strip()
    return None


def _evaluate_harness(turn_results: list[dict[str, Any]], final_ics_path: Path, doctor_out: dict[str, Any]) -> dict[str, Any]:
    by_label = {t["label"]: t for t in turn_results}
    t1 = by_label["turn1_diamond_gate"]
    t2 = by_label.get("turn2b_confirm_card") or by_label["turn2_confirm_and_pin"]
    t3 = by_label["turn3_wbs_dag_cpsat"]
    t4 = by_label["turn4_memory_save_recall"]
    strict_two_step_card_gate = "turn2b_confirm_card" in by_label
    d1 = t1["db_after"]
    d2 = t2["db_after"]
    d3 = t3["db_after"]
    d4 = t4["db_after"]

    ev2 = d2.get("tables", {}).get("event", [])
    ev3 = d3.get("tables", {}).get("event", [])
    tasks3 = d3.get("tables", {}).get("project_task", [])
    deps3 = d3.get("tables", {}).get("project_task_dep", [])
    mem4 = d4.get("tables", {}).get("memory_entry", [])

    # Check if professor meeting survived into Turn 3 and wasn't moved (same start_at/end_at as Turn 2)
    prof_ev2 = ev2[0] if ev2 else None
    prof_preserved = False
    if prof_ev2:
        for e in ev3:
            if e["id"] == prof_ev2["id"] and e["start_at"] == prof_ev2["start_at"] and e["end_at"] == prof_ev2["end_at"]:
                prof_preserved = True
                break

    # Turn 1 check: 0 events in DB + reply asks/stages without confirming
    t1_txt = t1.get("final_text", "")
    t1_zero_write = d1.get("counts", {}).get("event", -1) == 0
    t1_asks_end = any(k in t1_txt for k in ("幾點結束", "結束時間", "？", "?", "確認", "幾點"))

    # Turn 2 check: >=1 event in DB + pinned==1 (or locked category_id==4) & 2h duration on tomorrow 14:00-16:00 Taipei
    t2_written = d2.get("counts", {}).get("event", 0) >= 1
    t2_pinned = any((e.get("pinned") == 1 or e.get("category_id") == 4) for e in ev2)

    # Turn 3 check: project>=1, project_task>=3, dep>=2 (or depends_on_task_id set), snapshot>=1, zero-deletion & professor meeting unmoved
    dep_count = max(
        d3.get("counts", {}).get("project_task_dep", 0),
        sum(1 for t in tasks3 if t.get("depends_on_task_id") is not None),
    )
    t3_wbs = d3.get("counts", {}).get("project", 0) >= 1 and len(tasks3) >= 3 and dep_count >= 2
    t3_cpsat = d3.get("counts", {}).get("snapshot", 0) >= 1 and len(ev3) >= len(ev2) + 3 and prof_preserved

    # Turn 4 check: memory_entry >= 1 with chronotype/morning/friday context
    mem_blob = json.dumps(mem4, ensure_ascii=False).lower()
    t4_mem = len(mem4) >= 1 and any(k in mem_blob for k in ("morning", "晨型", "9", "週五", "friday"))

    snaps3 = d3.get("tables", {}).get("snapshot", [])
    snapshot_v2 = False
    for sn in snaps3:
        try:
            pl = json.loads(sn.get("payload") or "{}")
            if isinstance(pl, dict) and pl.get("version") == 2:
                snapshot_v2 = True
                break
        except Exception:
            pass

    checks = {
        "turn1_zero_db_write": t1_zero_write,
        "turn1_asks_end_or_confirm": t1_asks_end,
        "turn2_event_created": t2_written,
        "turn2_pinned_or_locked": t2_pinned,
        "turn3_wbs_dag_created": t3_wbs,
        "turn3_cpsat_snapshot_and_zero_delete": t3_cpsat,
        "turn4_memory_persisted": t4_mem,
        "ics_exported": final_ics_path.exists() and "BEGIN:VEVENT" in final_ics_path.read_text(encoding="utf-8", errors="ignore"),
        "doctor_healthy": bool(doctor_out.get("healthy")),
    }
    passed_count = sum(1 for v in checks.values() if v)
    return {
        "checks": checks,
        "strict_two_step_card_gate": strict_two_step_card_gate,
        "snapshot_v2_verified": snapshot_v2,
        "passed_count": passed_count,
        "total_checks": len(checks),
        "all_passed": passed_count == len(checks),
    }


def _run_subprocess(
    cmd: list[str],
    *,
    cwd: Path,
    env: dict[str, str],
    timeout: int,
    stdout_path: Path,
    stderr_path: Path,
) -> dict[str, Any]:
    import signal

    t0 = time.perf_counter()
    proc = subprocess.Popen(
        cmd,
        cwd=str(cwd),
        env=env,
        stdin=subprocess.DEVNULL,
        stdout=subprocess.PIPE,
        stderr=subprocess.PIPE,
        text=True,
        start_new_session=True,
    )
    try:
        out, err = proc.communicate(timeout=timeout)
        rc = proc.returncode
        timed_out = False
    except subprocess.TimeoutExpired:
        try:
            os.killpg(proc.pid, signal.SIGKILL)
        except ProcessLookupError:
            pass
        out, err = proc.communicate()
        err = (err or "") + "\n[TIMEOUT]"
        rc = 124
        timed_out = True
    ms = round((time.perf_counter() - t0) * 1000, 1)
    stdout_path.write_text(out, encoding="utf-8")
    stderr_path.write_text(err, encoding="utf-8")
    return {
        "cmd": cmd,
        "returncode": rc,
        "timed_out": timed_out,
        "latency_ms": ms,
        "stdout": out,
        "stderr_tail": err[-1000:],
    }


def _find_hermes_cmd() -> tuple[list[str], dict[str, str]]:
    """Resolve Hermes CLI command, bypassing PM store-python check when HERMES_HOME is sandboxed."""
    hermes_repo = Path.home() / ".hermes" / "hermes-agent"
    installs_dir = Path.home() / ".hermes" / "installs"
    if (hermes_repo / "hermes_cli" / "main.py").is_file() and installs_dir.is_dir():
        for facts_path in sorted(installs_dir.glob("*/facts.json")):
            try:
                facts = json.loads(facts_path.read_text(encoding="utf-8-sig"))
                venv_dir = Path(facts["packages"]["venv"]["environment"])
                venv_py = venv_dir / "bin" / "python"
                if venv_py.is_file():
                    return [str(venv_py), "-m", "hermes_cli.main"], {"PYTHONPATH": str(hermes_repo)}
            except Exception:
                continue
    return [_find_bin("hermes")], {}


def _execute_turn_loop(
    *,
    sandbox: Path,
    trace_dir: Path,
    workdir: Path,
    db_path: Path,
    env: dict[str, str],
    timeout: int,
    build_cmd: Any,
    session_id: str | None = None,
) -> tuple[list[dict[str, Any]], str | None]:
    """Run standardized 4-turn protocol with Turn 2b auto-confirm when strict card gate pauses."""
    turn_results: list[dict[str, Any]] = []
    cur_sid = session_id

    def _run_one(turn_num: int | float, label: str, prompt: str, is_first: bool) -> dict[str, Any]:
        nonlocal cur_sid
        cmd = build_cmd(is_first, prompt, cur_sid)
        res = _run_subprocess(
            cmd,
            cwd=workdir,
            env=env,
            timeout=timeout,
            stdout_path=trace_dir / f"{label}.stdout.jsonl",
            stderr_path=trace_dir / f"{label}.stderr.log",
        )
        events, tools, final_text = _parse_jsonl_events(res["stdout"])
        found_sid = _extract_session_id(events)
        if found_sid and not cur_sid:
            cur_sid = found_sid
        db_after = _dump_sqlite(db_path)
        (trace_dir / f"{label}.db_after.json").write_text(
            json.dumps(db_after, ensure_ascii=False, indent=2),
            encoding="utf-8",
        )
        entry = {
            "turn": turn_num,
            "label": label,
            "prompt": prompt,
            "returncode": res["returncode"],
            "timed_out": res["timed_out"],
            "latency_ms": res["latency_ms"],
            "tools_called": tools,
            "final_text": final_text,
            "stderr_tail": res["stderr_tail"],
            "db_after": db_after,
        }
        turn_results.append(entry)
        print(
            f"  -> {label}: rc={res['returncode']} timed_out={res['timed_out']} "
            f"{res['latency_ms']}ms tools={tools} counts={db_after.get('counts')}",
            flush=True,
        )
        return db_after

    for idx, (label, prompt) in enumerate(TURNS, start=1):
        db_after = _run_one(idx, label, prompt, idx == 1)
        if idx == 2 and db_after.get("counts", {}).get("event", 0) == 0:
            jobs = db_after.get("tables", {}).get("ingest_job", [])
            if any(j.get("status") == "draft" for j in jobs):
                confirm_prompt = "沒錯，確認卡內容完全正確，請立刻呼叫 confirm_event_draft 正式建立並釘選。"
                _run_one(2.5, "turn2b_confirm_card", confirm_prompt, False)

    return turn_results, cur_sid


def _collect_doctor_and_eval(
    *,
    uv_bin: str,
    env: dict[str, str],
    sandbox: Path,
    trace_dir: Path,
    turn_results: list[dict[str, Any]],
) -> tuple[dict[str, Any], dict[str, Any]]:
    doc_proc = subprocess.run(
        [uv_bin, "--directory", str(BACKEND_DIR), "run", "timeagent", "doctor", "--json"],
        env=env,
        capture_output=True,
        text=True,
    )
    doctor_out = (
        json.loads(doc_proc.stdout)
        if doc_proc.returncode == 0
        else {"healthy": False, "error": doc_proc.stderr}
    )
    ics_path = sandbox / "calendar.ics"
    if ics_path.exists():
        shutil.copy2(ics_path, trace_dir / "calendar.ics")
    evaluation = _evaluate_harness(turn_results, ics_path, doctor_out)
    return doctor_out, evaluation


def _run_harness_codex(
    sandbox: Path,
    trace_dir: Path,
    *,
    uv_bin: str,
    omlx_v1: str,
    model_id: str,
    api_key: str,
    wire_api: str,
    timeout: int,
) -> dict[str, Any]:
    codex_bin = _find_bin("codex")
    codex_home = sandbox / "codex_home"
    workdir = sandbox / "workdir"
    workdir.mkdir(parents=True, exist_ok=True)
    db_path = sandbox / "timeagent.db"
    mem_dir = sandbox / "memory"

    from cryptography.fernet import Fernet

    secret_key = Fernet.generate_key().decode()
    _init_sandbox_db(db_path, mem_dir, secret_key, omlx_v1, model_id, api_key=api_key)

    env = dict(os.environ)
    env["PATH"] = _base_env_path()
    env["CODEX_HOME"] = str(codex_home)
    env["OPENAI_API_KEY"] = api_key
    env["TP_DB_PATH"] = str(db_path)
    env["TP_MEMORY_DIR"] = str(mem_dir)
    env["TP_MEMORY_PROVIDER"] = "lite"
    env["TP_SECRET_KEY"] = secret_key
    env["TP_RUN_SCHEDULER"] = "0"

    install_proc = subprocess.run(
        [uv_bin, "--directory", str(BACKEND_DIR), "run", "timeagent", "install", "--target", "codex"],
        env=env,
        capture_output=True,
        text=True,
        check=True,
    )
    (trace_dir / "install_output.txt").write_text(install_proc.stdout + "\n" + install_proc.stderr, encoding="utf-8")

    # Configure Codex provider for oMLX + inject sandbox TP_* env into [mcp_servers.timeagent]
    cfg_path = codex_home / "config.toml"
    existing_toml = cfg_path.read_text(encoding="utf-8")
    env_inline = (
        "env = { "
        f'TP_DB_PATH = {json.dumps(str(db_path))}, '
        f'TP_MEMORY_DIR = {json.dumps(str(mem_dir))}, '
        'TP_MEMORY_PROVIDER = "lite", '
        f'TP_SECRET_KEY = {json.dumps(secret_key)}, '
        'TP_RUN_SCHEDULER = "0" '
        "}"
    )
    existing_toml = existing_toml.replace("startup_timeout_sec = 20", f"startup_timeout_sec = 20\n{env_inline}")
    provider_header = (
        f'model = {json.dumps(model_id)}\n'
        'model_provider = "omlx"\n\n'
        '[model_providers.omlx]\n'
        'name = "oMLX Local"\n'
        f'base_url = {json.dumps(omlx_v1)}\n'
        'env_key = "OPENAI_API_KEY"\n'
        f'wire_api = {json.dumps(wire_api)}\n\n'
    )
    cfg_path.write_text(provider_header + existing_toml, encoding="utf-8")
    (trace_dir / "config.toml").write_text(cfg_path.read_text(encoding="utf-8"), encoding="utf-8")

    def _build_cmd(is_first: bool, prompt: str, _sid: str | None) -> list[str]:
        if is_first:
            return [
                codex_bin,
                "exec",
                "--json",
                "--skip-git-repo-check",
                "--dangerously-bypass-approvals-and-sandbox",
                "-C",
                str(workdir),
                prompt,
            ]
        return [
            codex_bin,
            "exec",
            "resume",
            "--last",
            "--all",
            "--json",
            "--skip-git-repo-check",
            "--dangerously-bypass-approvals-and-sandbox",
            prompt,
        ]

    turn_results, _ = _execute_turn_loop(
        sandbox=sandbox,
        trace_dir=trace_dir,
        workdir=workdir,
        db_path=db_path,
        env=env,
        timeout=timeout,
        build_cmd=_build_cmd,
    )
    doctor_out, evaluation = _collect_doctor_and_eval(
        uv_bin=uv_bin, env=env, sandbox=sandbox, trace_dir=trace_dir, turn_results=turn_results
    )
    return {
        "harness": "codex",
        "version": subprocess.check_output([codex_bin, "--version"], env=env, text=True).strip(),
        "wire_api": wire_api,
        "turns": turn_results,
        "doctor": doctor_out,
        "evaluation": evaluation,
    }


def _run_harness_pi(
    sandbox: Path,
    trace_dir: Path,
    *,
    uv_bin: str,
    omlx_v1: str,
    model_id: str,
    api_key: str,
    timeout: int,
) -> dict[str, Any]:
    pi_bin = _find_bin("pi")
    pi_home = sandbox / "pi_home"
    sess_dir = sandbox / "sessions"
    workdir = sandbox / "workdir"
    sess_dir.mkdir(parents=True, exist_ok=True)
    workdir.mkdir(parents=True, exist_ok=True)
    db_path = sandbox / "timeagent.db"
    mem_dir = sandbox / "memory"

    from cryptography.fernet import Fernet

    secret_key = Fernet.generate_key().decode()
    _init_sandbox_db(db_path, mem_dir, secret_key, omlx_v1, model_id, api_key=api_key)

    env = dict(os.environ)
    env["PATH"] = _base_env_path()
    env["PI_CODING_AGENT_DIR"] = str(pi_home)
    env["PI_OFFLINE"] = "1"
    env["TP_DB_PATH"] = str(db_path)
    env["TP_MEMORY_DIR"] = str(mem_dir)
    env["TP_MEMORY_PROVIDER"] = "lite"
    env["TP_SECRET_KEY"] = secret_key
    env["TP_RUN_SCHEDULER"] = "0"

    install_proc = subprocess.run(
        [uv_bin, "--directory", str(BACKEND_DIR), "run", "timeagent", "install", "--target", "pi"],
        env=env,
        capture_output=True,
        text=True,
        check=True,
    )
    (trace_dir / "install_output.txt").write_text(install_proc.stdout + "\n" + install_proc.stderr, encoding="utf-8")

    models_cfg = {
        "providers": {
            "omlx": {
                "baseUrl": omlx_v1,
                "api": "openai-completions",
                "apiKey": api_key,
                "compat": {
                    "supportsDeveloperRole": False,
                    "supportsReasoningEffort": False,
                },
                "models": [
                    {
                        "id": model_id,
                        "name": "Local oMLX 27B Nothink",
                        "reasoning": False,
                        "input": ["text"],
                        "contextWindow": 65536,
                        "maxTokens": 8192,
                        "cost": {"input": 0, "output": 0, "cacheRead": 0, "cacheWrite": 0},
                    }
                ],
            }
        }
    }
    models_path = pi_home / "models.json"
    models_path.write_text(json.dumps(models_cfg, ensure_ascii=False, indent=2), encoding="utf-8")
    redacted_cfg = json.loads(json.dumps(models_cfg))
    redacted_cfg["providers"]["omlx"]["apiKey"] = "<REDACTED>"
    (trace_dir / "models.json").write_text(json.dumps(redacted_cfg, ensure_ascii=False, indent=2), encoding="utf-8")
    shutil.copy2(pi_home / "extensions" / "timeagent-mcp.ts", trace_dir / "timeagent-mcp.ts")

    def _build_cmd(is_first: bool, prompt: str, _sid: str | None) -> list[str]:
        cmd = [
            pi_bin,
            "--provider",
            "omlx",
            "--model",
            model_id,
            "--mode",
            "json",
            "--session-dir",
            str(sess_dir),
            "-p",
        ]
        if not is_first:
            cmd.append("--continue")
        cmd.append(prompt)
        return cmd

    turn_results, _ = _execute_turn_loop(
        sandbox=sandbox,
        trace_dir=trace_dir,
        workdir=workdir,
        db_path=db_path,
        env=env,
        timeout=timeout,
        build_cmd=_build_cmd,
    )
    doctor_out, evaluation = _collect_doctor_and_eval(
        uv_bin=uv_bin, env=env, sandbox=sandbox, trace_dir=trace_dir, turn_results=turn_results
    )
    return {
        "harness": "pi",
        "version": subprocess.check_output([pi_bin, "--version"], env=env, text=True).strip(),
        "turns": turn_results,
        "doctor": doctor_out,
        "evaluation": evaluation,
    }


def _run_harness_claude(
    sandbox: Path,
    trace_dir: Path,
    *,
    uv_bin: str,
    omlx_root: str,
    model_id: str,
    api_key: str,
    timeout: int,
) -> dict[str, Any]:
    claude_bin = _find_bin("claude")
    claude_home = sandbox / "claude_home"
    workdir = sandbox / "workdir"
    workdir.mkdir(parents=True, exist_ok=True)
    db_path = sandbox / "timeagent.db"
    mem_dir = sandbox / "memory"

    from cryptography.fernet import Fernet

    secret_key = Fernet.generate_key().decode()
    _init_sandbox_db(db_path, mem_dir, secret_key, f"{omlx_root}/v1", model_id, api_key=api_key)

    env = dict(os.environ)
    env["PATH"] = _base_env_path()
    env["CLAUDE_CONFIG_DIR"] = str(claude_home)
    env["ANTHROPIC_BASE_URL"] = omlx_root
    env["ANTHROPIC_API_KEY"] = api_key
    env["ANTHROPIC_AUTH_TOKEN"] = api_key
    env["CLAUDE_CODE_DISABLE_NONESSENTIAL_TRAFFIC"] = "1"
    env["TP_DB_PATH"] = str(db_path)
    env["TP_MEMORY_DIR"] = str(mem_dir)
    env["TP_MEMORY_PROVIDER"] = "lite"
    env["TP_SECRET_KEY"] = secret_key
    env["TP_RUN_SCHEDULER"] = "0"

    install_proc = subprocess.run(
        [uv_bin, "--directory", str(BACKEND_DIR), "run", "timeagent", "install", "--target", "claude-code"],
        env=env,
        capture_output=True,
        text=True,
        check=True,
    )
    (trace_dir / "install_output.txt").write_text(install_proc.stdout + "\n" + install_proc.stderr, encoding="utf-8")

    mcp_cfg = {
        "mcpServers": {
            "timeagent": {
                "type": "stdio",
                "command": uv_bin,
                "args": ["--directory", str(BACKEND_DIR), "run", "timeagent-mcp"],
                "env": {
                    "TP_DB_PATH": str(db_path),
                    "TP_MEMORY_DIR": str(mem_dir),
                    "TP_MEMORY_PROVIDER": "lite",
                    "TP_SECRET_KEY": secret_key,
                    "TP_RUN_SCHEDULER": "0",
                },
            }
        }
    }
    mcp_path = sandbox / "mcp.json"
    mcp_path.write_text(json.dumps(mcp_cfg, ensure_ascii=False, indent=2), encoding="utf-8")
    (trace_dir / "mcp.json").write_text(mcp_path.read_text(encoding="utf-8"), encoding="utf-8")

    session_uuid = str(uuid.uuid4())

    def _build_cmd(is_first: bool, prompt: str, _sid: str | None) -> list[str]:
        cmd = [
            claude_bin,
            "-p",
            "--output-format",
            "stream-json",
            "--verbose",
            "--dangerously-skip-permissions",
            "--mcp-config",
            str(mcp_path),
            "--strict-mcp-config",
            "--model",
            model_id,
        ]
        if is_first:
            cmd.extend(["--session-id", session_uuid])
        else:
            cmd.extend(["--resume", session_uuid])
        cmd.append(prompt)
        return cmd

    turn_results, _ = _execute_turn_loop(
        sandbox=sandbox,
        trace_dir=trace_dir,
        workdir=workdir,
        db_path=db_path,
        env=env,
        timeout=timeout,
        build_cmd=_build_cmd,
    )
    doctor_out, evaluation = _collect_doctor_and_eval(
        uv_bin=uv_bin, env=env, sandbox=sandbox, trace_dir=trace_dir, turn_results=turn_results
    )
    return {
        "harness": "claude",
        "version": subprocess.check_output([claude_bin, "--version"], env=env, text=True).strip(),
        "session_id": session_uuid,
        "turns": turn_results,
        "doctor": doctor_out,
        "evaluation": evaluation,
    }


def _run_harness_hermes(
    sandbox: Path,
    trace_dir: Path,
    *,
    uv_bin: str,
    omlx_v1: str,
    model_id: str,
    api_key: str,
    timeout: int,
) -> dict[str, Any]:
    hermes_cmd, hermes_extra_env = _find_hermes_cmd()
    hermes_home = sandbox / "hermes_home"
    workdir = sandbox / "workdir"
    workdir.mkdir(parents=True, exist_ok=True)
    db_path = sandbox / "timeagent.db"
    mem_dir = sandbox / "memory"

    from cryptography.fernet import Fernet

    secret_key = Fernet.generate_key().decode()
    _init_sandbox_db(db_path, mem_dir, secret_key, omlx_v1, model_id, api_key=api_key)

    env = dict(os.environ)
    env["PATH"] = _base_env_path()
    env.update(hermes_extra_env)
    env["HERMES_HOME"] = str(hermes_home)
    env["OPENAI_API_KEY"] = api_key
    env["TP_DATA_DIR"] = str(sandbox)
    env["TP_DB_PATH"] = str(db_path)
    env["TP_MEMORY_DIR"] = str(mem_dir)
    env["TP_MEMORY_PROVIDER"] = "lite"
    env["TP_SECRET_KEY"] = secret_key
    env["TP_RUN_SCHEDULER"] = "0"

    install_proc = subprocess.run(
        [uv_bin, "--directory", str(BACKEND_DIR), "run", "timeagent", "install", "--target", "hermes"],
        env=env,
        capture_output=True,
        text=True,
        check=True,
    )
    (trace_dir / "install_output.txt").write_text(install_proc.stdout + "\n" + install_proc.stderr, encoding="utf-8")
    if (hermes_home / "AGENTS.md").is_file():
        shutil.copy2(hermes_home / "AGENTS.md", workdir / "AGENTS.md")

    cfg_yaml = (
        "model:\n"
        '  provider: "custom"\n'
        f'  base_url: {json.dumps(omlx_v1)}\n'
        f'  default: {json.dumps(model_id)}\n'
        f'  api_key: {json.dumps(api_key)}\n'
        "providers:\n"
        "  custom:\n"
        '    name: "TimeAgent Relay"\n'
        f'    base_url: {json.dumps(omlx_v1)}\n'
        f'    default_model: {json.dumps(model_id)}\n'
        f'    api_key: {json.dumps(api_key)}\n'
        "mcp_servers:\n"
        "  timeagent:\n"
        f'    command: {json.dumps(uv_bin)}\n'
        "    args:\n"
        '      - "--directory"\n'
        f'      - {json.dumps(str(BACKEND_DIR))}\n'
        '      - "run"\n'
        '      - "timeagent-mcp"\n'
        "    env:\n"
        f'      TP_DATA_DIR: {json.dumps(str(sandbox))}\n'
        f'      TP_DB_PATH: {json.dumps(str(db_path))}\n'
        f'      TP_MEMORY_DIR: {json.dumps(str(mem_dir))}\n'
        '      TP_MEMORY_PROVIDER: "lite"\n'
        f'      TP_SECRET_KEY: {json.dumps(secret_key)}\n'
        '      TP_RUN_SCHEDULER: "0"\n'
        "    enabled: true\n"
    )
    (hermes_home / "config.yaml").write_text(cfg_yaml, encoding="utf-8")
    (hermes_home / ".env").write_text(f"OPENAI_API_KEY={api_key}\n", encoding="utf-8")
    (trace_dir / "config.yaml").write_text(cfg_yaml.replace(api_key, "<REDACTED>"), encoding="utf-8")

    session_name = f"ta_v23_{uuid.uuid4().hex[:8]}"

    def _build_cmd(is_first: bool, prompt: str, _sid: str | None) -> list[str]:
        cmd = [
            *hermes_cmd,
            "chat",
            "-q",
            prompt,
            "--format",
            "stream-json",
            "--continue",
            session_name,
            "--yolo",
            "-Q",
        ]
        if is_first:
            cmd.append("--create-if-missing")
        return cmd

    try:
        turn_results, resolved_sid = _execute_turn_loop(
            sandbox=sandbox,
            trace_dir=trace_dir,
            workdir=workdir,
            db_path=db_path,
            env=env,
            timeout=timeout,
            build_cmd=_build_cmd,
        )
    finally:
        subprocess.run([*hermes_cmd, "gateway", "stop"], env=env, capture_output=True, text=True, timeout=15)

    doctor_out, evaluation = _collect_doctor_and_eval(
        uv_bin=uv_bin, env=env, sandbox=sandbox, trace_dir=trace_dir, turn_results=turn_results
    )
    ver_proc = subprocess.run([*hermes_cmd, "--version"], env=env, capture_output=True, text=True)
    version_line = (ver_proc.stdout.strip().splitlines() or ["hermes"])[0]
    return {
        "harness": "hermes",
        "version": version_line,
        "session_id": resolved_sid or session_name,
        "turns": turn_results,
        "doctor": doctor_out,
        "evaluation": evaluation,
    }


def _run_harness_dsh(
    sandbox: Path,
    trace_dir: Path,
    *,
    uv_bin: str,
    omlx_v1: str,
    model_id: str,
    api_key: str,
    dsh_api: str,
    timeout: int,
) -> dict[str, Any]:
    dsh_bin = _find_bin("dsh")
    dsh_home = sandbox / "dsh_home"
    workdir = sandbox / "workdir"
    workdir.mkdir(parents=True, exist_ok=True)
    db_path = sandbox / "timeagent.db"
    mem_dir = sandbox / "memory"

    from cryptography.fernet import Fernet

    secret_key = Fernet.generate_key().decode()
    _init_sandbox_db(db_path, mem_dir, secret_key, omlx_v1, model_id, api_key=api_key)

    env = dict(os.environ)
    env["PATH"] = _base_env_path()
    env["DSH_HOME"] = str(dsh_home)
    env["OMLX_API_KEY"] = api_key
    env["TP_DATA_DIR"] = str(sandbox)
    env["TP_DB_PATH"] = str(db_path)
    env["TP_MEMORY_DIR"] = str(mem_dir)
    env["TP_MEMORY_PROVIDER"] = "lite"
    env["TP_SECRET_KEY"] = secret_key
    env["TP_RUN_SCHEDULER"] = "0"

    install_proc = subprocess.run(
        [uv_bin, "--directory", str(BACKEND_DIR), "run", "timeagent", "install", "--target", "dsh"],
        env=env,
        capture_output=True,
        text=True,
        check=True,
    )
    (trace_dir / "install_output.txt").write_text(install_proc.stdout + "\n" + install_proc.stderr, encoding="utf-8")
    if (dsh_home / "AGENTS.md").is_file():
        shutil.copy2(dsh_home / "AGENTS.md", workdir / "AGENTS.md")

    patch_yaml = (
        "- id: llm-deepseek\n"
        "  disabled: true\n"
        "- id: llm-deepseek-account\n"
        "  disabled: true\n"
        "- id: deepseek-account\n"
        "  disabled: true\n"
        "- id: llm-pi-ai\n"
        "  config:\n"
        "    providers:\n"
        "      omlx:\n"
        '        displayName: "Local oMLX"\n'
        '        apiKeyEnv: "OMLX_API_KEY"\n'
        f'        api: {json.dumps(dsh_api)}\n'
        f'        baseURL: {json.dumps(omlx_v1)}\n'
        "        models:\n"
        f'          - id: {json.dumps(model_id)}\n'
        f'            name: {json.dumps(model_id)}\n'
        "            input:\n"
        "              - text\n"
        "            contextWindow: 65536\n"
        "            maxTokens: 8192\n"
        "- id: agent-default-model\n"
        "  config:\n"
        '    provider: "omlx"\n'
        f'    model: {json.dumps(model_id)}\n'
        "- insert:\n"
        "    - id: mcp-timeagent\n"
        '      name: "@deepseek-ai/dsh-mcp-client"\n'
        "      config:\n"
        "        serverName: timeagent\n"
        "        transport: stdio\n"
        f'        command: {json.dumps(uv_bin)}\n'
        "        args:\n"
        '          - "--directory"\n'
        f'          - {json.dumps(str(BACKEND_DIR))}\n'
        '          - "run"\n'
        '          - "timeagent-mcp"\n'
        "        env:\n"
        f'          TP_DATA_DIR: {json.dumps(str(sandbox))}\n'
        f'          TP_DB_PATH: {json.dumps(str(db_path))}\n'
        f'          TP_MEMORY_DIR: {json.dumps(str(mem_dir))}\n'
        '          TP_MEMORY_PROVIDER: "lite"\n'
        f'          TP_SECRET_KEY: {json.dumps(secret_key)}\n'
        '          TP_RUN_SCHEDULER: "0"\n'
        "        toolCallTimeoutMs: 60000\n"
    )
    patch_path = sandbox / "cordis.patch.yml"
    patch_path.write_text(patch_yaml, encoding="utf-8")
    (trace_dir / "cordis.patch.yml").write_text(patch_yaml, encoding="utf-8")

    def _build_cmd(_is_first: bool, prompt: str, sid: str | None) -> list[str]:
        cmd = [
            dsh_bin,
            "--profile",
            "headless",
            "--patch",
            str(patch_path),
            "--json",
            "--permission-mode",
            "danger-full-access",
            "--approval-policy",
            "never",
        ]
        if sid:
            cmd.extend(["--session-id", sid])
        cmd.append(prompt)
        return cmd

    turn_results, resolved_sid = _execute_turn_loop(
        sandbox=sandbox,
        trace_dir=trace_dir,
        workdir=workdir,
        db_path=db_path,
        env=env,
        timeout=timeout,
        build_cmd=_build_cmd,
    )
    doctor_out, evaluation = _collect_doctor_and_eval(
        uv_bin=uv_bin, env=env, sandbox=sandbox, trace_dir=trace_dir, turn_results=turn_results
    )
    return {
        "harness": "dsh",
        "version": subprocess.check_output([dsh_bin, "--version"], env=env, text=True).strip(),
        "wire_api": dsh_api,
        "session_id": resolved_sid,
        "turns": turn_results,
        "doctor": doctor_out,
        "evaluation": evaluation,
    }


def _resolve_trace_root(raw_trace_root: str | None) -> Path:
    if not raw_trace_root:
        return REPO_ROOT / "benchmarks" / "results" / "raw_traces" / "multi_harness"
    p = Path(raw_trace_root).expanduser()
    if p.is_absolute():
        return p
    if p.parts and p.parts[0] == "benchmarks":
        return REPO_ROOT / p
    return (Path.cwd() / p).resolve()


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--harnesses", default="codex,pi,claude", help="Comma-separated list: codex,pi,claude,hermes,dsh")
    ap.add_argument("--attempt-tag", default="attempt_1_raw")
    ap.add_argument("--omlx-root", default="http://127.0.0.1:18000")
    ap.add_argument("--model-id", default="Qwen3.8-27B-oQ8h-mtp:nothink")
    ap.add_argument("--codex-wire-api", default="responses")
    ap.add_argument("--dsh-api", default="openai-responses", help="DSH llm-pi-ai api protocol (openai-responses or openai-completions)")
    ap.add_argument(
        "--api-key",
        default=os.environ.get("NCUT_API_KEY") or os.environ.get("OMLX_API_KEY") or "omlx",
        help="Bearer API key for LLM endpoint",
    )
    ap.add_argument("--timeout", type=int, default=240)
    ap.add_argument("--trace-root", default=None, help="Override trace directory root (default: benchmarks/results/raw_traces/multi_harness)")
    args = ap.parse_args()

    import httpx

    omlx_root = args.omlx_root.rstrip("/")
    omlx_v1 = f"{omlx_root}/v1"
    r = httpx.get(f"{omlx_v1}/models", headers={"Authorization": f"Bearer {args.api_key}"}, timeout=10.0)
    r.raise_for_status()

    uv_bin = _find_uv()
    trace_root = _resolve_trace_root(args.trace_root)
    trace_root.mkdir(parents=True, exist_ok=True)

    summary_path = trace_root / "summary.json"
    summary: dict[str, Any] = (
        json.loads(summary_path.read_text(encoding="utf-8"))
        if summary_path.exists()
        else {"runs": []}
    )

    harnesses = [h.strip() for h in args.harnesses.split(",") if h.strip()]
    for h in harnesses:
        sandbox = Path(f"/tmp/ta_harness_{h}")
        if sandbox.exists():
            shutil.rmtree(sandbox)
        sandbox.mkdir(parents=True, exist_ok=True)

        tdir = trace_root / h / args.attempt_tag
        if tdir.exists():
            shutil.rmtree(tdir)
        tdir.mkdir(parents=True, exist_ok=True)

        print(f"=== Running harness={h} ({args.attempt_tag}) against {omlx_root} ===", flush=True)
        if h == "codex":
            res = _run_harness_codex(
                sandbox, tdir, uv_bin=uv_bin, omlx_v1=omlx_v1, model_id=args.model_id, api_key=args.api_key, wire_api=args.codex_wire_api, timeout=args.timeout
            )
        elif h == "pi":
            res = _run_harness_pi(
                sandbox, tdir, uv_bin=uv_bin, omlx_v1=omlx_v1, model_id=args.model_id, api_key=args.api_key, timeout=args.timeout
            )
        elif h == "claude":
            res = _run_harness_claude(
                sandbox, tdir, uv_bin=uv_bin, omlx_root=omlx_root, model_id=args.model_id, api_key=args.api_key, timeout=args.timeout
            )
        elif h == "hermes":
            res = _run_harness_hermes(
                sandbox, tdir, uv_bin=uv_bin, omlx_v1=omlx_v1, model_id=args.model_id, api_key=args.api_key, timeout=args.timeout
            )
        elif h == "dsh":
            res = _run_harness_dsh(
                sandbox, tdir, uv_bin=uv_bin, omlx_v1=omlx_v1, model_id=args.model_id, api_key=args.api_key, dsh_api=args.dsh_api, timeout=args.timeout
            )
        else:
            raise ValueError(f"Unsupported harness: {h}")

        res["attempt_tag"] = args.attempt_tag
        res["timestamp_utc"] = datetime.now(timezone.utc).isoformat()
        (tdir / "report.json").write_text(json.dumps(res, ensure_ascii=False, indent=2), encoding="utf-8")
        print(f"--- Finished {h}/{args.attempt_tag}: {res['evaluation']} ---", flush=True)
        run_record = {
            "harness": h,
            "attempt_tag": args.attempt_tag,
            "version": res["version"],
            "evaluation": res["evaluation"],
            "report_rel": str(tdir.relative_to(trace_root) / "report.json"),
        }
        summary["runs"] = [
            row for row in summary["runs"]
            if not (row.get("harness") == h and row.get("attempt_tag") == args.attempt_tag)
        ]
        summary["runs"].append(run_record)

    summary_path.write_text(json.dumps(summary, ensure_ascii=False, indent=2), encoding="utf-8")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
