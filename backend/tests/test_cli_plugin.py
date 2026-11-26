"""CLI 擴充功能、Native Plugin Bundle、Portable Skills 與文件規格測試。"""
from __future__ import annotations

import dataclasses
import json
from datetime import datetime, timedelta
from pathlib import Path
from types import SimpleNamespace

import httpx
from click.testing import CliRunner
from icalendar import Calendar, Event as ICalEvent

from app import cli
from app.db import connect
from conftest import TZ

REPO_ROOT = Path(__file__).resolve().parent.parent.parent
SKILL_NAMES = ("time-assistant-pipeline", "pm-partner-wbs", "habit-memory-curator")
FORBIDDEN_TERMS = ("qwen", "deepseek", "doubao", "ernie", "baichuan", "zhipu", "chatglm", "moonshot", "kimi", "minimax", "yi-")


def _isolated_cfg(tmp_path: Path):
    data_dir = tmp_path / "timeagent_home"
    return dataclasses.replace(
        cli.settings,
        db_path=str(data_dir / "timeagent.db"),
        memory_provider="lite",
        memory_dir=str(data_dir / "memory"),
        cwa_api_key="",
        google_routes_api_key="",
        telegram_bot_token="",
    )


def _sample_ics_bytes(base_day: datetime) -> bytes:
    cal = Calendar()
    cal.add("version", "2.0")
    cal.add("prodid", "-//TimeAgent Test//ICS//ZH")

    ev1 = ICalEvent()
    ev1.add("uid", "test-course-1")
    ev1.add("summary", "人工智慧導論")
    ev1.add("location", "資工系館 301")
    ev1.add("dtstart", base_day + timedelta(hours=9))
    ev1.add("dtend", base_day + timedelta(hours=11))
    cal.add_component(ev1)

    ev2 = ICalEvent()
    ev2.add("uid", "test-course-2")
    ev2.add("summary", "專題指導會議")
    ev2.add("dtstart", base_day + timedelta(hours=14))
    ev2.add("dtend", base_day + timedelta(hours=15, minutes=30))
    cal.add_component(ev2)

    ev_allday = ICalEvent()
    ev_allday.add("uid", "test-allday-1")
    ev_allday.add("summary", "校慶全天活動")
    ev_allday.add("dtstart", base_day.date())
    ev_allday.add("dtend", (base_day + timedelta(days=1)).date())
    cal.add_component(ev_allday)

    return cal.to_ical()


def test_cli_init_and_doctor(tmp_path, monkeypatch):
    fake_repo = tmp_path / "repo"
    fake_repo.mkdir()
    (fake_repo / ".env.example").write_text("TP_TIMEZONE=Asia/Taipei\nTP_SECRET_KEY=\nTP_MEMORY_PROVIDER=lite\n", encoding="utf-8")

    cfg = _isolated_cfg(tmp_path)
    monkeypatch.setattr(cli, "settings", cfg)
    monkeypatch.setattr(cli, "_repo_root", lambda: fake_repo)

    runner = CliRunner()

    pre_doc = runner.invoke(cli.cli, ["doctor", "--json"])
    assert pre_doc.exit_code == 0, pre_doc.output
    pre_data = json.loads(pre_doc.output)
    assert pre_data["healthy"] is True
    assert pre_data["database"]["initialized"] is False

    res_init = runner.invoke(cli.cli, ["init"])
    assert res_init.exit_code == 0, res_init.output
    assert "timeagent doctor" in res_init.output
    assert "timeagent install" in res_init.output

    env_text = (fake_repo / ".env").read_text(encoding="utf-8")
    assert "TP_SECRET_KEY=\n" not in env_text
    assert Path(cfg.db_path).exists()
    assert (Path(cfg.db_path).parent / "calendar.ics").exists()

    post_doc = runner.invoke(cli.cli, ["doctor", "--json"])
    assert post_doc.exit_code == 0, post_doc.output
    post_data = json.loads(post_doc.output)
    assert post_data["healthy"] is True
    assert post_data["database"]["initialized"] is True
    assert post_data["database"]["categories"] == 5
    assert post_data["ics"]["exists"] is True
    assert post_data["memory_provider"] == "lite"
    for key in ("cwa_weather", "google_routes", "telegram_bot"):
        assert post_data["optional_integrations"][key]["configured"] is False
        assert "選配：未設定（自動安全降級，不影響核心功能）" in post_data["optional_integrations"][key]["status"]

    human_doc = runner.invoke(cli.cli, ["doctor"])
    assert human_doc.exit_code == 0, human_doc.output
    assert "[OK] Python" in human_doc.output
    assert "TP_MEMORY_PROVIDER=lite" in human_doc.output
    assert "選配：未設定（自動安全降級，不影響核心功能）" in human_doc.output


def test_cli_install_dry_run_and_antigravity_symlink(tmp_path, monkeypatch):
    fake_home = tmp_path / "fake_home"
    fake_home.mkdir()
    monkeypatch.setenv("HOME", str(fake_home))
    monkeypatch.delenv("DSH_HOME", raising=False)
    monkeypatch.delenv("HERMES_HOME", raising=False)
    monkeypatch.setattr(Path, "home", classmethod(lambda cls: fake_home))

    runner = CliRunner()
    res_dry = runner.invoke(cli.cli, ["install", "--target", "all", "--dry-run"])
    assert res_dry.exit_code == 0, res_dry.output
    assert not (fake_home / ".gemini").exists()
    assert not (fake_home / ".dsh").exists()
    assert not (fake_home / ".hermes").exists()
    assert list(fake_home.iterdir()) == []
    assert "DSH (Cordis Harness)" in res_dry.output
    assert "dsh-mcp-client" in res_dry.output
    assert "mcp_servers:" in res_dry.output
    assert "timeagent-mcp" in res_dry.output
    assert "~/.hermes/skills/" in res_dry.output
    assert "claude mcp add timeagent -- uv --directory" in res_dry.output
    assert '"mcpServers"' in res_dry.output

    res_agy = runner.invoke(cli.cli, ["install", "--target", "antigravity"])
    assert res_agy.exit_code == 0, res_agy.output
    link_path = fake_home / ".gemini" / "config" / "plugins" / "timeagent"
    assert link_path.is_symlink()
    assert link_path.resolve() == cli._repo_root().resolve()

    # 重複執行指向同一位置不報錯
    res_again = runner.invoke(cli.cli, ["install", "--target", "antigravity"])
    assert res_again.exit_code == 0, res_again.output

    # 若既有目錄存在，未加 --force 應拒絕、加 --force 可覆蓋
    link_path.unlink()
    link_path.mkdir()
    res_conflict = runner.invoke(cli.cli, ["install", "--target", "antigravity"])
    assert res_conflict.exit_code != 0

    res_force = runner.invoke(cli.cli, ["install", "--target", "antigravity", "--force"])
    assert res_force.exit_code == 0, res_force.output
    assert link_path.is_symlink()


def test_cli_install_dsh_and_hermes_skills_and_idempotent_rules_upsert(tmp_path, monkeypatch):
    fake_home = tmp_path / "fake_home"
    fake_home.mkdir()
    dsh_dir = tmp_path / "custom_dsh_home"
    hermes_dir = tmp_path / "custom_hermes_home"
    monkeypatch.setenv("HOME", str(fake_home))
    monkeypatch.setenv("DSH_HOME", str(dsh_dir))
    monkeypatch.setenv("HERMES_HOME", str(hermes_dir))
    monkeypatch.setattr(Path, "home", classmethod(lambda cls: fake_home))

    runner = CliRunner()

    # dry-run 不得建立 DSH_HOME / HERMES_HOME
    for tgt in ("dsh", "hermes"):
        dry = runner.invoke(cli.cli, ["install", "--target", tgt, "--dry-run"])
        assert dry.exit_code == 0, dry.output
    assert not dsh_dir.exists()
    assert not hermes_dir.exists()

    # 預先在 DSH_HOME 放入使用者自訂 AGENTS.md 內容與其他 skill，確認安裝時完整保留
    (dsh_dir / "skills" / "other-skill").mkdir(parents=True)
    (dsh_dir / "skills" / "other-skill" / "SKILL.md").write_text("# Other Skill\n", encoding="utf-8")
    (dsh_dir / "AGENTS.md").write_text(
        "# User Global Header\nAlways reply politely.\n",
        encoding="utf-8",
    )

    res_dsh = runner.invoke(cli.cli, ["install", "--target", "dsh"])
    assert res_dsh.exit_code == 0, res_dsh.output
    assert "DSH (Cordis Harness)" in res_dsh.output
    assert "@" in res_dsh.output and "dsh-mcp-client" in res_dsh.output
    for term in FORBIDDEN_TERMS:
        assert term not in res_dsh.output.lower()

    for name in SKILL_NAMES:
        installed_skill = dsh_dir / "skills" / name / "SKILL.md"
        repo_skill = REPO_ROOT / "skills" / name / "SKILL.md"
        assert installed_skill.read_text(encoding="utf-8") == repo_skill.read_text(encoding="utf-8")
    assert (dsh_dir / "skills" / "other-skill" / "SKILL.md").read_text(encoding="utf-8") == "# Other Skill\n"

    dsh_agents_first = (dsh_dir / "AGENTS.md").read_text(encoding="utf-8")
    assert "# User Global Header\nAlways reply politely." in dsh_agents_first
    assert dsh_agents_first.count(cli.RULES_START_MARKER) == 1
    assert dsh_agents_first.count(cli.RULES_END_MARKER) == 1
    assert "stage_event_draft" in dsh_agents_first

    # 在標記後追加自訂段落並故意改動標記內舊文字，驗證二次執行原位覆寫且保留前後文與冪等性
    with_footer = dsh_agents_first.replace("stage_event_draft", "OLD_STALE_RULE") + "\n# User Footer\nKeep calm.\n"
    (dsh_dir / "AGENTS.md").write_text(with_footer, encoding="utf-8")

    res_dsh_2 = runner.invoke(cli.cli, ["install", "--target", "dsh"])
    assert res_dsh_2.exit_code == 0, res_dsh_2.output
    dsh_agents_second = (dsh_dir / "AGENTS.md").read_text(encoding="utf-8")
    assert "OLD_STALE_RULE" not in dsh_agents_second
    assert "stage_event_draft" in dsh_agents_second
    assert "# User Global Header\nAlways reply politely." in dsh_agents_second
    assert "# User Footer\nKeep calm." in dsh_agents_second
    assert dsh_agents_second.count(cli.RULES_START_MARKER) == 1
    assert dsh_agents_second.count(cli.RULES_END_MARKER) == 1

    res_dsh_3 = runner.invoke(cli.cli, ["install", "--target", "dsh"])
    assert res_dsh_3.exit_code == 0, res_dsh_3.output
    assert (dsh_dir / "AGENTS.md").read_text(encoding="utf-8") == dsh_agents_second

    # Hermes 全新目錄安裝與二次冪等驗證
    res_hermes = runner.invoke(cli.cli, ["install", "--target", "hermes"])
    assert res_hermes.exit_code == 0, res_hermes.output
    assert "mcp_servers:" in res_hermes.output
    for name in SKILL_NAMES:
        assert (hermes_dir / "skills" / name / "SKILL.md").is_file()
    hermes_agents_first = (hermes_dir / "AGENTS.md").read_text(encoding="utf-8")
    assert hermes_agents_first.startswith(cli.RULES_START_MARKER)
    assert hermes_agents_first.strip().endswith(cli.RULES_END_MARKER)

    res_hermes_2 = runner.invoke(cli.cli, ["install", "--target", "hermes"])
    assert res_hermes_2.exit_code == 0, res_hermes_2.output
    assert (hermes_dir / "AGENTS.md").read_text(encoding="utf-8") == hermes_agents_first

    # 未設定環境變數時回退至 fake_home/.dsh 與 fake_home/.hermes
    monkeypatch.delenv("DSH_HOME", raising=False)
    monkeypatch.delenv("HERMES_HOME", raising=False)
    res_all = runner.invoke(cli.cli, ["install", "--target", "all"])
    assert res_all.exit_code == 0, res_all.output
    assert (fake_home / ".dsh" / "AGENTS.md").is_file()
    assert (fake_home / ".hermes" / "AGENTS.md").is_file()


def test_cli_import_ics_events_and_privacy_export(tmp_path, monkeypatch):
    cfg = _isolated_cfg(tmp_path)
    monkeypatch.setattr(cli, "settings", cfg)

    tomorrow = datetime.now(TZ).replace(hour=0, minute=0, second=0, microsecond=0) + timedelta(days=1)
    ics_bytes = _sample_ics_bytes(tomorrow)
    sample_file = tmp_path / "schedule.ics"
    sample_file.write_bytes(ics_bytes)

    runner = CliRunner()
    res_imp = runner.invoke(cli.cli, ["import-ics", str(sample_file), "--category", "固定課表與會議", "--days", "14"])
    assert res_imp.exit_code == 0, res_imp.output
    assert "已匯入 2 筆行程" in res_imp.output
    assert "略過全天行程 1 筆" in res_imp.output

    # 冪等重複匯入不產生重複事件
    res_imp2 = runner.invoke(cli.cli, ["import-ics", str(sample_file), "--category", "固定課表與會議", "--days", "14"])
    assert res_imp2.exit_code == 0, res_imp2.output
    conn = connect(cfg.db_path)
    try:
        ev_count = conn.execute("SELECT COUNT(*) FROM event").fetchone()[0]
        assert ev_count == 2
    finally:
        conn.close()

    # webcal:// 網址匯入支援
    requested_urls: list[str] = []

    def fake_get(url: str, timeout: float = 15.0, follow_redirects: bool = True):
        requested_urls.append(url)
        return SimpleNamespace(content=ics_bytes, raise_for_status=lambda: None)

    monkeypatch.setattr(httpx, "get", fake_get)
    res_url = runner.invoke(cli.cli, ["import-ics", "webcal://example.com/cal.ics", "--category", "固定課表與會議"])
    assert res_url.exit_code == 0, res_url.output
    assert requested_urls == ["https://example.com/cal.ics"]

    # events 子命令輸出
    res_events = runner.invoke(cli.cli, ["events", "--days", "7"])
    assert res_events.exit_code == 0, res_events.output
    assert "人工智慧導論" in res_events.output
    assert "固定課表與會議" in res_events.output
    assert "資工系館 301" in res_events.output

    # 隱私模式 export-ics
    priv_out = tmp_path / "privacy.ics"
    res_priv = runner.invoke(cli.cli, ["export-ics", str(priv_out), "--privacy"])
    assert res_priv.exit_code == 0, res_priv.output
    priv_text = priv_out.read_text(encoding="utf-8")
    assert "[固定課表與會議] 忙" in priv_text
    assert "人工智慧導論" not in priv_text
    assert "資工系館 301" not in priv_text


def test_plugin_manifests_skills_and_docs_compliance():
    plugin_data = json.loads((REPO_ROOT / "plugin.json").read_text(encoding="utf-8"))
    allowed_fields = {
        "name",
        "displayName",
        "description",
        "version",
        "suggestedPrompts",
        "logo",
        "author",
        "homepage",
        "repository",
        "disabled",
    }
    assert set(plugin_data.keys()).issubset(allowed_fields)
    assert plugin_data["name"] == "timeagent"
    assert isinstance(plugin_data["suggestedPrompts"], list) and len(plugin_data["suggestedPrompts"]) == 3

    mcp_cfg = json.loads((REPO_ROOT / "mcp_config.json").read_text(encoding="utf-8"))
    assert mcp_cfg == {
        "mcpServers": {
            "timeagent": {
                "command": "uv",
                "args": ["--directory", "backend", "run", "timeagent-mcp"],
            }
        }
    }

    rules_text = (REPO_ROOT / "rules" / "AGENTS.md").read_text(encoding="utf-8")
    assert not rules_text.lstrip().startswith("---")
    for tool_name in ("stage_event_draft", "confirm_event_draft", "solve_schedule_cpsat", "free_busy"):
        assert tool_name in rules_text

    files_to_scan = [
        REPO_ROOT / "plugin.json",
        REPO_ROOT / "mcp_config.json",
        REPO_ROOT / "rules" / "AGENTS.md",
        REPO_ROOT / "README.md",
        REPO_ROOT / "docs" / "USER_GUIDE.md",
        REPO_ROOT / "SPEC.md",
        *sorted((REPO_ROOT / "backend" / "app").rglob("*.py")),
    ]
    for name in SKILL_NAMES:
        p1 = REPO_ROOT / "skills" / name / "SKILL.md"
        p2 = REPO_ROOT / ".agents" / "skills" / name / "SKILL.md"
        assert p1.exists() and p2.exists()
        t1, t2 = p1.read_text(encoding="utf-8"), p2.read_text(encoding="utf-8")
        assert t1 == t2
        assert t1.startswith("---\n") and f"name: {name}" in t1 and "description:" in t1
        files_to_scan.extend([p1, p2])

    readme_text = (REPO_ROOT / "README.md").read_text(encoding="utf-8")
    guide_text = (REPO_ROOT / "docs" / "USER_GUIDE.md").read_text(encoding="utf-8")
    spec_text = (REPO_ROOT / "SPEC.md").read_text(encoding="utf-8")
    assert "docs/USER_GUIDE.md" in readme_text
    assert "mcp_servers:" in guide_text
    assert "timeagent doctor" in guide_text
    assert "v2.2" in spec_text

    for f in files_to_scan:
        lower = f.read_text(encoding="utf-8").lower()
        for term in FORBIDDEN_TERMS:
            assert term not in lower, f"禁止字詞 {term!r} 出現在 {f}"


def test_cli_install_codex_pi_and_claude_code_sandbox_and_idempotency(tmp_path, monkeypatch):
    """codex / pi / claude-code 安裝目標需支援沙盒環境變數、--dry-run 保護與冪等更新。"""
    runner = CliRunner()
    fake_home = tmp_path / "home"
    fake_home.mkdir()
    codex_dir = tmp_path / "sandbox_codex"
    pi_dir = tmp_path / "sandbox_pi"
    claude_dir = tmp_path / "sandbox_claude"

    monkeypatch.setenv("HOME", str(fake_home))
    monkeypatch.setenv("CODEX_HOME", str(codex_dir))
    monkeypatch.setenv("PI_CODING_AGENT_DIR", str(pi_dir))
    monkeypatch.setenv("CLAUDE_CONFIG_DIR", str(claude_dir))

    # --dry-run 不得建立任何沙盒目錄或家目錄檔案
    for tgt in ("codex", "pi", "claude-code"):
        dry = runner.invoke(cli.cli, ["install", "--target", tgt, "--dry-run"])
        assert dry.exit_code == 0, dry.output
        lower = dry.output.lower()
        for term in FORBIDDEN_TERMS:
            assert term not in lower
    assert not codex_dir.exists()
    assert not pi_dir.exists()
    assert not claude_dir.exists()

    # 1) Codex: 保留既有 config.toml 與 AGENTS.md 前文，並冪等插入 [mcp_servers.timeagent]
    codex_dir.mkdir(parents=True)
    (codex_dir / "config.toml").write_text('model = "custom-local"\n', encoding="utf-8")
    (codex_dir / "AGENTS.md").write_text("# Codex Custom Header\n", encoding="utf-8")

    r_codex_1 = runner.invoke(cli.cli, ["install", "--target", "codex"])
    assert r_codex_1.exit_code == 0, r_codex_1.output
    toml_1 = (codex_dir / "config.toml").read_text(encoding="utf-8")
    assert 'model = "custom-local"' in toml_1
    assert "[mcp_servers.timeagent]" in toml_1
    assert "timeagent-mcp" in toml_1
    assert toml_1.count(cli.TOML_START_MARKER) == 1
    assert (codex_dir / "skills" / "time-assistant-pipeline" / "SKILL.md").is_file()
    assert "# Codex Custom Header" in (codex_dir / "AGENTS.md").read_text(encoding="utf-8")

    # 二次執行必須冪等
    r_codex_2 = runner.invoke(cli.cli, ["install", "--target", "codex"])
    assert r_codex_2.exit_code == 0, r_codex_2.output
    assert (codex_dir / "config.toml").read_text(encoding="utf-8") == toml_1

    # 2) Pi Agent: 寫入 extensions/timeagent-mcp.ts、skills/ 與 AGENTS.md
    r_pi = runner.invoke(cli.cli, ["install", "--target", "pi"])
    assert r_pi.exit_code == 0, r_pi.output
    ext_ts = (pi_dir / "extensions" / "timeagent-mcp.ts").read_text(encoding="utf-8")
    assert "timeagent-mcp" in ext_ts and "pi.registerTool" in ext_ts
    assert (pi_dir / "skills" / "pm-partner-wbs" / "SKILL.md").is_file()
    assert (pi_dir / "AGENTS.md").is_file()
    for term in FORBIDDEN_TERMS:
        assert term not in ext_ts.lower()

    # 3) Claude Code: 寫入 skills/ 與 CLAUDE.md（而非 AGENTS.md），並保留原 CLI 輸出格式
    (claude_dir / "CLAUDE.md").parent.mkdir(parents=True)
    (claude_dir / "CLAUDE.md").write_text("# Claude Personal Header\n", encoding="utf-8")
    r_claude = runner.invoke(cli.cli, ["install", "--target", "claude-code"])
    assert r_claude.exit_code == 0, r_claude.output
    assert "claude mcp add timeagent -- uv --directory" in r_claude.output
    assert (claude_dir / "skills" / "habit-memory-curator" / "SKILL.md").is_file()
    claude_md = (claude_dir / "CLAUDE.md").read_text(encoding="utf-8")
    assert "# Claude Personal Header" in claude_md
    assert "stage_event_draft" in claude_md
    assert not (claude_dir / "AGENTS.md").exists()
