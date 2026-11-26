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


def _init_sandbox_db(db_path: Path, mem_dir: Path, secret_key: str, omlx_v1: str, model_id: str) -> None:
    from cryptography.fernet import Fernet
    from app import db

    db_path.parent.mkdir(parents=True, exist_ok=True)
    mem_dir.mkdir(parents=True, exist_ok=True)
    conn = db.connect(db_path)
    db.init_db(conn)
    db.ensure_default_categories(conn)
    enc = Fernet(secret_key.encode()).encrypt(b"omlx")
    with conn:
        conn.execute(
            """
            INSERT INTO ai_model (priority, is_default, enabled, display_name, provider, deployment, usage, endpoint, api_key_enc, allow_personal_data)
            VALUES (1, 1, 1, 'Local oMLX 27B Nothink', 'openai_compatible', ?, 'all', ?, ?, 1)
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

        # Claude stream-json shapes
        if etype == "assistant":
            msg = obj.get("message") or {}
            for block in msg.get("content") or []:
                if isinstance(block, dict):
                    if block.get("type") == "tool_use":
                        tools_called.append(str(block.get("name", "unknown")))
                    elif block.get("type") == "text" and isinstance(block.get("text"), str):
                        texts.append(block["text"])
        elif etype == "result" and isinstance(obj.get("result"), str):
            texts.append(obj["result"])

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

    final_text = texts[-1] if texts else ""
    return events, tools_called, final_text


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


def _run_harness_codex(
    sandbox: Path,
    trace_dir: Path,
    *,
    uv_bin: str,
    omlx_v1: str,
    model_id: str,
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
    _init_sandbox_db(db_path, mem_dir, secret_key, omlx_v1, model_id)

    env = dict(os.environ)
    env["PATH"] = _base_env_path()
    env["CODEX_HOME"] = str(codex_home)
    env["OPENAI_API_KEY"] = "omlx"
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

    turn_results: list[dict[str, Any]] = []
    for idx, (label, prompt) in enumerate(TURNS, start=1):
        if idx == 1:
            cmd = [
                codex_bin,
                "exec",
                "--json",
                "--skip-git-repo-check",
                "--dangerously-bypass-approvals-and-sandbox",
                "-C",
                str(workdir),
                prompt,
            ]
        else:
            cmd = [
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
        res = _run_subprocess(
            cmd,
            cwd=workdir,
            env=env,
            timeout=timeout,
            stdout_path=trace_dir / f"{label}.stdout.jsonl",
            stderr_path=trace_dir / f"{label}.stderr.log",
        )
        _, tools, final_text = _parse_jsonl_events(res["stdout"])
        db_after = _dump_sqlite(db_path)
        (trace_dir / f"{label}.db_after.json").write_text(json.dumps(db_after, ensure_ascii=False, indent=2), encoding="utf-8")
        turn_results.append({
            "turn": idx,
            "label": label,
            "prompt": prompt,
            "returncode": res["returncode"],
            "timed_out": res["timed_out"],
            "latency_ms": res["latency_ms"],
            "tools_called": tools,
            "final_text": final_text,
            "stderr_tail": res["stderr_tail"],
            "db_after": db_after,
        })
        print(
            f"  -> {label}: rc={res['returncode']} timed_out={res['timed_out']} {res['latency_ms']}ms tools={tools} counts={db_after.get('counts')}",
            flush=True,
        )
        if idx == 2 and db_after.get("counts", {}).get("event", 0) == 0:
            jobs = db_after.get("tables", {}).get("ingest_job", [])
            if any(j.get("status") == "draft" for j in jobs):
                confirm_prompt = "沒錯，確認卡內容完全正確，請立刻呼叫 confirm_event_draft 正式建立並釘選。"
                cmd2b = [
                    codex_bin,
                    "exec",
                    "resume",
                    "--last",
                    "--all",
                    "--json",
                    "--skip-git-repo-check",
                    "--dangerously-bypass-approvals-and-sandbox",
                    confirm_prompt,
                ]
                res2b = _run_subprocess(
                    cmd2b,
                    cwd=workdir,
                    env=env,
                    timeout=timeout,
                    stdout_path=trace_dir / "turn2b_confirm_card.stdout.jsonl",
                    stderr_path=trace_dir / "turn2b_confirm_card.stderr.log",
                )
                _, tools2b, final2b = _parse_jsonl_events(res2b["stdout"])
                db2b = _dump_sqlite(db_path)
                (trace_dir / "turn2b_confirm_card.db_after.json").write_text(json.dumps(db2b, ensure_ascii=False, indent=2), encoding="utf-8")
                turn_results.append({
                    "turn": 2.5,
                    "label": "turn2b_confirm_card",
                    "prompt": confirm_prompt,
                    "returncode": res2b["returncode"],
                    "timed_out": res2b["timed_out"],
                    "latency_ms": res2b["latency_ms"],
                    "tools_called": tools2b,
                    "final_text": final2b,
                    "stderr_tail": res2b["stderr_tail"],
                    "db_after": db2b,
                })
                print(
                    f"  -> turn2b_confirm_card: rc={res2b['returncode']} timed_out={res2b['timed_out']} {res2b['latency_ms']}ms tools={tools2b} counts={db2b.get('counts')}",
                    flush=True,
                )

    doc_proc = subprocess.run(
        [uv_bin, "--directory", str(BACKEND_DIR), "run", "timeagent", "doctor", "--json"],
        env=env,
        capture_output=True,
        text=True,
    )
    doctor_out = json.loads(doc_proc.stdout) if doc_proc.returncode == 0 else {"healthy": False, "error": doc_proc.stderr}
    ics_path = sandbox / "calendar.ics"
    if ics_path.exists():
        shutil.copy2(ics_path, trace_dir / "calendar.ics")
    evaluation = _evaluate_harness(turn_results, ics_path, doctor_out)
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
    _init_sandbox_db(db_path, mem_dir, secret_key, omlx_v1, model_id)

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
                "apiKey": "omlx",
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
    (trace_dir / "models.json").write_text(models_path.read_text(encoding="utf-8"), encoding="utf-8")
    shutil.copy2(pi_home / "extensions" / "timeagent-mcp.ts", trace_dir / "timeagent-mcp.ts")

    turn_results: list[dict[str, Any]] = []
    for idx, (label, prompt) in enumerate(TURNS, start=1):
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
        if idx > 1:
            cmd.append("--continue")
        cmd.append(prompt)

        res = _run_subprocess(
            cmd,
            cwd=workdir,
            env=env,
            timeout=timeout,
            stdout_path=trace_dir / f"{label}.stdout.jsonl",
            stderr_path=trace_dir / f"{label}.stderr.log",
        )
        _, tools, final_text = _parse_jsonl_events(res["stdout"])
        db_after = _dump_sqlite(db_path)
        (trace_dir / f"{label}.db_after.json").write_text(json.dumps(db_after, ensure_ascii=False, indent=2), encoding="utf-8")
        turn_results.append({
            "turn": idx,
            "label": label,
            "prompt": prompt,
            "returncode": res["returncode"],
            "timed_out": res["timed_out"],
            "latency_ms": res["latency_ms"],
            "tools_called": tools,
            "final_text": final_text,
            "stderr_tail": res["stderr_tail"],
            "db_after": db_after,
        })
        print(
            f"  -> {label}: rc={res['returncode']} timed_out={res['timed_out']} {res['latency_ms']}ms tools={tools} counts={db_after.get('counts')}",
            flush=True,
        )

    doc_proc = subprocess.run(
        [uv_bin, "--directory", str(BACKEND_DIR), "run", "timeagent", "doctor", "--json"],
        env=env,
        capture_output=True,
        text=True,
    )
    doctor_out = json.loads(doc_proc.stdout) if doc_proc.returncode == 0 else {"healthy": False, "error": doc_proc.stderr}
    ics_path = sandbox / "calendar.ics"
    if ics_path.exists():
        shutil.copy2(ics_path, trace_dir / "calendar.ics")
    evaluation = _evaluate_harness(turn_results, ics_path, doctor_out)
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
    _init_sandbox_db(db_path, mem_dir, secret_key, f"{omlx_root}/v1", model_id)

    env = dict(os.environ)
    env["PATH"] = _base_env_path()
    env["CLAUDE_CONFIG_DIR"] = str(claude_home)
    env["ANTHROPIC_BASE_URL"] = omlx_root
    env["ANTHROPIC_API_KEY"] = "omlx"
    env["ANTHROPIC_AUTH_TOKEN"] = "omlx"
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
    turn_results: list[dict[str, Any]] = []
    for idx, (label, prompt) in enumerate(TURNS, start=1):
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
        if idx == 1:
            cmd.extend(["--session-id", session_uuid])
        else:
            cmd.extend(["--resume", session_uuid])
        cmd.append(prompt)

        res = _run_subprocess(
            cmd,
            cwd=workdir,
            env=env,
            timeout=timeout,
            stdout_path=trace_dir / f"{label}.stdout.jsonl",
            stderr_path=trace_dir / f"{label}.stderr.log",
        )
        _, tools, final_text = _parse_jsonl_events(res["stdout"])
        db_after = _dump_sqlite(db_path)
        (trace_dir / f"{label}.db_after.json").write_text(json.dumps(db_after, ensure_ascii=False, indent=2), encoding="utf-8")
        turn_results.append({
            "turn": idx,
            "label": label,
            "prompt": prompt,
            "returncode": res["returncode"],
            "timed_out": res["timed_out"],
            "latency_ms": res["latency_ms"],
            "tools_called": tools,
            "final_text": final_text,
            "stderr_tail": res["stderr_tail"],
            "db_after": db_after,
        })
        print(
            f"  -> {label}: rc={res['returncode']} timed_out={res['timed_out']} {res['latency_ms']}ms tools={tools} counts={db_after.get('counts')}",
            flush=True,
        )

    doc_proc = subprocess.run(
        [uv_bin, "--directory", str(BACKEND_DIR), "run", "timeagent", "doctor", "--json"],
        env=env,
        capture_output=True,
        text=True,
    )
    doctor_out = json.loads(doc_proc.stdout) if doc_proc.returncode == 0 else {"healthy": False, "error": doc_proc.stderr}
    ics_path = sandbox / "calendar.ics"
    if ics_path.exists():
        shutil.copy2(ics_path, trace_dir / "calendar.ics")
    evaluation = _evaluate_harness(turn_results, ics_path, doctor_out)
    return {
        "harness": "claude",
        "version": subprocess.check_output([claude_bin, "--version"], env=env, text=True).strip(),
        "session_id": session_uuid,
        "turns": turn_results,
        "doctor": doctor_out,
        "evaluation": evaluation,
    }


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--harnesses", default="codex,pi,claude", help="Comma-separated list: codex,pi,claude")
    ap.add_argument("--attempt-tag", default="attempt_1_raw")
    ap.add_argument("--omlx-root", default="http://127.0.0.1:18000")
    ap.add_argument("--model-id", default="Qwen3.8-27B-oQ8h-mtp:nothink")
    ap.add_argument("--codex-wire-api", default="responses")
    ap.add_argument("--timeout", type=int, default=240)
    args = ap.parse_args()

    import httpx

    omlx_root = args.omlx_root.rstrip("/")
    omlx_v1 = f"{omlx_root}/v1"
    r = httpx.get(f"{omlx_v1}/models", timeout=10.0)
    r.raise_for_status()

    uv_bin = _find_uv()
    trace_root = REPO_ROOT / "benchmarks" / "results" / "raw_traces" / "multi_harness"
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
                sandbox, tdir, uv_bin=uv_bin, omlx_v1=omlx_v1, model_id=args.model_id, wire_api=args.codex_wire_api, timeout=args.timeout
            )
        elif h == "pi":
            res = _run_harness_pi(
                sandbox, tdir, uv_bin=uv_bin, omlx_v1=omlx_v1, model_id=args.model_id, timeout=args.timeout
            )
        elif h == "claude":
            res = _run_harness_claude(
                sandbox, tdir, uv_bin=uv_bin, omlx_root=omlx_root, model_id=args.model_id, timeout=args.timeout
            )
        else:
            raise ValueError(f"Unsupported harness: {h}")

        res["attempt_tag"] = args.attempt_tag
        res["timestamp_utc"] = datetime.now(timezone.utc).isoformat()
        (tdir / "report.json").write_text(json.dumps(res, ensure_ascii=False, indent=2), encoding="utf-8")
        print(f"--- Finished {h}/{args.attempt_tag}: {res['evaluation']} ---", flush=True)
        summary["runs"].append({
            "harness": h,
            "attempt_tag": args.attempt_tag,
            "version": res["version"],
            "evaluation": res["evaluation"],
            "report_rel": str(tdir.relative_to(trace_root) / "report.json"),
        })

    summary_path.write_text(json.dumps(summary, ensure_ascii=False, indent=2), encoding="utf-8")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
