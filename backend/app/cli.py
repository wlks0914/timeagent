"""TimeAgent Headless CLI 管理工具（支援零設定 MCP 插件安裝、健康檢查與行事曆同步）。

執行方式（請在 backend/ 目錄下透過 uv run 使用）：
  uv run timeagent --help
"""
from __future__ import annotations

import importlib.util
import json
import os
import shutil
import sqlite3
import sys
from datetime import datetime, timedelta
from pathlib import Path
from typing import Any

import click
import httpx
from cryptography.fernet import Fernet

from . import ai_models, context_providers, crypto, external, pm_planner, repo, snapshot, visual_cards
from .calendars import apple, ics
from .config import settings
from .db import connect, ensure_default_categories, init_db
from .ingest import azure_client

WEEKDAYS = "一二三四五六日"


def _repo_root() -> Path:
    return Path(__file__).resolve().parent.parent.parent


def _backend_dir() -> Path:
    return Path(__file__).resolve().parent.parent


def _find_uv_binary() -> str:
    found = shutil.which("uv")
    if found:
        return found
    for candidate in (
        Path.home() / ".local" / "bin" / "uv",
        Path("/opt/homebrew/bin/uv"),
        Path("/usr/local/bin/uv"),
        Path.home() / ".cargo" / "bin" / "uv",
    ):
        if candidate.is_file():
            return str(candidate)
    return "uv"


def _db_file() -> Path | None:
    if settings.db_path == ":memory:":
        return None
    return Path(settings.db_path).expanduser()


def _ics_file() -> Path:
    db_file = _db_file()
    if db_file is not None:
        return db_file.parent / "calendar.ics"
    return Path("data/calendar.ics")


def _export_ics_to_path(conn: sqlite3.Connection, out: Path, *, days: int = 30, privacy: bool = False) -> int:
    start = datetime.now(settings.tz).replace(hour=0, minute=0, second=0, microsecond=0)
    events = repo.load_events(conn, start, start + timedelta(days=days))
    data = ics.export_ics(events, repo.load_categories(conn), privacy_mode=privacy)
    out.parent.mkdir(parents=True, exist_ok=True)
    out.write_bytes(data)
    return len(events)


def _conn() -> sqlite3.Connection:
    db_file = _db_file()
    if db_file is not None:
        db_file.parent.mkdir(parents=True, exist_ok=True)
        c = connect(db_file)
    else:
        c = connect(settings.db_path)
    init_db(c)
    ensure_default_categories(c)
    return c


def _ensure_category(conn: sqlite3.Connection, name: str) -> int:
    row = conn.execute("SELECT id FROM category WHERE name = ?", (name,)).fetchone()
    if row is not None:
        return int(row["id"])
    locked = name in ("固定課表與會議", "醫療與重要事項", "上課", "醫療")
    with conn:
        return repo.insert_category(conn, name, pinned=locked, allow_reschedule=not locked)


def _optional_status(value: str) -> dict[str, Any]:
    configured = bool(value and value.strip())
    return {
        "configured": configured,
        "status": "已設定" if configured else "選配：未設定（自動安全降級，不影響核心功能）",
    }


@click.group()
def cli() -> None:
    """TimeAgent Headless Agent Core CLI。"""


@cli.command()
def init() -> None:
    """初始化本機資料庫、預設類別、.env 金鑰與初始 calendar.ics。"""
    root_env = _repo_root() / ".env"
    example_env = root_env.with_name(".env.example")
    if not root_env.exists() and example_env.exists():
        root_env.write_text(example_env.read_text(encoding="utf-8"), encoding="utf-8")
    if root_env.exists():
        lines = root_env.read_text(encoding="utf-8").splitlines()
        updated = []
        changed = False
        for line in lines:
            if line.strip() == "TP_SECRET_KEY=":
                updated.append("TP_SECRET_KEY=" + Fernet.generate_key().decode())
                changed = True
            else:
                updated.append(line)
        if changed:
            root_env.write_text("\n".join(updated) + "\n", encoding="utf-8")

    c = _conn()
    try:
        cat_count = c.execute("SELECT COUNT(*) FROM category").fetchone()[0]
        ics_path = _ics_file()
        exported_count = _export_ics_to_path(c, ics_path, days=30, privacy=False)
    finally:
        c.close()

    click.echo(
        f"已完成初始化：\n"
        f"  - 資料庫：{settings.db_path}（已備妥 {cat_count} 個預設類別）\n"
        f"  - 行事曆：{ics_path}（初始匯出 {exported_count} 筆行程）\n"
        f"  - 記憶系統：{settings.memory_provider}\n"
        f"\n下一步建議：\n"
        f"  1. 執行環境檢查：uv run timeagent doctor\n"
        f"  2. 產生或安裝各 AI Agent 平台設定：uv run timeagent install --target all --dry-run"
    )


@cli.command()
@click.option("--json", "as_json", is_flag=True, help="以 JSON 格式輸出檢查結果")
def doctor(as_json: bool) -> None:
    """檢查 Python、核心套件、資料庫、.ics 與選配整合狀態。"""
    py_ver = f"{sys.version_info.major}.{sys.version_info.minor}.{sys.version_info.micro}"
    py_ok = sys.version_info >= (3, 10)

    deps = {
        pkg: importlib.util.find_spec(pkg) is not None
        for pkg in ("ortools", "mcp", "icalendar")
    }
    deps_ok = all(deps.values())

    db_file = _db_file()
    db_exists = db_file.exists() if db_file is not None else True
    db_initialized = False
    db_readable = True
    counts = {"categories": 0, "events": 0, "projects": 0, "snapshots": 0}

    if db_file is not None and db_exists:
        c: sqlite3.Connection | None = None
        try:
            c = connect(db_file)
            tables = {
                r[0]
                for r in c.execute("SELECT name FROM sqlite_master WHERE type='table'").fetchall()
            }
            if {"category", "event", "project", "snapshot"}.issubset(tables):
                db_initialized = True
                counts = {
                    "categories": int(c.execute("SELECT COUNT(*) FROM category").fetchone()[0]),
                    "events": int(c.execute("SELECT COUNT(*) FROM event").fetchone()[0]),
                    "projects": int(c.execute("SELECT COUNT(*) FROM project").fetchone()[0]),
                    "snapshots": int(c.execute("SELECT COUNT(*) FROM snapshot").fetchone()[0]),
                }
        except sqlite3.DatabaseError:
            db_readable = False
        finally:
            if c is not None:
                c.close()

    ics_path = _ics_file()
    ics_exists = ics_path.exists()
    uv_path = _find_uv_binary()
    uv_found = uv_path != "uv" or shutil.which("uv") is not None
    optional = {
        "cwa_weather": _optional_status(settings.cwa_api_key),
        "google_routes": _optional_status(settings.google_routes_api_key),
        "telegram_bot": _optional_status(settings.telegram_bot_token),
    }

    healthy = py_ok and deps_ok and db_readable
    report: dict[str, Any] = {
        "healthy": healthy,
        "python": {"version": py_ver, "ok": py_ok},
        "dependencies": deps,
        "database": {
            "path": str(db_file) if db_file is not None else settings.db_path,
            "exists": db_exists,
            "initialized": db_initialized,
            "readable": db_readable,
            **counts,
        },
        "ics": {
            "path": str(ics_path),
            "exists": ics_exists,
            "auto_export": bool(getattr(settings, "auto_export_ics", True)),
        },
        "memory_provider": settings.memory_provider,
        "uv_path": uv_path if uv_found else None,
        "optional_integrations": optional,
    }

    if as_json:
        click.echo(json.dumps(report, ensure_ascii=False, indent=2))
    else:
        click.echo("TimeAgent 健康檢查報告")
        click.echo(f"  [{'OK' if py_ok else 'FAIL'}] Python 版本：{py_ver}（需求 >= 3.10）")
        click.echo(
            f"  [{'OK' if deps_ok else 'FAIL'}] 核心套件："
            f"ortools={'OK' if deps['ortools'] else '缺失'}, "
            f"mcp={'OK' if deps['mcp'] else '缺失'}, "
            f"icalendar={'OK' if deps['icalendar'] else '缺失'}"
        )
        if not db_readable:
            click.echo(f"  [FAIL] 資料庫無法讀取：{report['database']['path']}")
        elif db_initialized:
            click.echo(
                f"  [OK] 資料庫：{report['database']['path']} "
                f"（類別 {counts['categories']}｜行程 {counts['events']}｜"
                f"專案 {counts['projects']}｜快照 {counts['snapshots']}）"
            )
        else:
            click.echo(f"  [!] 資料庫尚未初始化：{report['database']['path']}（請執行 timeagent init）")
        click.echo(
            f"  [{'OK' if ics_exists else '!'}] .ics 行事曆：{ics_path} "
            f"（{'已建立' if ics_exists else '尚未產生，可執行 timeagent init 或 export-ics'}）"
        )
        click.echo(f"  [OK] 記憶系統：TP_MEMORY_PROVIDER={settings.memory_provider}")
        click.echo(f"  [{'OK' if uv_found else '!'}] uv 執行檔：{uv_path if uv_found else '未找到（請安裝 uv 或加入 PATH）'}")
        click.echo("  選配外部整合：")
        click.echo(f"    - CWA 天氣：{optional['cwa_weather']['status']}")
        click.echo(f"    - Google Routes 路況：{optional['google_routes']['status']}")
        click.echo(f"    - Telegram Bot：{optional['telegram_bot']['status']}")

    if not healthy:
        raise click.ClickException("TimeAgent 核心檢查未通過，請確認 Python >= 3.10、依賴套件與資料庫檔案。")


RULES_START_MARKER = "<!-- timeagent-rules:start -->"
RULES_END_MARKER = "<!-- timeagent-rules:end -->"
TOML_START_MARKER = "# --- timeagent-mcp:start ---"
TOML_END_MARKER = "# --- timeagent-mcp:end ---"


def _hermes_home() -> Path:
    raw = os.environ.get("HERMES_HOME", "").strip()
    return Path(raw).expanduser() if raw else (Path.home() / ".hermes")


def _dsh_home() -> Path:
    raw = os.environ.get("DSH_HOME", "").strip()
    return Path(raw).expanduser() if raw else (Path.home() / ".dsh")


def _codex_home() -> Path:
    raw = os.environ.get("CODEX_HOME", "").strip()
    return Path(raw).expanduser() if raw else (Path.home() / ".codex")


def _pi_home() -> Path:
    raw = os.environ.get("PI_CODING_AGENT_DIR", "").strip()
    return Path(raw).expanduser() if raw else (Path.home() / ".pi" / "agent")


def _claude_code_home() -> Path:
    raw = os.environ.get("CLAUDE_CONFIG_DIR", "").strip()
    return Path(raw).expanduser() if raw else (Path.home() / ".claude")


def _upsert_marked_block(
    target_path: Path,
    start_marker: str,
    end_marker: str,
    body: str,
) -> None:
    """在設定檔中以標記區塊冪等插入或取代管理內容，保留使用者的既有設定。"""
    managed_block = f"{start_marker}\n{body.strip()}\n{end_marker}"
    if target_path.exists():
        existing = target_path.read_text(encoding="utf-8")
        if start_marker in existing and end_marker in existing:
            start_idx = existing.index(start_marker)
            end_pos = existing.find(end_marker, start_idx)
            if end_pos != -1:
                end_idx = end_pos + len(end_marker)
                updated = existing[:start_idx] + managed_block + existing[end_idx:]
                if not updated.endswith("\n"):
                    updated += "\n"
            else:
                base = existing.rstrip("\n")
                updated = f"{base}\n\n{managed_block}\n" if base.strip() else f"{managed_block}\n"
        elif existing.strip():
            updated = f"{existing.rstrip(chr(10))}\n\n{managed_block}\n"
        else:
            updated = f"{managed_block}\n"
    else:
        updated = f"{managed_block}\n"
    target_path.parent.mkdir(parents=True, exist_ok=True)
    target_path.write_text(updated, encoding="utf-8")


def _build_pi_mcp_extension_ts(uv_path: str, backend_dir: Path) -> str:
    """產生 Pi Coding Agent (`@mariozechner/pi-coding-agent`) 專用的 stdio MCP 橋接擴充套件。"""
    uv_lit = json.dumps(uv_path, ensure_ascii=False)
    dir_lit = json.dumps(str(backend_dir), ensure_ascii=False)
    return f"""// Auto-generated by `timeagent install --target pi`.
// Connects Pi Coding Agent to TimeAgent's deterministic MCP server over stdio.
import {{ spawn, type ChildProcessWithoutNullStreams }} from "node:child_process";
import {{ createInterface, type Interface }} from "node:readline";
import type {{ ExtensionAPI }} from "@mariozechner/pi-coding-agent";
import {{ Type }} from "typebox";

const UV_BIN = {uv_lit};
const BACKEND_DIR = {dir_lit};

interface PendingReq {{
  resolve: (value: any) => void;
  reject: (err: Error) => void;
}}

export default async function timeagentMcpExtension(pi: ExtensionAPI) {{
  let proc: ChildProcessWithoutNullStreams | null = null;
  let rl: Interface | null = null;
  let nextId = 1;
  const pending = new Map<number, PendingReq>();
  let initPromise: Promise<void> | null = null;

  function closeProc() {{
    if (rl) {{
      try {{ rl.close(); }} catch {{}}
      rl = null;
    }}
    if (proc) {{
      try {{ proc.kill(); }} catch {{}}
      proc = null;
    }}
    for (const [id, req] of pending.entries()) {{
      req.reject(new Error("TimeAgent MCP process closed"));
      pending.delete(id);
    }}
    initPromise = null;
  }}

  function sendRaw(obj: Record<string, unknown>) {{
    if (!proc || !proc.stdin.writable) {{
      throw new Error("TimeAgent MCP stdio is not writable");
    }}
    proc.stdin.write(JSON.stringify(obj) + "\\n", "utf8");
  }}

  function rpcRequest(method: string, params?: Record<string, unknown>): Promise<any> {{
    const id = nextId++;
    return new Promise((resolve, reject) => {{
      pending.set(id, {{ resolve, reject }});
      try {{
        sendRaw({{ jsonrpc: "2.0", id, method, params: params ?? {{}} }});
      }} catch (err) {{
        pending.delete(id);
        reject(err instanceof Error ? err : new Error(String(err)));
      }}
    }});
  }}

  async function ensureConnected(): Promise<void> {{
    if (proc && !proc.killed && initPromise) {{
      return initPromise;
    }}
    initPromise = (async () => {{
      const child = spawn(UV_BIN, ["--directory", BACKEND_DIR, "run", "timeagent-mcp"], {{
        stdio: ["pipe", "pipe", "pipe"],
        env: {{ ...process.env }},
      }});
      proc = child;
      child.stderr.on("data", () => {{
        // Drain stderr so the pipe buffer never blocks.
      }});
      child.on("exit", () => {{
        closeProc();
      }});
      child.on("error", () => {{
        closeProc();
      }});
      rl = createInterface({{ input: child.stdout }});
      rl.on("line", (line) => {{
        const trimmed = line.trim();
        if (!trimmed) return;
        let msg: any;
        try {{
          msg = JSON.parse(trimmed);
        }} catch {{
          return;
        }}
        if (msg && typeof msg.id === "number" && pending.has(msg.id)) {{
          const req = pending.get(msg.id)!;
          pending.delete(msg.id);
          if (msg.error) {{
            req.reject(new Error(msg.error.message || JSON.stringify(msg.error)));
          }} else {{
            req.resolve(msg.result);
          }}
        }}
      }});

      await rpcRequest("initialize", {{
        protocolVersion: "2024-11-05",
        capabilities: {{}},
        clientInfo: {{ name: "pi-timeagent-mcp", version: "1.0.0" }},
      }});
      sendRaw({{ jsonrpc: "2.0", method: "notifications/initialized" }});
    }})();
    return initPromise;
  }}

  pi.on("session_shutdown", async () => {{
    closeProc();
  }});

  let tools: Array<{{ name: string; description?: string; inputSchema?: Record<string, any> }}> = [];
  try {{
    await ensureConnected();
    const listed = await rpcRequest("tools/list", {{}});
    tools = Array.isArray(listed?.tools) ? listed.tools : [];
  }} catch (err) {{
    console.error("[timeagent-mcp] startup failed:", err instanceof Error ? err.message : String(err));
    return;
  }}

  for (const tool of tools) {{
    const schemaObj =
      tool.inputSchema && typeof tool.inputSchema === "object"
        ? tool.inputSchema
        : {{ type: "object", properties: {{}} }};
    const desc = tool.description || tool.name;
    pi.registerTool({{
      name: tool.name,
      label: tool.name,
      description: desc,
      promptSnippet: desc.slice(0, 120),
      parameters: Type.Unsafe<Record<string, unknown>>(schemaObj),
      async execute(_toolCallId, params) {{
        await ensureConnected();
        const result = await rpcRequest("tools/call", {{
          name: tool.name,
          arguments: params ?? {{}},
        }});
        const contentItems = Array.isArray(result?.content) ? result.content : [];
        const textParts = contentItems
          .map((item: any) => (item?.type === "text" ? String(item.text ?? "") : JSON.stringify(item)))
          .filter((s: string) => s.length > 0);
        const text = textParts.join("\\n") || JSON.stringify(result ?? {{}});
        if (result?.isError) {{
          throw new Error(text);
        }}
        return {{
          content: [{{ type: "text", text }}],
          details: {{ mcpResult: result }},
        }};
      }},
    }});
  }}
}}
"""


def _sync_agent_home_skills_and_rules(
    agent_home: Path,
    repo_root: Path,
    dry_run: bool,
    *,
    rules_filename: str = "AGENTS.md",
) -> dict[str, Any]:
    """將專案 skills/* 複製至 agent_home/skills，並以標記冪等更新規則檔（AGENTS.md / CLAUDE.md）。"""
    skills_src = repo_root / "skills"
    rules_src = repo_root / "rules" / "AGENTS.md"
    skills_dst = agent_home / "skills"
    agents_md_dst = agent_home / rules_filename

    skill_dirs = (
        sorted(p for p in skills_src.iterdir() if p.is_dir() and not p.name.startswith("."))
        if skills_src.is_dir()
        else []
    )
    skill_names = [p.name for p in skill_dirs]

    if dry_run:
        return {
            "agent_home": agent_home,
            "skills_dir": skills_dst,
            "agents_md": agents_md_dst,
            "rules_file": agents_md_dst,
            "skills": skill_names,
            "dry_run": True,
        }

    skills_dst.mkdir(parents=True, exist_ok=True)
    for skill_dir in skill_dirs:
        shutil.copytree(skill_dir, skills_dst / skill_dir.name, dirs_exist_ok=True)

    if rules_src.is_file():
        rules_body = rules_src.read_text(encoding="utf-8").strip()
        _upsert_marked_block(agents_md_dst, RULES_START_MARKER, RULES_END_MARKER, rules_body)

    return {
        "agent_home": agent_home,
        "skills_dir": skills_dst,
        "agents_md": agents_md_dst,
        "rules_file": agents_md_dst,
        "skills": skill_names,
        "dry_run": False,
    }


@cli.command()
@click.option(
    "--target",
    type=click.Choice(["antigravity", "dsh", "claude-code", "claude-desktop", "cursor", "hermes", "codex", "pi", "all"]),
    default="all",
    show_default=True,
    help="指定要安裝或產生設定的 AI Agent 平台",
)
@click.option("--dry-run", is_flag=True, help="僅印出指令與設定檔內容，不實際修改家目錄檔案")
@click.option("--force", is_flag=True, help="若 Antigravity Plugin 目標已存在則覆蓋重建")
def install(target: str, dry_run: bool, force: bool) -> None:
    """安裝或產生各 AI Agent 平台（Antigravity / DSH (Cordis Harness) / Hermes / Codex / Pi / Claude / Cursor）的 MCP 與 Skill 設定。"""
    repo_root = _repo_root()
    backend_dir = _backend_dir()
    uv_path = _find_uv_binary()

    targets = (
        ["antigravity", "dsh", "hermes", "codex", "pi", "claude-code", "claude-desktop", "cursor"]
        if target == "all"
        else [target]
    )

    mcp_json_obj = {
        "mcpServers": {
            "timeagent": {
                "command": uv_path,
                "args": ["--directory", str(backend_dir), "run", "timeagent-mcp"],
            }
        }
    }
    mcp_json_text = json.dumps(mcp_json_obj, ensure_ascii=False, indent=2)

    for idx, t in enumerate(targets):
        if idx > 0:
            click.echo("")
        if t == "antigravity":
            link_path = Path.home() / ".gemini" / "config" / "plugins" / "timeagent"
            click.echo("=== Antigravity Plugin ===")
            if dry_run:
                click.echo(f"[dry-run] 將建立軟連結：{link_path} -> {repo_root}")
                click.echo(f"  mkdir -p {link_path.parent} && ln -s {'-f ' if force else ''}{repo_root} {link_path}")
            else:
                link_path.parent.mkdir(parents=True, exist_ok=True)
                if link_path.is_symlink() or link_path.exists():
                    if link_path.is_symlink() and link_path.resolve() == repo_root.resolve() and not force:
                        click.echo(f"已存在指向同一專案的 Plugin 軟連結：{link_path} -> {repo_root}")
                        continue
                    if not force:
                        raise click.ClickException(f"目標路徑已存在：{link_path}（請加上 --force 覆蓋）")
                    if link_path.is_symlink() or link_path.is_file():
                        link_path.unlink()
                    else:
                        shutil.rmtree(link_path)
                link_path.symlink_to(repo_root, target_is_directory=True)
                click.echo(f"已建立 Antigravity Plugin 軟連結：{link_path} -> {repo_root}")
                click.echo("請在 Antigravity Customizations 頁面確認啟用 timeagent 插件。")

        elif t == "dsh":
            dsh_home = _dsh_home()
            click.echo("=== DSH (Cordis Harness) (~/.dsh/skills/ + ~/.dsh/AGENTS.md) ===")
            sync_info = _sync_agent_home_skills_and_rules(dsh_home, repo_root, dry_run=dry_run)
            if dry_run:
                click.echo(f"[dry-run] 將同步 Portable Skills 至：{sync_info['skills_dir']}")
                click.echo(f"[dry-run] 將以標記冪等更新常駐規範：{sync_info['agents_md']}")
            else:
                click.echo(f"已同步 {len(sync_info['skills'])} 份 Portable Skills 至：{sync_info['skills_dir']}")
                click.echo(f"已冪等更新常駐規範（保留既有內容）：{sync_info['agents_md']}")
            click.echo("請將以下 Cordis Patch YAML 加入 ~/.dsh/profiles/desktop/cordis.patch.yml（或以 dsh --patch 掛載，將套件作用域替換為實際環境的 @-package 名稱）：")
            click.echo(
                "- insert:\n"
                "    - id: mcp-timeagent\n"
                '      name: "@cordis-mcp/dsh-mcp-client"\n'
                "      config:\n"
                "        serverName: timeagent\n"
                "        transport: stdio\n"
                f'        command: "{uv_path}"\n'
                "        args:\n"
                '          - "--directory"\n'
                f'          - "{backend_dir}"\n'
                '          - "run"\n'
                '          - "timeagent-mcp"\n'
                "        toolCallTimeoutMs: 60000"
            )

        elif t == "hermes":
            hermes_home = _hermes_home()
            click.echo("=== Hermes Agent (~/.hermes/config.yaml + ~/.hermes/skills/) ===")
            sync_info = _sync_agent_home_skills_and_rules(hermes_home, repo_root, dry_run=dry_run)
            if dry_run:
                click.echo(f"[dry-run] 將同步 Portable Skills 至：{sync_info['skills_dir']}")
                click.echo(f"[dry-run] 將以標記冪等更新常駐規範：{sync_info['agents_md']}")
            else:
                click.echo(f"已同步 {len(sync_info['skills'])} 份 Portable Skills 至：{sync_info['skills_dir']}")
                click.echo(f"已冪等更新常駐規範（保留既有內容）：{sync_info['agents_md']}")
            click.echo("1) 請將以下 YAML 片段加入 ~/.hermes/config.yaml：")
            click.echo(
                "mcp_servers:\n"
                "  timeagent:\n"
                f'    command: "{uv_path}"\n'
                "    args:\n"
                '      - "--directory"\n'
                f'      - "{backend_dir}"\n'
                '      - "run"\n'
                '      - "timeagent-mcp"\n'
                "    enabled: true"
            )
            click.echo("2) 複製 Portable Skills 至 ~/.hermes/skills/：")
            click.echo(f"mkdir -p ~/.hermes/skills && cp -R {repo_root / 'skills'}/* ~/.hermes/skills/")

        elif t == "codex":
            codex_home = _codex_home()
            click.echo("=== Codex CLI (~/.codex/config.toml + ~/.codex/skills/ + ~/.codex/AGENTS.md) ===")
            sync_info = _sync_agent_home_skills_and_rules(codex_home, repo_root, dry_run=dry_run)
            toml_block = (
                "[mcp_servers.timeagent]\n"
                f"command = {json.dumps(uv_path, ensure_ascii=False)}\n"
                f"args = {json.dumps(['--directory', str(backend_dir), 'run', 'timeagent-mcp'], ensure_ascii=False)}\n"
                "startup_timeout_sec = 20"
            )
            config_toml_path = codex_home / "config.toml"
            if dry_run:
                click.echo(f"0) [dry-run] 預計同步 Skills（{len(sync_info['skills'])} 個）與 AGENTS.md 至 {codex_home}")
            else:
                _upsert_marked_block(config_toml_path, TOML_START_MARKER, TOML_END_MARKER, toml_block)
                click.echo(f"0) 已自動同步 Skills（{', '.join(sync_info['skills'])}）至 {sync_info['skills_dir']}")
                click.echo(f"   已冪等更新規則至 {sync_info['agents_md']}")
                click.echo(f"   已冪等寫入 [mcp_servers.timeagent] 至 {config_toml_path}")
            click.echo("1) Codex config.toml 設定區塊（或使用 codex mcp add 指令）：")
            click.echo(toml_block)
            click.echo(f"# codex mcp add timeagent -- {uv_path} --directory {backend_dir} run timeagent-mcp")

        elif t == "pi":
            pi_home = _pi_home()
            click.echo("=== Pi Coding Agent (~/.pi/agent/extensions/timeagent-mcp.ts + skills/ + AGENTS.md) ===")
            sync_info = _sync_agent_home_skills_and_rules(pi_home, repo_root, dry_run=dry_run)
            ext_path = pi_home / "extensions" / "timeagent-mcp.ts"
            ext_code = _build_pi_mcp_extension_ts(uv_path, backend_dir)
            if dry_run:
                click.echo(f"0) [dry-run] 預計同步 Skills（{len(sync_info['skills'])} 個）與 AGENTS.md 至 {pi_home}")
                click.echo(f"   [dry-run] 預計寫入 MCP stdio 橋接擴充套件至 {ext_path}")
            else:
                ext_path.parent.mkdir(parents=True, exist_ok=True)
                ext_path.write_text(ext_code, encoding="utf-8")
                click.echo(f"0) 已自動同步 Skills（{', '.join(sync_info['skills'])}）至 {sync_info['skills_dir']}")
                click.echo(f"   已冪等更新規則至 {sync_info['agents_md']}")
                click.echo(f"   已寫入 MCP 橋接擴充套件：{ext_path}")
            click.echo("1) 若使用本地 OpenAI-compatible 推論服務，可於 ~/.pi/agent/models.json 設定自訂 provider（baseUrl + api='openai-completions'）。")

        elif t == "claude-code":
            claude_home = _claude_code_home()
            click.echo("=== Claude Code ===")
            sync_info = _sync_agent_home_skills_and_rules(
                claude_home,
                repo_root,
                dry_run=dry_run,
                rules_filename="CLAUDE.md",
            )
            if not dry_run:
                click.echo(f"0) 已自動同步 Skills（{', '.join(sync_info['skills'])}）至 {sync_info['skills_dir']}")
                click.echo(f"   已冪等更新規則至 {sync_info['rules_file']}")
            click.echo("1) 註冊本機 stdio MCP Server：")
            click.echo(f"claude mcp add timeagent -- uv --directory {backend_dir} run timeagent-mcp")
            if uv_path != "uv":
                click.echo(f"# 若 GUI 或子程序找不到 uv，請改用絕對路徑：")
                click.echo(f"# claude mcp add timeagent -- {uv_path} --directory {backend_dir} run timeagent-mcp")
            click.echo("2) 安裝 Portable Skills 至 ~/.claude/skills/：")
            click.echo(f"mkdir -p ~/.claude/skills && cp -R {repo_root / 'skills'}/* ~/.claude/skills/")

        elif t == "claude-desktop":
            click.echo("=== Claude Desktop (~/Library/Application Support/Claude/claude_desktop_config.json) ===")
            click.echo(mcp_json_text)

        elif t == "cursor":
            click.echo("=== Cursor (~/.cursor/mcp.json) ===")
            click.echo(mcp_json_text)


@cli.command("import-ics")
@click.argument("source")
@click.option("--category", default="固定課表與會議", show_default=True, help="匯入行程預設歸屬類別")
@click.option("--days", default=30, show_default=True, help="匯入未來幾天的行程")
@click.option("--days-back", default=1, show_default=True, help="包含過去幾天的行程")
def import_ics_cmd(source: str, category: str, days: int, days_back: int) -> None:
    """從本機 .ics 檔案或 https:// / webcal:// 訂閱網址匯入行程。"""
    if source.startswith(("http://", "https://", "webcal://")):
        url = "https://" + source[len("webcal://"):] if source.startswith("webcal://") else source
        try:
            resp = httpx.get(url, timeout=15.0, follow_redirects=True)
            resp.raise_for_status()
        except httpx.HTTPError as exc:
            raise click.ClickException(f"無法下載 .ics 訂閱網址（{url}）：{exc}") from exc
        raw_bytes = resp.content
        source_kind, source_name = "ics_url", url
    else:
        src_path = Path(source).expanduser()
        if not src_path.exists():
            raise click.ClickException(f"找不到 .ics 檔案：{src_path}")
        raw_bytes = src_path.read_bytes()
        source_kind, source_name = "ics_file", str(src_path.resolve())

    c = _conn()
    try:
        cat_id = _ensure_category(c, category)
        existing = c.execute(
            "SELECT id FROM calendar_source WHERE kind = ? AND name = ?",
            (source_kind, source_name),
        ).fetchone()
        if existing is not None:
            source_id = int(existing["id"])
        else:
            with c:
                source_id = int(
                    c.execute(
                        "INSERT INTO calendar_source (kind, name, default_category_id, last_status) VALUES (?, ?, ?, 'never')",
                        (source_kind, source_name, cat_id),
                    ).lastrowid
                )

        now = datetime.now(settings.tz)
        anchor = now.replace(hour=0, minute=0, second=0, microsecond=0)
        items, skipped_all_day = ics.parse(
            raw_bytes,
            anchor - timedelta(days=days_back),
            anchor + timedelta(days=days),
            settings.tz,
        )
        count = ics.upsert(c, source_id, cat_id, items)
        with c:
            c.execute(
                "UPDATE calendar_source SET last_sync_at = ?, last_status = 'ok' WHERE id = ?",
                (repo.to_db(repo.now_utc()), source_id),
            )

        ics_note = ""
        if settings.db_path != ":memory:" and getattr(settings, "auto_export_ics", True):
            out = _ics_file()
            _export_ics_to_path(c, out, days=max(days, 30), privacy=False)
            ics_note = f"，並已更新 {out}"

        click.echo(
            f"已匯入 {count} 筆行程至類別「{category}」（略過全天行程 {skipped_all_day} 筆）{ics_note}"
        )
    finally:
        c.close()


@cli.command("apple-calendars")
def apple_calendars_cmd() -> None:
    """列出本機 macOS Apple「行事曆」App 的所有日曆（免登入、免 OAuth）。"""
    if not apple.is_supported():
        raise click.ClickException("Apple 行事曆原生整合僅支援 macOS（需要內建 osascript）。")
    try:
        cals = apple.list_calendars()
    except apple.AppleCalendarError as exc:
        raise click.ClickException(str(exc)) from exc

    c = _conn()
    try:
        default_row = c.execute(
            "SELECT value FROM app_setting WHERE key = 'apple_default_calendar'"
        ).fetchone()
        default_cal = str(default_row["value"]) if default_row else None
        linked_names = {
            str(r["name"])
            for r in c.execute("SELECT name FROM calendar_source WHERE kind = 'apple'").fetchall()
        }
    finally:
        c.close()

    if not cals:
        click.echo("找不到任何 Apple 行事曆。")
        return
    click.echo(f"找到 {len(cals)} 個本機 Apple 行事曆：")
    for cal in cals:
        name = str(cal["name"])
        rw = "可寫入" if cal.get("writable") else "唯讀"
        tags = [rw]
        if name in linked_names:
            tags.append("已連結")
        if default_cal == name:
            tags.append("預設寫回")
        click.echo(f"  - {name}（{' / '.join(tags)}）")


@cli.command("sync-apple")
@click.argument("calendar_name")
@click.option("--category", default="個人與生活", show_default=True, help="匯入行程預設歸屬類別")
@click.option("--days", default=30, show_default=True, help="拉取未來幾天的行程")
@click.option("--days-back", default=1, show_default=True, help="包含過去幾天的行程")
@click.option("--set-default", is_flag=True, help="將此可寫入日曆設為新增行程的預設 Apple 寫回目標")
def sync_apple_cmd(
    calendar_name: str,
    category: str,
    days: int,
    days_back: int,
    set_default: bool,
) -> None:
    """從本機 macOS Apple「行事曆」App 同步行程至 TimeAgent（零刪除、去重更新）。"""
    if not apple.is_supported():
        raise click.ClickException("Apple 行事曆原生整合僅支援 macOS（需要內建 osascript）。")

    c = _conn()
    try:
        cat_id = _ensure_category(c, category)
        source_id = apple.ensure_source(c, calendar_name, cat_id)
        now = datetime.now(settings.tz)
        anchor = now.replace(hour=0, minute=0, second=0, microsecond=0)
        start = anchor - timedelta(days=max(0, days_back))
        end = anchor + timedelta(days=max(1, days))
        try:
            items, skipped_all_day, writable = apple.fetch_events(calendar_name, start, end)
        except apple.AppleCalendarError as exc:
            with c:
                c.execute(
                    "UPDATE calendar_source SET last_sync_at = ?, last_status = 'error' WHERE id = ?",
                    (repo.to_db(repo.now_utc()), source_id),
                )
            raise click.ClickException(str(exc)) from exc

        count = apple.upsert_events(c, source_id, cat_id, items)
        with c:
            c.execute(
                "UPDATE calendar_source SET last_sync_at = ?, last_status = 'ok' WHERE id = ?",
                (repo.to_db(repo.now_utc()), source_id),
            )
            if set_default:
                if not writable:
                    raise click.ClickException(f"Apple 行事曆「{calendar_name}」為唯讀，無法設為預設寫回日曆")
                c.execute(
                    """INSERT INTO app_setting (key, value) VALUES ('apple_default_calendar', ?)
                       ON CONFLICT(key) DO UPDATE SET value = excluded.value""",
                    (calendar_name,),
                )

        ics_note = ""
        if settings.db_path != ":memory:" and getattr(settings, "auto_export_ics", True):
            out = _ics_file()
            _export_ics_to_path(c, out, days=max(days, 30), privacy=False)
            ics_note = f"，並已更新 {out}"
        default_note = "（已設為預設寫回日曆）" if set_default else ""
        click.echo(
            f"已從 Apple 行事曆「{calendar_name}」同步 {count} 筆行程至類別「{category}」"
            f"（略過全天行程 {skipped_all_day} 筆）{default_note}{ics_note}"
        )
    finally:
        c.close()


@cli.command("events")
@click.option("--days", default=7, show_default=True, help="顯示未來幾天的行程")
@click.option("--category", default=None, help="只顯示指定類別名稱")
def events_cmd(days: int, category: str | None) -> None:
    """列出未來數日內的行程。"""
    c = _conn()
    try:
        start = datetime.now(settings.tz).replace(hour=0, minute=0, second=0, microsecond=0)
        events = repo.load_events(c, start, start + timedelta(days=days))
        cats = repo.load_categories(c)
        if category:
            events = [
                ev
                for ev in events
                if ev.category_id in cats and cats[ev.category_id].name == category
            ]
        if not events:
            click.echo(f"未來 {days} 天目前沒有行程。")
            return

        click.echo(f"未來 {days} 天行程（共 {len(events)} 筆）：")
        for ev in events:
            st = ev.start_at.astimezone(settings.tz)
            en = ev.end_at.astimezone(settings.tz)
            cat_name = cats[ev.category_id].name if ev.category_id in cats else "未分類"
            tags = ""
            if ev.status == "conflict":
                tags += " [⚠️衝突]"
            if ev.pinned:
                tags += " [📌釘選]"
            loc = f" @ {ev.location}" if ev.location else ""
            click.echo(
                f"  #{ev.id:<3} {st:%m/%d}（{WEEKDAYS[st.weekday()]}）"
                f"{st:%H:%M}–{en:%H:%M}  [{cat_name}] {ev.title}{loc}{tags}"
            )
    finally:
        c.close()


@cli.group()
def model() -> None:
    """管理加密後的 AI 模型清單（選配，供 Telegram / Webhook 使用）。"""


@model.command("list")
def model_list() -> None:
    c = _conn()
    try:
        rows = ai_models.list_models(c, crypto.decrypt)
        click.echo(json.dumps(rows, ensure_ascii=False, indent=2))
    finally:
        c.close()


@model.command("add")
@click.option("--name", required=True, help="顯示名稱，例如 Azure mini")
@click.option("--provider", type=click.Choice(["azure_openai", "gemini_openai", "openai_compatible"]), default="azure_openai")
@click.option("--deployment", required=True, help="部署名稱或 Model ID")
@click.option("--endpoint", required=True, help="API 端點網址")
@click.option("--api-key", required=True, help="API 金鑰（將以 Fernet 加密保存）")
@click.option("--usage", type=click.Choice(["all", "text", "image", "speech"]), default="all")
@click.option("--allow-personal/--no-personal", default=True)
@click.option("--default/--no-default", "is_default", default=False)
def model_add(name: str, provider: str, deployment: str, endpoint: str, api_key: str, usage: str, allow_personal: bool, is_default: bool) -> None:
    c = _conn()
    try:
        mid = ai_models.save(
            c,
            crypto.encrypt,
            {
                "display_name": name,
                "provider": provider,
                "deployment": deployment,
                "endpoint": endpoint,
                "usage": usage,
                "enabled": True,
                "allow_personal_data": allow_personal,
                "is_default": is_default,
            },
            api_key,
        )
        click.echo(json.dumps(ai_models.get(c, crypto.decrypt, mid), ensure_ascii=False, indent=2))
    finally:
        c.close()


@model.command("test")
@click.argument("model_id", type=int)
def model_test(model_id: int) -> None:
    c = _conn()
    try:
        row = ai_models.get_row(c, model_id)
        key = crypto.decrypt(row["api_key_enc"])
        norm = ai_models.normalize_endpoint(row["endpoint"], provider=row["provider"])
        ms = (
            azure_client.ping(norm, key, row["deployment"], row["usage"])
            if row["provider"] == "azure_openai"
            else azure_client.ping(norm, key, row["deployment"], row["usage"], provider=row["provider"])
        )
        click.echo(f"連線成功：{ms} ms")
    finally:
        c.close()


@model.command("delete")
@click.argument("model_id", type=int)
def model_delete(model_id: int) -> None:
    c = _conn()
    try:
        ai_models.delete(c, model_id)
        click.echo(f"已刪除模型 #{model_id}")
    finally:
        c.close()


@cli.command()
def sync() -> None:
    """同步真實中央氣象署 CWA 與 Google Maps Routes 路況。"""
    c = _conn()
    try:
        now = datetime.now(settings.tz)
        res = context_providers.sync_external_sources(c, settings, now)
        click.echo(json.dumps(res, ensure_ascii=False, indent=2))
    finally:
        c.close()


@cli.command()
@click.option("--dry-run", is_flag=True, help="試算不寫入資料庫")
@click.option("--horizon", default=3, show_default=True)
@click.option("--save-card", type=click.Path(), default=None, help="將結果渲染成 PNG 圖卡存檔")
def solve(dry_run: bool, horizon: int, save_card: str | None) -> None:
    """執行情境感知 CP-SAT 聯合排程與專案風險預警。"""
    c = _conn()
    try:
        now = datetime.now(settings.tz)
        res = pm_planner.solve_unified_schedule(
            c, settings.tz, now, external.latest_context(c, now), horizon_days=horizon, apply=not dry_run
        )
        if not dry_run and settings.db_path != ":memory:" and getattr(settings, "auto_export_ics", True):
            _export_ics_to_path(c, _ics_file(), days=30, privacy=False)
        if save_card:
            Path(save_card).write_bytes(visual_cards.render_schedule_card(res, settings.tz))
        click.echo(json.dumps(res, ensure_ascii=False, indent=2))
    finally:
        c.close()


@cli.group("snapshot")
def snap_group() -> None:
    """管理 Git 式排程快照。"""


@snap_group.command("list")
def snap_list() -> None:
    c = _conn()
    try:
        rows = c.execute("SELECT id, parent_id, kind, message, restored_from, created_at FROM snapshot ORDER BY id DESC LIMIT 20").fetchall()
        click.echo(json.dumps([dict(r) for r in rows], ensure_ascii=False, indent=2))
    finally:
        c.close()


@snap_group.command("restore")
@click.argument("snapshot_id", type=int)
def snap_restore(snapshot_id: int) -> None:
    c = _conn()
    try:
        res = snapshot.restore(c, snapshot_id)
        if settings.db_path != ":memory:" and getattr(settings, "auto_export_ics", True):
            _export_ics_to_path(c, _ics_file(), days=30, privacy=False)
        click.echo(json.dumps(res, ensure_ascii=False, indent=2))
    finally:
        c.close()


@cli.command("export-ics")
@click.argument("output_path", required=False, default=None)
@click.option("--days", default=30, show_default=True)
@click.option("--privacy", is_flag=True, help="隱私模式：僅輸出類型與忙，不含行程名稱")
def export_ics_cmd(output_path: str | None, days: int, privacy: bool) -> None:
    """匯出標準 .ics 行事曆檔（可匯入 Apple / Google 日曆）。"""
    c = _conn()
    try:
        out = Path(output_path).expanduser() if output_path else _ics_file()
        count = _export_ics_to_path(c, out, days=days, privacy=privacy)
        click.echo(f"已匯出 {count} 筆行程至 {out}（privacy={privacy}）")
    finally:
        c.close()


if __name__ == "__main__":
    cli()
