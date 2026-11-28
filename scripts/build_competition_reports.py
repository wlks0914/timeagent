#!/usr/bin/env python3
"""產製「時間代理人（TimeAgent）」兩份正式成果報告書（.docx ＋ 同內容 .md）。

1. 2026 全國 AI 專題創意競賽 — 作品說明書（克隆官方範本）
2. 115 年彰師大百萬專題探索計畫 — 成果報告書（克隆官方範本）

執行方式（不修改 backend/pyproject.toml 與 uv.lock）：

    uv run --with python-docx --with pillow python scripts/build_competition_reports.py

選項：
    --draft   圖檔尚未產生時仍可輸出（以文字佔位符替代），正式輸出請勿使用。

官方範本（rules_and_templates/）僅以 Document(template_path) 讀取，絕不覆寫。
"""

from __future__ import annotations

import argparse
import copy
import re
import sys
from dataclasses import dataclass, field
from pathlib import Path
from typing import Any

from docx import Document
from docx.enum.table import WD_TABLE_ALIGNMENT
from docx.enum.text import WD_ALIGN_PARAGRAPH, WD_LINE_SPACING
from docx.oxml import OxmlElement
from docx.oxml.ns import qn
from docx.shared import Inches, Pt, RGBColor
from docx.table import Table, _Cell
from docx.text.paragraph import Paragraph

# ---------------------------------------------------------------------------
# 路徑設定與字型／數學公式工具
# ---------------------------------------------------------------------------
SCRIPT_DIR = Path(__file__).resolve().parent
if str(SCRIPT_DIR) not in sys.path:
    sys.path.insert(0, str(SCRIPT_DIR))

from _docx_math import (  # noqa: E402
    add_symbol_safe_runs,
    audit_docx_fonts_and_math,
    ensure_math_settings,
    latex_to_omml_element,
)

REPO = SCRIPT_DIR.parent
TPL_DIR = REPO / "rules_and_templates"
TPL_AI = TPL_DIR / "2026_全國AI專題創意競賽" / "範本_作品說明書.docx"
TPL_NCUE = TPL_DIR / "115_彰師大百萬專題探索" / "115年百萬專題探索成果報告書.docx"

OUT_DIR = REPO / "docs" / "reports"
FIG_DIR = OUT_DIR / "figures"
OUT_AI_DOCX = OUT_DIR / "2026_全國AI專題創意競賽_作品說明書_時間代理人.docx"
OUT_AI_MD = OUT_DIR / "2026_全國AI專題創意競賽_作品說明書_時間代理人.md"
OUT_NCUE_DOCX = OUT_DIR / "115年百萬專題探索成果報告書_時間代理人.docx"
OUT_NCUE_MD = OUT_DIR / "115年百萬專題探索成果報告書_時間代理人.md"

FIGS = {
    "fig1": FIG_DIR / "fig1_architecture.png",
    "fig2": FIG_DIR / "fig2_internal_benchmark.png",
    "fig3": FIG_DIR / "fig3_public_benchmarks.png",
    "fig4": FIG_DIR / "fig4_workflow_demo.png",
}

REPORT_DATE = "2026/11/28"

FORBIDDEN_TERMS = (
    "qwen",
    "deepseek",
    "doubao",
    "ernie",
    "baichuan",
    "zhipu",
    "chatglm",
    "moonshot",
    "kimi",
    "minimax",
    "yi-",
)

# ---------------------------------------------------------------------------
# 排版常數
# ---------------------------------------------------------------------------
FONT_LATIN = "Times New Roman"
FONT_CJK = "標楷體"
BODY_PT = 12
TABLE_PT = 10
LINE_SPACING = 1.25
HEADER_FILL = "1F3864"  # 深藍表頭
HEADER_FONT = RGBColor(0xFF, 0xFF, 0xFF)
STRIPE_FILL = "F2F2F2"  # 淡灰斑馬紋
BORDER_COLOR = "7F7F7F"

# ---------------------------------------------------------------------------
# 核實資料（嚴禁擅改或虛構）
# ---------------------------------------------------------------------------
PROJECT_SHORT = "時間代理人"
PROJECT_FULL = "時間代理人（TimeAgent）— 融合生理節律與情境感知之零刪除確定性 AI 時間與專案排程插件"
SCHOOL = "國立彰化師範大學"
COURSE = "專題製作"
ADVISOR = "盧建余"
ADVISOR_UNIT = "國立彰化師範大學 電機與機械科技學系"
ADVISOR_PHONE = "0979762083"
PARTNER = "歐德卡科技有限公司"
AI_GROUP = "資電領域組"
AI_GROUP_NOTE = ""
AI_TEAM = "時間代理人團隊"
AI_MEMBERS = [
    {"name": "王俍錕", "role": "聯絡人／組長", "dept": "科技碩一"},
    {"name": "陳泓任", "role": "組員", "dept": "科技碩一"},
    {"name": "林廷翰", "role": "組員", "dept": "科技碩一"},
]
NCUE_MEMBERS = [
    {"name": "王俍錕", "role": "聯絡人／組長", "dept": "科技四乙", "sid": "S1131102", "email": "wangliangkun0914@icloud.com"},
    {"name": "陳泓佑", "role": "組員", "dept": "科技三乙", "sid": "S1231003", "email": "aaron.121362321024@gmail.com"},
    {"name": "陳冠維", "role": "組員", "dept": "科技二甲", "sid": "S1331028", "email": "waynewei525@gmail.com"},
]
AWARD_STATUS = "報名參賽審查中（115/12/01 截止繳件，115/12/11 公告初審結果）"
DEMO_URL_LINE = "線上展示網址(請縮網址)：https://github.com/wlks0914/timeagent"
COMPETITION_NAME = "2026 全國 AI 專題創意競賽（國立臺南大學主辦）— 大會專題類"

FIG_CAPTIONS = {
    "fig1": "圖 1　TimeAgent 系統架構：宿主 LLM 語意理解 → 20 個 Serverless-Stdio MCP 確定性工具 → Google OR-Tools CP-SAT 求解 → SQLite WAL 本機記憶與快照",
    "fig2": "圖 2　內部 24 情境論文基準五輪演進（run_00 → run_04，Overall 81.16 → 98.39）",
    "fig3": "圖 3　外部公開論文資料集 100% 全量實測（NATURAL PLAN 1,000、PSPLIB 960、SCHEDBench 400）與真實 LLM 端到端對照（Mistral Small 4，n=60）",
    "fig4": "圖 4　端到端工作流程示範：自然語言需求 → 確認卡閘門 → CP-SAT 零刪除重排 → 快照與 .ics 匯出",
}
FIG_SHORT_CAPTIONS = {
    "fig1": f"圖 1　系統架構圖：宿主 LLM → 20 個 MCP 工具 → CP-SAT 求解 → CJK BM25 記憶與 v2 快照（{REPORT_DATE}）",
    "fig2": f"圖 2　內部 24 情境基準五輪演進，Overall 81.16 → 98.39、Hard Gate 7/7（{REPORT_DATE}）",
    "fig3": f"圖 3　公開基準 100% 全量實測與 Mistral Small 4 端到端實測（{REPORT_DATE}）",
    "fig4": f"圖 4　端到端操作示範：確認卡閘門 → 零刪除重排 → v2 快照還原與 .ics 匯出（{REPORT_DATE}）",
}

# 摘要（全國賽 TBL04 第 4 列；Word 中英混合計詞嚴格落於 265–290 字）
ABSTRACT_BODY = (
    "現有大型語言模型行事曆助理多由模型直接生成排程，面對多重約束與相依限制時常發生時段重疊、遺漏前置順序或擅自刪改行程。"
    "本作品「時間代理人（TimeAgent）」採宿主 LLM 優先、確定性數學求解之插件架構："
    "由 Gemini、Claude、Cursor 與 Hermes Agent 等宿主理解語意，透過 20 個標準化 MCP 工具與三套可攜式技能，"
    "經缺結束時間反問與確認卡閘門把關，交由 Google OR-Tools CP-SAT 在零刪除與雙向原子快照復原保護下，"
    "融合 24 小時生理精力曲線查表、關鍵路徑剪枝與繁體中文 BM25 記憶模組，聯合排定行程與專案 WBS。"
    "系統通過 103 項自動化測試；自建 24 情境基準達 98.39 分、7 項硬安全閘全過且三次重跑雜湊一致；"
    "於 NATURAL PLAN 一千題可行率 1.000、PSPLIB 960 題全排入且位元一致、SCHEDBench 四百題達 0.9625；"
    "採非中資 Mistral Small 4 實測端到端可行率由 48.33% 升至 83.33%（Exact 由 33.33% 升至 73.33%）。"
)


def word_count_cjk_latin(text: str) -> int:
    """比照 Microsoft Word 字數統計：每個中文字計 1、每個連續英數詞計 1。"""
    return len(re.findall(r"[\u4e00-\u9fff]|[A-Za-z0-9]+(?:[.-][A-Za-z0-9]+)*", text))


# ---------------------------------------------------------------------------
# 內容區塊模型（同一份內容同時渲染為 .docx 與 .md）
# ---------------------------------------------------------------------------
@dataclass
class Block:
    kind: str  # h2 | h3 | p | bullets | numbered | table | fig | note | label
    text: str = ""
    items: list[str] = field(default_factory=list)
    headers: list[str] = field(default_factory=list)
    rows: list[list[str]] = field(default_factory=list)
    widths: list[float] = field(default_factory=list)
    fig: str = ""
    caption: str = ""


def H2(t: str) -> Block:
    return Block("h2", text=t)


def H3(t: str) -> Block:
    return Block("h3", text=t)


def P(t: str) -> Block:
    return Block("p", text=t)


def NOTE(t: str) -> Block:
    return Block("note", text=t)


def UL(*items: str) -> Block:
    return Block("bullets", items=list(items))


def OL(*items: str) -> Block:
    return Block("numbered", items=list(items))


def TBL(headers: list[str], rows: list[list[str]], widths: list[float], caption: str = "") -> Block:
    assert all(len(r) == len(headers) for r in rows), caption
    assert len(widths) == len(headers), caption
    return Block("table", headers=headers, rows=rows, widths=widths, caption=caption)


def FIG(key: str, caption: str | None = None) -> Block:
    return Block("fig", fig=key, caption=caption or FIG_CAPTIONS[key])


# ---------------------------------------------------------------------------
# 共用資料表
# ---------------------------------------------------------------------------
MCP_TOOL_ROWS = [
    ["查詢與情境感知", "list_categories、list_events、free_busy、context_sync", "4", "查詢分類／行程／空檔；同步睡眠時數、精力與健康情境（含穿戴裝置 Webhook 寫入之資料）"],
    ["行程建立與確認閘門", "stage_event_draft、confirm_event_draft、draft_event", "3", "先產生草稿確認卡；缺結束時間時反問而非預設 +1 小時；經使用者確認才寫入"],
    ["行程維護", "update_event、delete_event、pin_event、manage_todos", "4", "修改／刪除（需明確指令）、釘選不可移動行程、待辦清單管理"],
    ["行事曆互通（RFC 5545）", "import_ics、export_ics_file", "2", "標準 .ics 匯入匯出，可與 Google／Apple／Outlook 行事曆互通"],
    ["專案 WBS", "list_projects_and_tasks、create_project_wbs、complete_project_task", "3", "建立具多前置相依（DAG）與精力等級之 WBS；回報實際耗時以校正習慣係數"],
    ["求解與還原", "solve_schedule_cpsat、list_snapshots、snapshot_restore", "3", "CP-SAT 零刪除聯合重排；每次套用前自動快照，可一鍵還原"],
    ["習慣記憶", "memory_recall_and_save", "1", "以 SQLite WAL（LiteMemoryProvider）記憶作息偏好與耗時偏差"],
]
MCP_TOOL_ROWS.append(["合計", "—", str(sum(int(r[2]) for r in MCP_TOOL_ROWS)), "20 個確定性工具，皆由 backend/app/mcp_server.py 以 Serverless-Stdio 方式提供"])
assert MCP_TOOL_ROWS[-1][2] == "20"

BENCH_RUN_ROWS = [
    ["run_00_baseline", "基準版（貪婪排程＋基礎硬約束）", "81.16", "80.32", "81.86", "379"],
    ["run_01_cpsat_objective_energy_grid", "CP-SAT 目標函數＋精力格點", "89.34", "88.68", "89.30", "1677"],
    ["run_02_cpm_stability_darc", "CPM 剪枝＋穩定度＋DARC 風險預警", "95.69", "95.02", "95.38", "674"],
    ["run_03_final", "整合定版", "96.00", "95.60", "95.17", "637"],
    ["run_04_arch_repro", "Host-LLM-First 架構重構＋決定性重現", "98.39", "98.00", "98.78", "80"],
]

DIM_ROWS = [
    ["D1 硬約束安全閘", "25.00 / 25", "7 項 Hard Gate 通過率 1.0、guard 通過率 1.0、快照還原完整性 1.0"],
    ["D2 排程與 RCPSP", "24.26 / 25", "準時率 on_time = 0.96、關鍵路徑競爭保真 = 1.0、可移動行程排入率 = 1.0"],
    ["D3 穩定度與精力適配", "19.13 / 20", "專案重排穩定度 = 1.0、個人行程位移極小 = 0.9684、全時段精力適配 = 0.9034"],
    ["D4 診斷與順序不變性", "15.00 / 15", "順序不變 = 1.0、DARC 連鎖 F1 = 1.0、事實豐富度 = 1.0、習慣係數精度 = 1.0"],
    ["D5 效能與泛化", "15.00 / 15", "Overall P50 16 ms／P95 80 ms，Held-out P95 239 ms；泛化落差 −0.78"],
]

PUBLIC_ROWS = [
    ["NATURAL PLAN\nCalendar Scheduling\n（Google DeepMind，\narXiv:2406.04520 [1]）",
     "calendar_scheduling\n全量 1,000 / 1,000 筆",
     "• 解析成功 1000/1000（1.000）\n• Hard Feasibility 1.000（1000/1000）\n• Preference Satisfaction 1.000\n• Exact Golden Match 0.921（921/1000）\n• P50 1.0 ms／P95 3.0 ms（--exhaustive）",
     "• trip_planning（1,600）與 meeting_planning（1,000）屬旅遊／路徑規劃不屬本任務\n• Gemini-1.5-Pro 5-shot：Feasibility 0.599、Preference 0.582、Exact 0.489（5–6 人降至 0.47／0.41）\n• 79 題非 golden 但為依生理曲線擇優之合法解"],
    ["PSPLIB j30 + j60\n（Kolisch & Sprecher [25]；\narXiv:2609.03754 [14]；\narXiv:2508.15204 [2]）",
     "100% 全量 960 / 960 份 .dzn\n（480 j30＋480 j60）\n＋15/15 .dat 交叉驗證\n（共 1,920 次求解）",
     "• 全排入率 1.0000（960/960）\n• 全前驅邊 $\\mathrm{start}(v) \\ge \\mathrm{end}(u)$ 1.0000\n• 零重疊 1.0000\n• 雙次位元一致 1.0000（960/960）\n• j30 P50 547.0 ms／j60 P50 2,280.0 ms",
     "• 單人行事曆 $\\mathrm{capacity} = 1$，不建模 R1..R4 多人資源\n• 專門驗證 30 與 60 任務多匯流 DAG 相依與位元決定性（j60 啟用自適應預算 0.90\u00A0s）"],
    ["SCHEDBench\n（arXiv:2608.00991 [3]）",
     "全集 1,132 筆（6 家族）；\n100% 全量求解 400 / 400 筆 RCPSP-SM\n（j30–j120 各 100 筆，\n共 1,200 次求解）",
     "• 400 筆句型解析 1.0000（400/400）\n• 總全排入率 0.9625（385/400）\n• 雙次決定性 1.0000（400/400）\n• Canonical Relabel 0.9800（392/400）\n• j60/j90/j120 全排入均 1.0000",
     "• 全集另含 RCPSP-MM 300、JSPLib 262、NSPLib 80、INRC 69、ITC 21\n• 如實揭露：j30（$n \\le 30$，0.20\u00A0s 預算）為 85/100\n• $n > 30$ 啟用自適應預算 $\\min(2.40,\\; 0.015n)$ 後 j60–j120 均達 100/100"],
]

E2E_LLM_ROWS = [
    ["NATURAL PLAN\nCalendar Scheduling\n（分層抽樣 $n = 60$，\n2–7 人）",
     "Parse 0.9833 (59/60)\nHard Feas. **0.4833** (29/60)\nPreference 0.3833 (23/60)\nExact Golden **0.3333** (20/60)\n5-shot Pro：0.600／0.533",
     "JSON 合法 1.0000 (60/60)\nGuard 通過 0.9667 (58/60)\nHard Feas. **0.8333** (50/60)\nPreference 0.7833 (47/60)\nExact Golden **0.7333** (44/60)",
     "• 硬約束可行率 **+35.0%**、Exact **+40.0%**\n• 4–7 人會議維持 70%–100% 可行（純直排於 4–6 人跌至 20%–40%）\n• CP-SAT 求解僅 P50 1.0 ms"],
    ["SCHEDBench\nRCPSP-SM j30\n（分層抽樣 $n = 24$，\n24 種模板）",
     "JSON 合法 1.000 (24/24)\n全排入 0.4583 (11/24)\n前驅邊合法 **0.0000** (0/24)\n零重疊 **0.0000** (0/24)",
     "JSON 合法 1.000 (24/24)\nDAG 邊精確 0.0000 (0/24)\n全排入 0/24（安全拒絕）\nGuard 通過 0/24",
     "• 純 LLM 直排 100% 違反前驅或重疊\n• 無範例單輪從長文一次抽 30 節點 DAG 仍困難\n• 核心防環檢核安全擋下不完整輸入，驗證漸進式 WBS 必要"],
]

PAPER_REFS = [
    "Zheng, H. S., Mishra, S., Zhang, H., Chen, X., Chen, M., Nova, A., Hou, L., Cheng, H.-T., Le, Q. V., Chi, E. H., & Zhou, D. (2024). NATURAL PLAN: Benchmarking LLMs on Natural Language Planning. Google DeepMind. arXiv:2406.04520. DOI: 10.48550/arXiv.2406.04520.",
    "Jain, R., & Wetter, M. (2025). R-ConstraintBench: Evaluating LLMs on NP-Complete Scheduling. arXiv:2508.15204. DOI: 10.48550/arXiv.2508.15204.",
    "Sharma, S. S., & Sharma, A. (2026). SCHEDBench: A Benchmark for Evaluating LLM Constraint Faithfulness in Natural-Language Combinatorial Scheduling. arXiv:2608.00991.",
    "Sánchez-Fernández, Á., Pernas-Álvarez, J., & Crespo-Pereira, D. (2026). Agentic AI-Assisted Modeling for Production Scheduling: Assessment in Constraint Programming. arXiv:2610.10184.",
    "Li, B., Guo, Y., Hu, H., Rao, D., & Li, D. (2026). DARC: A Constraint-Diagnostic LLM Agent Framework for Day-Ahead Dispatch of Campus-Level Integrated Energy Microgrids Under Natural-Language Preferences and Forecast Uncertainty. MDPI Energies, 19(16), Art. 3817. DOI: 10.3390/en19163817.",
    "Hu, K., Yao, X., Qiao, F., & Xie, T. (2026). FJSP-E2E: A process-verified framework for automatic scheduling-model reconfiguration in smart manufacturing. Journal of Manufacturing Systems, Elsevier. DOI: 10.1016/j.jmsy.2026.08.009.",
    "Palmieri, J., Lippi, M., & Marino, A. (2026). Hybrid task planning and scheduling in heterogeneous multi-agent systems based on LLMs and constraint programming. Robotics and Autonomous Systems, Elsevier. DOI: 10.1016/j.robot.2026.105480.",
    "Lawless, C., Schoeffer, J., Le, L., Rowan, K., Sen, S., Hill, C. S., Suh, J., & Sarrafzadeh, B. (2024). “I Want It That Way”: Enabling Interactive Decision Support Using Large Language Models and Constraint Programming. ACM Trans. Interact. Intell. Syst., 14(3), Art. 22. arXiv:2312.06908. DOI: 10.1145/3685053.",
    "Ye, S., Luebbers, M. B., & Gombolay, M. (2026). A Natural Language Interface for Multi-Constraint Spatiotemporal Planning via LLM-Parameterized Mixed-Integer Scheduling and A*. Preprint.",
    "Zou, C., Yao, Y., She, S., Goodman, N. D., & Hawkins, R. D. (2026). CalBench: Evaluating Coordination–Privacy Trade-offs in Multi-Agent LLMs. Stanford University. arXiv:2605.09823.",
    "Aripineni, S., Simhadri, R. N., Tran, K., Srinivasachari, L., Yan, X., Ren, Y., Li, D., & Ding, Y. (2026). Demo: Can AI Agents Adapt to Your Daily Life? Horae, a Behavior-Aware Scheduler Grounded in Mobile Sensing. Proc. ACM MobiCom '26. DOI: 10.1145/3795866.3848481.",
    "Song, J., Ashktorab, Z., & Malone, T. W. (2025). Togedule: Scheduling Meetings with Large Language Models and Adaptive Representations of Group Availability. Proc. ACM Hum.-Comput. Interact., 9(7), CSCW332. DOI: 10.1145/3757513.",
    "Lotus, Gupta, M., Kumar, R., & Sandra, K. (2026). Trust-Aware AI Scheduling with Confidence Calibration and Failure Handling. Proc. IEEE ICCPCT 2026. DOI: 10.1109/ICCPCT70290.2026.11654929.",
    "Luo, J., Vanhoucke, M., & Coelho, J. (2026). Automated Priority Rule Design for the Resource-Constrained Project Scheduling Problem: A Large Language Model-Guided Population-Based Search. arXiv:2609.03754.",
    "Guo, J., Guo, H., Li, B., Huang, Y., Zhu, C., & Zou, Y. (2026). Disturbance-Aware Closed-Loop Rescheduling for Airport Ground Operations Via LLM-Enhanced Decision Support. Proc. IEEE AIITA 2026. DOI: 10.1109/AIITA69518.2026.11567235.",
    "Ahir, S., Shaik, H., Doboli, A., Yaseen, N., & Doboli, S. (2026). MoSAIC: Learning DAG Scheduling Heuristics from Optimal Schedules through Motif-Aware Recovery and LLM-Guided Reasoning. arXiv:2610.15205.",
    "Liu, Y., & Sun, Y. (2026). R-MALS: Role-Specialized Multi-Agent Scheduling with LLMs under Dynamic Disruptions. Proc. IEEE IJCNN 2026. DOI: 10.1109/IJCNN69854.2026.11728796.",
    "Tyshchenko, D. V., Antypenko, V. P., Nenia, A. V., & Vashchenko, S. M. (2026). Uncertainty-Aware Construction of Semantic Scheduling Instances from Incomplete Software Artifacts. Engineering, Technology & Applied Science Research (ETASR), 16(5), 40200–40206. DOI: 10.48084/etasr.21026.",
    "Xu, R., & Yan, Y. (2026). Agent Skills for Large Language Models: Architecture, Acquisition, Security, and the Path Forward. Proc. ACM CAIS 2026 Workshop AgentSkills. arXiv:2602.12430.",
    "Ehrett, C., Feltus, A., Dawson, D., Gerstner, Z., & Chu, T.-Y. (2026). BioCodex: HPC-Native Agentic Genomics Workflows via MCP RunSpecs and Asynchronous Slurm Execution. Proc. ACM PEARC '26. DOI: 10.1145/3785462.3815873.",
    "Palliyaguru, D., Abenayaka, T., Perera, H., Abeywardhana, L., Fernando, T., & Silva, N. (2026). A Protocol-Aware DAG-Based Multi-Agent Orchestration Framework for Intelligent Tourism Assistants. Proc. IEEE ECAI 2026. DOI: 10.1109/ECAI69016.2026.11613632.",
    "Xu, H., Huang, X., Liu, Y., Yu, K., & Deng, Z. (2025). TPS-Bench: Evaluating AI Agents' Tool Planning & Scheduling Abilities in Compounding Tasks. arXiv:2511.01527.",
    "Perron, L., & Didier, F. (2026). Google OR-Tools: CP-SAT Solver (v9.15). Google Optimization Tools. https://developers.google.com/optimization (accessed 2026-11-28).",
    "Desruisseaux, B. (2009). Internet Calendaring and Scheduling Core Object Specification (iCalendar). IETF RFC 5545.",
    "Kolisch, R., & Sprecher, A. (1996). PSPLIB – A project scheduling problem library. European Journal of Operational Research, 96(1), 205–216.",
    "Anthropic. (2024). Model Context Protocol (MCP) Specification. https://modelcontextprotocol.io (accessed 2026-11-28).",
]

DISCLOSURE_ROWS = [
    ["生成式 AI\n（開發輔助）", "Google Antigravity\n（Google Gemini）", "Google（美國）", "商業服務條款", "程式撰寫輔助、測試除錯、文獻整理與文件草擬；所有產出均經團隊人工審查與測試後採用"],
    ["生成式 AI\n（開發輔助）", "Anthropic Claude\n（Claude Code／Desktop）", "Anthropic（美國）", "商業服務條款", "程式重構建議、測試案例撰寫、文件校稿；亦為本插件之宿主環境之一"],
    ["生成式 AI\n（開發輔助）", "Cursor", "Anysphere（美國）", "商業服務條款", "IDE 內程式補全與重構；本插件可安裝於其 MCP 設定"],
    ["AI 宿主生態\n（插件相容）", "Hermes Agent", "Nous Research（美國）", "MIT", "作為常用宿主之一，以 Serverless-Stdio MCP 介接本插件（CLI 另支援 Codex／Pi 等擴充）"],
    ["介接協定", "Model Context Protocol\n（mcp Python SDK）", "Anthropic（美國）", "MIT", "實作 20 個 Serverless-Stdio MCP 工具"],
    ["求解器", "Google OR-Tools CP-SAT\n（ortools）", "Google（美國）", "Apache-2.0", "確定性約束排程求解核心"],
    ["本機記憶", "SQLite WAL\n（LiteMemoryProvider）", "SQLite（公有領域）\n／本團隊自建", "Public Domain", "行程、專案、習慣記憶與快照之本機儲存，資料不離開使用者電腦"],
    ["開放標準", "RFC 5545 iCalendar\n（icalendar、recurring-ical-events）", "IETF／開源社群", "BSD-2-Clause／\nLGPL-3.0+", ".ics 匯入匯出與週期事件展開"],
    ["後端套件", "FastAPI、uvicorn、pydantic、httpx、APScheduler", "開源社群", "MIT／\nBSD-3-Clause", "選配之 FastAPI＋Telegram Bot Gateway 與 Apple Watch iOS 捷徑健康 Webhook"],
    ["後端套件", "click、python-dotenv、cryptography、tzdata、Pillow", "開源社群", "BSD-3-Clause／\nApache-2.0／MIT-CMU", "timeagent CLI、環境設定、本機加密、時區與圖卡繪製"],
    ["後端套件\n（選配）", "OpenAI Python SDK", "OpenAI（美國）", "Apache-2.0", "選配之 OpenAI 相容端點用戶端；預設 lite 模式不呼叫任何雲端模型"],
    ["端到端評測模型\n（非中資）", "Mistral Small 4\n(119B MoE)", "Mistral AI（法國）", "Apache-2.0／\n學術中繼 API", "僅用於公開基準真實 LLM 端到端對照與海報 VLM 解析驗證；預設本機模式不依賴雲端模型"],
    ["語音評測模型\n（非中資）", "Whisper-1", "OpenAI（美國）", "MIT／\n學術中繼 API", "端到端端點預檢驗證（573 ms）；語音轉寫後段於中繼高負載遇上游 400/429 限流而未取得逐字稿，已如實留存紀錄"],
    ["測試與文件", "pytest、python-docx、Pillow、latex2mathml、mathml2omml、fonttools", "開源社群", "MIT／\nMIT-CMU", "103 項自動化測試、報告書組裝、原生 OMML 算式檢查與 300-DPI 圖表繪製"],
    ["公開資料集", "NATURAL PLAN\n（Calendar Scheduling）", "Google DeepMind\n（美國）", "依原始 GitHub\n發布條款", "僅作學術評測（calendar_scheduling 全量 1,000 / 1,000），未再散布原始資料"],
    ["公開資料集", "PSPLIB j30 + j60", "Kolisch & Sprecher\n（德國）", "學術研究公開使用", "僅作學術評測（100% 全量 960/960 份 .dzn ＋ 15/15 .dat），未再散布原始資料"],
    ["公開資料集", "SCHEDBench", "Sharma & Sharma\n（arXiv:2608.00991）", "依原始發布條款", "僅作學術評測（全集 1,132 筆中 100% 全量解析並求解 400/400 筆 RCPSP-SM），未再散布原始資料"],
]


# ---------------------------------------------------------------------------
# 全國賽：六大章節內容
# ---------------------------------------------------------------------------
def ai_chapters() -> dict[str, list[Block]]:
    ch1 = [
        H2("（一）創作動機"),
        P("大學生同時面對課程、專題、實習、打工與社團，時間管理的難點不在「記下行程」，而在「突發狀況後如何重新安排而不打亂既有承諾」。"
          "市面行事曆多半只負責記錄；新一代 AI 助理雖能以自然語言對話，但多數由大型語言模型（LLM）直接「生成」排程結果，"
          "在約束變多時容易出現時段重疊、遺漏任務先後相依，甚至擅自刪除或覆寫原有行程。"),
        P("文獻亦證實此一落差：Google DeepMind 的 NATURAL PLAN 基準 [1] 中，資料集內建之 Gemini-1.5-Pro 5-shot 結果在 1,000 題會議排程的硬約束可行率僅 0.599、"
          "與標準答案完全一致僅 0.489，且參與人數增至 5–6 人時可行率降至 0.47／0.41；SCHEDBench [3] 與 R-ConstraintBench [2] 亦指出 LLM 在組合排程上的約束忠實度會隨問題規模與敘述順序變化快速下滑。"
          "本團隊因此思考：能否讓 LLM 只做它擅長的「理解」，而把「保證正確」交給數學求解器 [4, 23]？"),
        H2("（二）待解決之痛點"),
        UL(
            "幻覺排程：純 LLM 生成之行程可能違反硬約束（重疊、超出可用時段、違反任務相依）[1, 2, 3]。",
            "破壞既有行程：重排時刪除或覆寫使用者原有承諾，且無法回溯還原 [10, 15, 17]。",
            "忽略個人狀態：未考量生理節律（晨型／夜型）、睡眠不足後的精力下降，以及個人「實際耗時」與預估之系統性偏差 [11, 18]。",
            "專案延誤無預警：多任務專案的關鍵路徑一旦延誤，下游任務連鎖受影響卻無人提醒 [5, 14, 16]。",
            "工具綁死與隱私疑慮：多數 AI 排程服務須將完整行事曆上傳雲端，且只能在單一 App 中使用 [10, 19, 26]。",
        ),
        H2("（三）創作目的"),
        OL(
            "確定性與零刪除：所有排程決策由 Google OR-Tools CP-SAT [23] 求解，硬約束可證明成立；不刪除任何既有行程，每次套用前自動快照，可一鍵復原。",
            "生理節律與情境感知：融合精力曲線、睡眠與穿戴裝置健康資料 [11]、個人習慣係數 [18]，把高專注任務排進高精力時段。",
            "專案 WBS 與連鎖風險預警：支援多前置相依（DAG）之工作分解結構，以 CPM 關鍵路徑分析 [14, 25] 與 DARC 式診斷 [5] 主動提示下游受影響任務。",
            "可攜插件、本機優先：以 Serverless-Stdio MCP [26] 與可攜式 Skills [19] 形式，支援 Google Antigravity（Gemini）、Anthropic Claude、Cursor 與 Hermes Agent 等 4 類常用宿主（CLI 另支援 Codex／Pi 等擴充），資料以 SQLite WAL 保存在本機。",
        ),
    ]

    ch2 = [
        H2("（一）作品簡介"),
        P("「時間代理人（TimeAgent）」不是另一個需要重新學習的行事曆 App，而是一套可安裝於多種 AI 宿主的時間與專案排程插件。"
          "使用者在熟悉的 AI 對話介面中以自然語言提出需求（例如「明天下午三點和指導老師開會一小時」「這週要交專題報告，幫我拆成任務排進去」），"
          "宿主 LLM 負責理解語意並呼叫本插件的確定性 MCP 工具 [26]；排程正確性則完全由 CP-SAT 求解器 [23] 與規則守門員（guard）保證。"),
        FIG("fig1"),
        H2("（二）核心創新"),
        UL(
            "Host-LLM-First 分工架構：LLM 只負責「語意解析與溝通」，不直接決定時間 [4, 7, 9]；20 個 MCP 工具全部為確定性函式，相同輸入必得相同輸出。",
            "確認卡閘門（Provenance Gate）：遵循 BioCodex [20] RunSpecs 與信任校準原則 [12, 13]，stage_event_draft 會檢查使用者原話是否真的提供結束時間或時長，若未提供則回傳 needs_info 要求反問，杜絕 LLM 擅自假設「預設一小時」。",
            "零刪除＋雙向快照復原：借鏡 CalBench [10] 最小擾動邊界，guard.py 於套用前驗證「既有行程不得消失、釘選行程不得移動」，snapshot.py（v2）同步快照與還原 event、event_meta 與 project_task 排程狀態（status／scheduled_event_id），移除未釘選之後續求解器生成 [專案] 事件、保留使用者新建事件（kept_newer_event_ids），並自動建立 undo_to 快照支援雙向復原。",
            "生理精力查表約束：承襲 Horae [11] 生理感知與有界工時校正精神 [18]，health.compile_energy_curve 編譯 24 小時精力曲線 hourly_curve（$E(h) \\in \\{1, 2, 3\\}$，low 任務反向為 $4 - E(h)$），pm_planner.py 以 add_allowed_assignments 對 4 切片偏移 $[0, d//3, (2d)//3, \\max(0, d-1)]$ 之跨度總和 $E_{\\mathrm{sum}} \\in [4, 12]$ 做查表約束，並以 habits.py 之個人耗時係數 $\\mu \\in [0.8, 1.8]$ 校正任務長度（評測時另獨立檢核每 15 分鐘切片全區間對齊）。",
            "專案 DAG 聯合求解與風險預警：結合 CPM 先驗規則與圖結構特徵 [14, 16]，pm_planner.py 以 project_task_dep 匯流表支援多前置相依，搭配 CPM 剪枝、拓撲貪婪 Warm-Start 與 downstream_impacted 連鎖風險標註。",
            "隱私與離線可攜記憶：privacy.py 對外輸出前遮罩敏感欄位 [10]；預設 LiteMemoryProvider v2 採用零外部相依 Hybrid CJK 2/3-gram ＋ ASCII/時間 BM25（無空白繁體中文長句召回率由 31.2% 提升至 100.0%、延遲 P50 1.5 ms），存於本機 SQLite WAL。",
        ),
        H2("（三）相關研究定位"),
        P("本作品的設計借鏡五大研究主軸共 22 篇文獻：(1) 純 LLM 排程失效實證：NATURAL PLAN [1]、R-ConstraintBench [2]、SCHEDBench [3] 揭示純模型直排之失效與順序敏感模式；"
          "(2) LLM＋CP-SAT 混合求解：Agentic CP Modeling [4]、DARC [5]、FJSP-E2E [6]、Hybrid Task Planning [7]、“I Want It That Way” [8]、Multi-Constraint Spatiotemporal Planning [9] 驗證契約式參數化混合架構的可行性；"
          "(3) 個人感測、隱私與信任工程：CalBench [10]、Horae [11]、Togedule [12]、Trust-Aware AI Scheduling [13] 強調行為感測、最小擾動與信心校準；"
          "(4) 專案 DAG、關鍵路徑與動態擾動重排：Automated Priority Rule RCPSP [14]、Disturbance-Aware Rescheduling [15]、MoSAIC [16]、R-MALS [17]、Uncertainty-Aware MS-RCPSP [18]（並對接 PSPLIB [25]）提供關鍵路徑、局部凍結抗抖動與工時倍率理論基礎；"
          "(5) MCP 工具協定與可攜式 Skills 安全治理：Agent Skills Survey [19]、BioCodex [20]、Protocol-Aware DAG [21]、TPS-Bench [22] 則支持以 MCP [26]＋可攜式 Skills 封裝能力、結合 OR-Tools [23] 與 RFC 5545 [24] 跨宿主重用的路線。"
          "TimeAgent 的定位是把上述 22 篇研究成果整合成一個「個人可日常使用、且結果可驗證」的插件。"),
    ]

    module_rows = [
        ["MCP 介面層", "backend/app/mcp_server.py", "20 個確定性 MCP 工具（Serverless-Stdio）[26]，宿主 LLM 透過工具描述即可得知使用規範"],
        ["可攜式 Skills", "skills/time-assistant-pipeline、\npm-partner-wbs、\nhabit-memory-curator", "行程管線、專案 WBS 夥伴、習慣記憶策展三套工作流程說明，可直接放入各宿主之 skills 目錄 [19]"],
        ["宿主規則", "rules/AGENTS.md", "宿主共用之行為規則（零刪除、確認卡、缺結束時間反問）"],
        ["命令列工具", "timeagent CLI", "init、doctor、install、import-ics、export-ics、events、sync、solve、snapshot list|restore、model"],
        ["排程求解", "pm_planner.py、rescheduler.py", "CP-SAT [23] 聯合求解、CPM 剪枝、拓撲貪婪 Warm-Start、自適應決定性預算（$n \\le 30$ 採 0.20\u00A0s，$n > 30$ 採 $\\min(2.40,\\; 0.015n)$）"],
        ["安全守門", "guard.py、snapshot.py", "零刪除與釘選不可移動驗證；v2 快照同步備份與還原 event、event_meta、project_task 狀態，並建 undo_to 雙向復原"],
        ["隱私", "privacy.py", "對外輸出敏感欄位遮罩、隱私零外洩檢核 [10]"],
        ["個人化", "habits.py、health.py、\ncontext_providers.py", "習慣耗時係數 [18]、睡眠／精力狀態、情境提供者（含穿戴裝置健康資料 [11]）"],
        ["選配閘道", "FastAPI＋Telegram Bot Gateway", "行動端對話入口；Apple Watch iOS 捷徑 Webhook：/api/webhooks/health"],
        ["本機儲存", "SQLite WAL\n（LiteMemoryProvider v2）", "Hybrid CJK 2/3-gram ＋ ASCII/時間 BM25 本機記憶與快照皆存於使用者電腦（16/16 100% 召回、準確率 93.8%）"],
    ]

    compare_rows = [
        ["1. 排程決策方式", "宿主 LLM 理解＋\nCP-SAT 確定性求解", "使用者\n手動安排", "AI 自動排程\n（演算法未公開）", "依習慣與優先序\n自動排入", "LLM 直接生成\n文字排程"],
        ["2. 硬約束保證\n（不重疊／相依）", "◎ 求解器保證，\n7 項 Hard Gate 全通過", "△ 僅提示衝突", "○", "○", "× 易出現幻覺"],
        ["3. 既有行程保護\n（零刪除／快照）", "◎ 零刪除驗證＋\n自動快照一鍵復原", "○ 手動維護", "△", "△", "×"],
        ["4. 生理節律／\n精力適配", "◎ 精力曲線查表＋\n睡眠／穿戴資料", "×", "△", "○ 習慣時段", "△ 依提示詞"],
        ["5. 專案 WBS 多前置相依與關鍵路徑", "◎ DAG＋CPM 剪枝", "×", "○ 專案任務", "△", "△"],
        ["6. 連鎖延誤\n風險預警", "◎ downstream_impacted 追溯\n（基準 DARC F1 = 1.0）", "×", "△", "×", "×"],
        ["7. 跨 AI 宿主\n可攜性", "◎ MCP＋Skills，支援 4 類常用宿主\n（CLI 另支援 Codex／Pi 等擴充）", "×", "×", "×", "× 綁定單一服務"],
        ["8. 資料隱私\n與部署", "◎ 本機 SQLite WAL，\n敏感欄位遮罩", "雲端", "雲端 SaaS", "雲端 SaaS", "雲端"],
        ["9. 開放標準互通", "◎ RFC 5545 .ics\n匯入匯出", "◎", "○", "○", "×"],
    ]

    ch3 = [
        H2("（一）系統架構與模組"),
        P("系統由「宿主 LLM 層、MCP 介面層、確定性核心層、本機儲存層」四層構成（如圖 1）。下表列出主要模組與其對應之程式檔案："),
        TBL(["層級／模組", "程式檔案／元件", "功能說明"], module_rows, [1.25, 2.15, 3.55], "表 1　主要模組與對應程式"),
        H2("（二）20 個確定性 MCP 工具分類"),
        P("所有工具皆以 typing.Annotated＋pydantic Field 說明參數語意，透過標準化 MCP 協定 [26] 暴露介面並整合 RFC 5545 [24]；宿主即使未載入 Skills，也能從 tools/list 得知「缺結束時間須反問」等規範。"),
        TBL(["類別", "MCP 工具", "數量", "功能重點"], MCP_TOOL_ROWS, [1.25, 2.45, 0.55, 2.75], "表 2　20 個確定性 MCP 工具分類"),
        H2("（三）三大可攜式 Skills 與 timeagent CLI"),
        UL(
            "time-assistant-pipeline：安排／查詢／重排行程之標準管線——先查現況與健康精力，經缺結束時間反問與確認卡閘門建立行程，最後呼叫 CP-SAT 產出零刪除重排與快照 [21, 22]。",
            "pm-partner-wbs：宿主依領域知識將目標拆為 3–8 個具 DAG 相依與精力等級之子任務，結合個人習慣係數寫入核心，交由 CP-SAT 聯合求解並審查連鎖風險。",
            "habit-memory-curator：記錄作息偏好、睡眠時數與實際耗時，回饋至 habits.py 之耗時係數與精力曲線。",
            "timeagent CLI：init（初始化本機資料庫）、doctor（環境診斷）、install（一鍵寫入各宿主 MCP 設定與 Skills [19]）、import-ics／export-ics、events、sync、solve、snapshot list|restore、model。",
        ),
        H2("（四）CP-SAT 排程模型關鍵技術"),
        UL(
            "決策變數：每日預設作息窗為 07:00–23:00；個人可移動行程採 5 分鐘格點，專案 WBS 子任務採 15 分鐘主網格並結合 5 分鐘對齊之固定／可動事件邊界點（支援奇數分鐘 .ics 空檔），釘選與已開始事件為不可移動區間 [23]。",
            "硬約束：AddNoOverlap 確保不重疊；project_task_dep 多前置匯流表建立 $\\mathrm{start}(v) \\ge \\mathrm{end}(u)$；截止時間、可用時段與鑽石型相依閘（diamond gate）嚴格成立。",
            "精力適配：health.compile_energy_curve 編譯 24 小時 hourly_curve（$E(h) \\in \\{1, 2, 3\\}$，low 任務反向為 $4 - E(h)$），pm_planner.py 預先計算 4 切片跨度總和 $E_{\\mathrm{sum}} \\in [4, 12]$ 並以 add_allowed_assignments 映射，於目標函數最大化精力對齊加權和（同時抑制延遲與位移）；評測另獨立以每 15 分鐘切片檢核全區間對齊。",
            "效率與決定性：CPM 剪枝縮小可行域、拓撲貪婪解作為 Warm-Start [14, 16]；以自適應決定性預算（$n \\le 30$ 採 0.20\u00A0s，$n > 30$ 採 $\\min(2.40,\\; 0.015n)$）取代牆鐘時間限制並加入結構化平手規則，確保相同輸入在不同次執行得到位元一致之結果。",
            "風險預警：downstream_impacted 依 DAG 推導受延誤影響之下游任務，提供 DARC 式 [5] 可落地的診斷說明。",
            "安全網：guard.py 驗證零刪除與釘選不變 [15, 17]；snapshot.py（v2）同步快照與還原 event、event_meta 及 project_task 排程狀態（status／scheduled_event_id），還原時移除未釘選之後續求解器生成 [專案] 事件、保留使用者新建事件（kept_newer_event_ids）並建立 undo_to 快照支援雙向復原；privacy.py 遮罩敏感欄位 [10]。",
        ),
        H2("（五）與同質性作品比較（9 維度）"),
        P("下表以 9 個維度比較 TimeAgent 與常見同質性工具（◎ 完整支援、○ 部分支援、△ 有限、× 不支援；同質產品依其公開功能說明整理）："),
        TBL(["比較維度", "TimeAgent（本作品）", "Google Calendar", "Motion", "Reclaim.ai", "純 LLM 聊天助理"],
            compare_rows, [1.25, 1.70, 1.05, 1.00, 1.00, 1.00], "表 3　同質性產品 9 維度比較"),
    ]

    ch4 = [
        H2("（一）自動化測試"),
        P("專案共 103 項 pytest 自動化測試全數通過，涵蓋 MCP 工具行為、確認卡閘門、零刪除守門、快照還原、.ics 互通、CLI 安裝流程、專案 DAG 循環偵測、60 任務大型 DAG 決定性與隱私遮罩。"
          "測試全程使用暫存目錄與 monkeypatch，不觸碰使用者真實家目錄。"),
        H2("（二）內部 24 情境論文基準（12 Dev＋12 Held-out）"),
        P("本團隊參考前述文獻設計 24 個情境，分屬 6 大族群（硬安全閘／隱私／快照與規模、約束遞增與順序不變 [3]、奇數分鐘與 .ics 時空 [9, 24]、生理節律精力適配 [11]、RCPSP 資源競爭與延遲 [14, 25]、擾動穩定與 DARC [5, 15, 17]），"
          "其中 12 題為開發集（Dev）、12 題為保留測試集（Held-out），並設定 7 項 Hard Safety Gate（零刪除、鎖定不可變、不重疊、DAG 先後、未知降級、隱私零外洩、鑽石閘嚴格），任一失敗即判為不合格。"),
        TBL(["版本", "主要改動", "Overall", "Dev", "Held-out", "P95 (ms)"], BENCH_RUN_ROWS, [2.35, 1.70, 0.70, 0.60, 0.80, 0.85], "表 4　五輪基準演進"),
        FIG("fig2"),
        P("最終版 run_04_arch_repro 取得 Overall 98.39/100（Dev 98.00、Held-out 98.78，泛化落差 −0.78，保留集表現不低於開發集），Hard Gate 7/7 PASS（1.0）。各維度得分如下："),
        TBL(["評分維度", "得分", "關鍵指標"], DIM_ROWS, [1.65, 1.05, 4.30], "表 5　run_04 五大維度得分"),
        P("決定性重現：連續 3 次獨立重跑，schedule_diff_count = 0、score_diff_max = 0.0，三次輸出之 SHA256 雜湊完全相同。"),
        H2("（三）外部公開論文資料集 100% 全量實測"),
        P("為避免「自己出題自己考」，本團隊另自官方網址下載並驗證 3 個公開論文資料集 [1, 2, 3, 14, 25]（macOS arm64、OR-Tools 9.15；"
          "--exhaustive 六執行緒全量無抽樣驗證總耗時 1,082.36 s，先前單執行緒抽樣基線 main 125.79 s / test-mac 170.42 s）。"
          "求解迴圈內維持 0 次 LLM 自回歸推論呼叫，前置採用確定性解析器直接進入 C++ OR-Tools CP-SAT 核心"
          "（$n \\le 30$ 鎖定 max_deterministic_time = 0.20\u00A0s，$n > 30$ 自適應擴展至 $\\min(2.40,\\; 0.015n)$），不同於純 LLM 論文逐題耗費數秒進行自回歸生成。"
          "各資料集皆達成 100% 全量驗證：NATURAL PLAN [1] calendar_scheduling 全量 1,000 / 1,000 筆；"
          "PSPLIB [25] 全量 960 / 960 份 .dzn（480 j30＋480 j60）與 15/15 .dat 交叉驗證（共 1,920 次求解）；"
          "SCHEDBench [3] 全集共 1,132 筆跨 6 家族，本實測針對全部 400 / 400 筆 RCPSP-SM（j30/j60/j90/j120 各 100 筆）執行 100% 全量 3 輪求解（1,200 次求解）："),
        TBL(["資料集", "實測規模與總量", "TimeAgent 實測結果", "對照與誠實邊界"], PUBLIC_ROWS, [1.45, 1.45, 2.05, 2.05], "表 6　公開論文資料集實測"),
        FIG("fig3"),
        H2("（四）真實非中資 LLM 端到端公開基準與多模態服務實測（零正規式解析）"),
        P("為補充驗證「真實大型語言模型直接讀取自然語言原始題目 → JSON Schema 語意抽取（完全禁用正規式規則解析）→ TimeAgent MCP 工具與 CP-SAT 求解」"
          "之端到端效果，本團隊於國立勤益科技大學校園 A100 中繼平台（OpenAI 相容端點）採用非中資開源模型 Mistral Small 4（119B MoE，temperature = 0.0，HTTP 429 = 0，總耗時 834.59 s），"
          "直接於 NATURAL PLAN [1]（$n = 60$，依 2–7 位與會者及 1–5 天分層抽樣）與 SCHEDBench [3] RCPSP-SM j30（$n = 24$，涵蓋 24 種模板）對照「純 LLM 直排」與「TimeAgent」："),
        TBL(["公開基準套件", "純 Mistral Small 4 直排", "TimeAgent\n（Schema → MCP/CP-SAT）", "實測結論與誠實診斷"],
            E2E_LLM_ROWS, [1.25, 1.85, 1.95, 1.95], "表 7　真實非中資 LLM（Mistral Small 4）端到端公開基準對照"),
        P("此外，多模態與即時感測端到端全流程驗證（Mistral Small 4 VLM 海報解析 287 ms、confidence = 0.98，精確偵測缺失結束時間並觸發 needs_info 反問閘門；免金鑰 Open-Meteo 即時氣象與 OSRM 真實路網延遲；Apple Watch 重疊睡眠去重與 CRF 圖卡生成；RFC 5545 週期課表冪等展開與 v2 雙向快照復原）均已完成實測；OpenAI Whisper-1 完成端點預檢（573 ms），僅語音轉寫後段於中繼高負載遇上游 400/429 限流而未取得逐字稿，已如實留存紀錄。"),
        H2("（五）端到端操作示範"),
        FIG("fig4"),
        OL(
            "使用者於宿主（例如 Google Antigravity 或 Claude Desktop）輸入：「週四下午和老師討論專題」。",
            "宿主呼叫 stage_event_draft；因未提供結束時間，工具回傳 needs_info，宿主反問「預計討論多久？」而非自行假設。",
            "使用者回覆後產生確認卡，confirm_event_draft 寫入行程；若與既有行程衝突，呼叫 solve_schedule_cpsat 進行零刪除重排。",
            "求解前自動快照；結果回報位移最小之調整與受影響之專案任務（downstream_impacted）；若對排程結果不滿意，可執行 snapshot_restore 一鍵復原。",
            "最終行程可以 export_ics_file 匯出為標準 .ics，同步至手機行事曆。",
        ),
    ]

    ch5 = [
        H2("（一）結論"),
        P("TimeAgent 證明了「LLM 負責理解、求解器負責正確」的分工可以同時兼顧自然語言的易用性與排程結果的可驗證性。"
          "在內部 24 情境基準中，系統由 81.16 分逐步提升至 98.39 分且 7 項硬安全閘全數通過；在外部 NATURAL PLAN 1,000 題 [1] 中硬約束可行率達 1.000，"
          "相較資料集內建 Gemini-1.5-Pro 5-shot 之 0.599 大幅提升，且在 2–7 人會議規模皆維持 1.000；以非中資 Mistral Small 4 執行真實 LLM 端到端實驗（$n = 60$，零正規式）更證實可行率由 48.33% 提升至 83.33%（+35.0%）、Exact Match 由 33.33% 躍升至 73.33%（+40.0%）。"
          "PSPLIB [25] 全部 960 組（480 j30＋480 j60）亦全數合法排入並位元一致重現；SCHEDBench [3] 400 筆 RCPSP-SM 全量求解總全排入率達 0.9625（j60/j90/j120 全數 100/100）；預設離線記憶 LiteMemoryProvider v2 更將繁體中文無空白長句召回推升至 100%。"
          "插件化設計讓同一套核心支援 Google Antigravity（Gemini）、Anthropic Claude、Cursor 與 Hermes Agent 等 4 類常用宿主（CLI 另支援 Codex／Pi 等擴充），資料保存在使用者本機。"),
        H2("（二）限制與誠實邊界"),
        UL(
            "資料集範疇與求解邊界：NATURAL PLAN [1] 僅評測與行事曆直接相關之 calendar_scheduling（全量 1,000 / 1,000；同論文 trip_planning 1,600 與 meeting_planning 1,000 屬旅遊與空間路徑規劃）；PSPLIB [25] 雖已完成 960 / 960 全量（480 j30＋480 j60），仍採單人行事曆 $\\mathrm{capacity} = 1$、未建模 R1..R4 多人可再生資源；SCHEDBench [3] 全集 1,132 筆跨 6 家族中 100% 全量求解 400 / 400 筆 RCPSP-SM（大於 30 任務採自適應預算使 j60–j120 全達 100/100；$n \\le 30$ 之 j30 因維持 0.20\u00A0s 決定性預算上限而有 15 題未排滿，照實回報 85/100，總體 385/400 = 0.9625）。",
            "長文大型 DAG 單輪自然語言抽取邊界：真實 Mistral Small 4 端到端實測證明中小型會議約束可達 83.33% 可行，但若未經範例引導而單輪自長文一次抽取 30 節點以上之緊密相依 DAG（SCHEDBench j30，$n = 24$），純 LLM 直排 100% 違規且單輪抽取亦難一步精確（0/24），故需仰賴漸進式 WBS 對話確認與後端防環檢查把關；此外，確定性全量基準之前置轉換係由確定性解析器完成。",
            "目前評測以基準資料集與團隊自測為主，尚未進行大規模真實使用者長期研究。",
        ),
        H2("（三）未來建議"),
        UL(
            "擴充多人共享資源與團隊行事曆協調（含隱私保護之空檔交換）[10, 12]，延伸至小型團隊專案管理。",
            "提供可調式決定性預算，在大型專案中於「速度、決定性、最佳性」之間讓使用者自行取捨。",
            "與合作廠商歐德卡科技有限公司持續進行場域試用，蒐集真實使用回饋以校正精力曲線與耗時模型。",
            "強化行動端體驗（iOS 捷徑、穿戴裝置）與可近性設計，降低非技術使用者的安裝門檻。",
        ),
    ]

    ch6 = [
        H2("（一）學術參考文獻"),
        Block("numbered", items=PAPER_REFS),
        H2("（二）生成式 AI 工具、開源套件與公開資料集授權揭露聲明暨非中資聲明專表"),
        P("依本競賽規定三.3，本作品據實揭露所使用之生成式 AI 工具、開源程式、公開資料集及其授權與使用方式如下："),
        TBL(["類別", "名稱", "來源／開發者", "授權", "本作品使用方式"], DISCLOSURE_ROWS, [1.20, 1.50, 1.35, 1.05, 1.90], "表 8　生成式 AI 工具、開源套件與公開資料集授權揭露"),
        H3("非中資聲明"),
        P("本團隊鄭重聲明：本作品之系統版本、程式碼、說明書、架構圖、截圖與展示影片，皆未使用任何來源自中國或中資之開源模型、介接工具（含 API、MCP）或雲端服務進行 AI 訓練及應用推論；"
          "預設記憶元件為本團隊自建之 SQLite WAL（LiteMemoryProvider v2 CJK BM25），排程求解為 Google OR-Tools CP-SAT，所支援之 AI 宿主涵蓋 Google Antigravity（Google Gemini）、"
          "Anthropic Claude（Claude Code／Claude Desktop）、Cursor 與 Hermes Agent（Nous Research）等 4 類常用宿主（CLI 另支援非中資之 Codex／Pi 等擴充），真實端到端基準亦明確選用非中資之 Mistral Small 4（法國 Mistral AI）與 Whisper-1（美國 OpenAI）。上述生成式 AI 工具僅作為開發輔助與系統相容／效能驗證，所有程式與文字皆經團隊成員審查、測試並負最終責任。"),
        H3("AI 使用方式與創作歷程說明"),
        UL(
            "需求分析、系統架構、評測設計與所有關鍵決策由團隊成員與指導老師討論決定。",
            "生成式 AI 用於程式草稿、測試案例建議與文件校稿；每次變更皆以 103 項自動化測試與 24 情境基準驗證後才合併。",
            "創作歷程保存於 Git 版本紀錄與 benchmarks/results/ 公開基準測試檔案，主辦單位如有需要可隨時提供。",
        ),
    ]
    return {"一": ch1, "二": ch2, "三": ch3, "四": ch4, "五": ch5, "六": ch6}


AI_CHAPTER_TITLES = {
    "一": "一、 創作動機與目的",
    "二": "二、 前言（相關創新或產品簡介）",
    "三": "三、 作品描述與特色說明，或與同質性作品比較",
    "四": "四、 作品成果",
    "五": "五、 結論與建議",
    "六": "六、 參考文獻",
}


# ---------------------------------------------------------------------------
# 百萬專題：r18 自評與建議（三大段落）
# ---------------------------------------------------------------------------
NCUE_R18_SECTIONS: list[tuple[str, list[Block]]] = [
    ("【一、成果說明（對照原申請書四階段計畫目標與量化驗證）】", [
        P("第一階段（115 年 4–6 月）探索變數與 API：完成行程、分類、專案、任務、睡眠與精力等資料模型設計；確立 RFC 5545（.ics）匯入匯出、Open-Meteo／OSRM 外部氣象與路網延遲安全降級介面，以及健康資料介接方式（Apple Watch iOS 捷徑 Webhook：/api/webhooks/health，以標準化模擬 HealthKit 負載完成測試）。"),
        P("第二階段（115 年 6–9 月）架構與測試：建立 Google OR-Tools CP-SAT 排程核心、guard.py 零刪除守門與 snapshot.py 快照還原；設計 24 情境論文基準（12 Dev＋12 Held-out、6 大族群、7 項 Hard Safety Gate），由 run_00 之 81.16 分提升至 run_03 之 96.00 分。"),
        P("第三階段（115 年 10 月）本機與手機／穿戴同步：由早期單一原型架構演進並標準化為通用 Serverless-Stdio MCP（20 個確定性工具）與可攜 Skills；完成 SQLite WAL 本機記憶（LiteMemoryProvider v2 Hybrid CJK 2/3-gram ＋ ASCII/時間 BM25，繁體中文 16/16 100% 召回、P50 1.5 ms）與 snapshot.py v2 雙向原子快照（含 project_task 狀態復原與 undo_to），並提供選配 FastAPI＋Telegram Bot Gateway。"),
        P("第四階段（115 年 11–12 月）一般化與 WBS 延伸＋全國賽：pm_planner.py 支援多前置相依 DAG、CPM 剪枝、downstream_impacted 連鎖風險預警與自適應預算（$n \\le 30$ 採 0.20\u00A0s，$n > 30$ 採 $\\min(2.40,\\; 0.015n)$）；"
          "最終 run_04 達 98.39/100、Hard Gate 7/7 PASS、3 次重跑 SHA256 全相同；103 項 pytest 全數通過；外部 NATURAL PLAN 1,000 題、PSPLIB 960 題（$\\mathrm{capacity} = 1$）與 SCHEDBench 400 筆 RCPSP-SM 100% 全量驗證完成，"
          "並以非中資 Mistral Small 4（119B MoE）完成真實 LLM 端到端實測（NATURAL PLAN $n = 60$ 硬約束可行率 83.33% vs. 純直排 48.33%，提升 +35.0%），報名 2026 全國 AI 專題創意競賽。"),
    ]),
    ("【二、專題融入 AI 使用情形說明】", [
        P("產品層：採「宿主 LLM 優先、確定性求解」架構。Google Gemini（Google Antigravity）、Anthropic Claude（Claude Code／Claude Desktop）、Cursor、Hermes Agent（Nous Research）等宿主 LLM 負責自然語言理解與對話，"
          "並透過 MCP 呼叫本專題工具；真實端到端基準亦以非中資 Mistral Small 4（119B MoE）驗證自然語言 MCP→CP-SAT 聯合排程與 VLM 海報解析（287 ms，conf = 0.98，觸發缺結束時間反問閘門），Whisper-1 完成端點預檢（573 ms；Step 3 語音轉寫因上游 400/429 限流未產出逐字稿並如實留存紀錄），實際排程全由 CP-SAT 數學求解器決定，避免 LLM 幻覺造成行程衝突或誤刪。"),
        P("個人化層：以習慣記憶（$\\mu \\in [0.8, 1.8]$）與健康資料校正任務耗時係數與生理精力曲線（$E(h) \\in \\{1, 2, 3\\}$），使 AI 建議貼近使用者實際作息。"),
        P("開發層：使用 Google Antigravity、Claude Code 與 Cursor 輔助程式撰寫、測試與文獻整理，所有產出皆經成員審查並以自動化測試驗證；全程未使用任何中國或中資之模型、API 或服務，並於競賽作品說明書據實揭露。"),
    ]),
    ("【三、自我評量與未來建議】", [
        P("自我評量：四階段目標均如期完成，並以內部基準（98.39/100）、三個外部公開論文資料集（100% 無抽樣全量）及 Mistral Small 4 真實 LLM 端到端基準（+35.0% 可行率／+40.0% Exact 提升）量化驗證；團隊成員在約束規劃、MCP 插件設計、軟體測試與學術評測方法上皆有明確成長。"),
        P("不足之處：SCHEDBench j30（100 題）中有 15 題受限於 0.20\u00A0s 決定性時間預算未全數排入（j60/j90/j120 已透過自適應預算全達 100/100）；PSPLIB 實測未建模多人資源；零範例單輪直接從長文抽取 30 節點 DAG 對純 LLM 仍極困難（0/24），凸顯漸進式 WBS 互動與後端檢查之必要；尚缺大規模真實使用者長期研究。"),
        P("未來建議：(1) 擴充多人共享資源與團隊行事曆協調；(2) 提供可調式決定性預算；(3) 與歐德卡科技有限公司深化場域試用與產學合作計畫申請；(4) 優化行動端與穿戴裝置體驗，降低安裝門檻。"),
    ]),
]

NCUE_R17_DETAIL = (
    f"合作說明：本團隊與合作廠商「{PARTNER}」共同界定個人工作者與中小團隊之行程與專案排程需求，"
    "將本專題之 MCP 插件、CP-SAT 確定性排程核心、24 情境基準與公開資料集實測成果整理為技術文件與可行性驗證資料，"
    "協助廠商撰擬產學合作相關計畫（如 SBIR）申請之技術構想、系統架構與量化驗證內容；後續並規劃於廠商場域試用以蒐集回饋。"
)

NCUE_R26_TITLE = "【量化指標暨系統交付總覽】"
NCUE_R26_ITEMS = [
    "系統交付：20 個確定性 MCP 工具（Serverless-Stdio）、3 套可攜式 Skills（time-assistant-pipeline、pm-partner-wbs、habit-memory-curator）、rules/AGENTS.md、timeagent CLI（init、doctor、install、import-ics、export-ics、events、sync、solve、snapshot list|restore、model）、選配 FastAPI＋Telegram Bot Gateway 與 Apple Watch iOS 捷徑健康 Webhook。",
    "軟體品質與記憶效能：103 項 pytest 自動化測試全數通過；LiteMemoryProvider v2（CJK 2/3-gram ＋ ASCII/時間 BM25）繁體中文記憶召回達 16/16（100%）、準確率 93.8%（語意 16/16）、Recall P50 1.5 ms；v2 快照同步還原專案狀態。",
    "內部 24 情境基準（12 Dev＋12 Held-out）：run_00 81.16 → run_01 89.34 → run_02 95.69 → run_03 96.00 → run_04 98.39/100；Hard Gate 7/7 PASS；D1 25.00／D2 24.26／D3 19.13／D4 15.00／D5 15.00；Overall P50 16 ms、P95 80 ms。",
    "決定性重現：連續 3 次獨立重跑 schedule_diff_count = 0、score_diff_max = 0.0、SHA256 全相同。",
    "NATURAL PLAN（n = 1,000 / 1,000）：Hard Feasibility 1.000、Preference Satisfaction 1.000、Exact Golden Match 0.921；對照 Gemini-1.5-Pro 5-shot 0.599／0.582／0.489；P95 3.0 ms。",
    "PSPLIB j30 + j60（100% 全量 960 / 960 份 .dzn ＋ 15/15 .dat）：全排入 1.0000、全前驅邊 $\\mathrm{start}(v) \\ge \\mathrm{end}(u)$ 1.0000、零重疊 1.0000、雙次位元一致 1.0000；j30 P50 547.0 ms／j60 P50 2,280.0 ms（$\\mathrm{capacity} = 1$）。",
    "SCHEDBench（全集 1,132 筆 6 家族；100% 全量求解 400 / 400 筆 RCPSP-SM）：句型解析 1.0000、總全排入率 0.9625（385/400；$n > 30$ 採 $\\min(2.40,\\; 0.015n)$ 使 j60/j90/j120 各 100/100）、雙次決定性 1.0000、Canonical Relabel 不變性 0.9800（392/400）。",
    "真實非中資 LLM 端到端實測（Mistral Small 4 119B MoE，HTTP 429 = 0）：NATURAL PLAN（$n = 60$）硬約束可行率 83.33%（50/60）、Exact Match 73.33%（44/60），顯著優於純模型直排之 48.33%／33.33%（+35.0%／+40.0%）；端到端全流程亦完成 VLM 海報解析（287 ms，conf = 0.98）觸發缺結束時間反問閘門、Open-Meteo／OSRM 實景驗證；Whisper-1 完成端點預檢，Step 3 語音轉寫因上游 429 限流未產出逐字稿並如實留存紀錄。",
    "競賽與產學：報名 2026 全國 AI 專題創意競賽（審查中）；協助歐德卡科技有限公司申請產學合作相關計畫。",
]


# ---------------------------------------------------------------------------
# docx 低階工具
# ---------------------------------------------------------------------------
def set_snap_to_grid(p: Paragraph, val: str = "0") -> None:
    pPr = p._p.get_or_add_pPr()
    stg = pPr.find(qn("w:snapToGrid"))
    if stg is None:
        stg = OxmlElement("w:snapToGrid")
        # 插入於 spacing / ind / jc / rPr 之前以符合 OOXML pPr 順序
        inserted = False
        for anchor_tag in ("w:spacing", "w:ind", "w:contextualSpacing", "w:mirrorIndents",
                           "w:suppressOverlap", "w:jc", "w:textDirection", "w:textAlignment",
                           "w:textboxTightWrap", "w:outlineLvl", "w:rPr"):
            anchor = pPr.find(qn(anchor_tag))
            if anchor is not None:
                pPr.insert(pPr.index(anchor), stg)
                inserted = True
                break
        if not inserted:
            pPr.append(stg)
    stg.set(qn("w:val"), val)


def set_run_font(run, size: float | None = None, bold: bool | None = None,
                 color: RGBColor | None = None, italic: bool | None = None) -> None:
    run.font.name = FONT_LATIN
    rpr = run._r.get_or_add_rPr()
    rfonts = rpr.find(qn("w:rFonts"))
    if rfonts is None:
        rfonts = OxmlElement("w:rFonts")
        rpr.insert(0, rfonts)
    for attr in ("w:ascii", "w:hAnsi", "w:cs"):
        rfonts.set(qn(attr), FONT_LATIN)
    rfonts.set(qn("w:eastAsia"), FONT_CJK)
    for attr in ("w:asciiTheme", "w:hAnsiTheme", "w:eastAsiaTheme", "w:cstheme"):
        if rfonts.get(qn(attr)) is not None:
            del rfonts.attrib[qn(attr)]
    if size is not None:
        run.font.size = Pt(size)
    if bold is not None:
        run.font.bold = bold
    if italic is not None:
        run.font.italic = italic
    if color is not None:
        run.font.color.rgb = color


def fmt_para(p: Paragraph, align=None, first_indent: float | None = None,
             space_before: float = 0, space_after: float = 4, line: float = LINE_SPACING,
             left_indent: float | None = None, keep_next: bool = False,
             keep_together: bool = False, snap_to_grid: bool | None = None) -> None:
    pf = p.paragraph_format
    pf.line_spacing_rule = WD_LINE_SPACING.MULTIPLE
    pf.line_spacing = line
    pf.space_before = Pt(space_before)
    pf.space_after = Pt(space_after)
    if align is not None:
        p.alignment = align
    if first_indent is not None:
        pf.first_line_indent = Pt(first_indent)
    if left_indent is not None:
        pf.left_indent = Pt(left_indent)
    if keep_next:
        pf.keep_with_next = True
    if keep_together:
        pf.keep_together = True
    if snap_to_grid is not None:
        set_snap_to_grid(p, "1" if snap_to_grid else "0")


def add_text(p: Paragraph, text: str, size: float = BODY_PT, bold: bool = False,
             color: RGBColor | None = None) -> None:
    """寫入文字；支援 **粗體** 與 $LaTeX$ 行內算式（原生 Word OMML ＋ 符號安全字型路由）。"""
    tokens = re.split(r"(\*\*[^*\n]+\*\*|\$[^$\n]+\$)", text)
    for tok in tokens:
        if not tok:
            continue
        if tok.startswith("**") and tok.endswith("**"):
            inner = tok[2:-2]
            for sub in re.split(r"(\$[^$\n]+\$)", inner):
                if not sub:
                    continue
                if sub.startswith("$") and sub.endswith("$") and len(sub) >= 3:
                    p._p.append(latex_to_omml_element(sub[1:-1], display=False, size_pt=size))
                else:
                    add_symbol_safe_runs(
                        p, sub, size=size, bold=True, color=color,
                        latin_font=FONT_LATIN, cjk_font=FONT_CJK,
                    )
        elif tok.startswith("$") and tok.endswith("$") and len(tok) >= 3:
            p._p.append(latex_to_omml_element(tok[1:-1], display=False, size_pt=size))
        else:
            add_symbol_safe_runs(
                p, tok, size=size, bold=bold, color=color,
                latin_font=FONT_LATIN, cjk_font=FONT_CJK,
            )


def shade(tc_el, fill: str) -> None:
    tcPr = tc_el.get_or_add_tcPr()
    shd = tcPr.find(qn("w:shd"))
    if shd is None:
        shd = OxmlElement("w:shd")
        tcPr.append(shd)
    shd.set(qn("w:val"), "clear")
    shd.set(qn("w:color"), "auto")
    shd.set(qn("w:fill"), fill)


def set_table_borders(tbl: Table, color: str = BORDER_COLOR, sz: int = 4) -> None:
    tblPr = tbl._tbl.tblPr
    borders = tblPr.find(qn("w:tblBorders"))
    if borders is None:
        borders = OxmlElement("w:tblBorders")
        tblPr.append(borders)
    for edge in ("top", "left", "bottom", "right", "insideH", "insideV"):
        el = borders.find(qn(f"w:{edge}"))
        if el is None:
            el = OxmlElement(f"w:{edge}")
            borders.append(el)
        el.set(qn("w:val"), "single")
        el.set(qn("w:sz"), str(sz))
        el.set(qn("w:space"), "0")
        el.set(qn("w:color"), color)


def set_table_cell_margins(tbl: Table, *, top: int = 70, bottom: int = 70,
                           left: int = 108, right: int = 108) -> None:
    tblPr = tbl._tbl.tblPr
    mar = tblPr.find(qn("w:tblCellMar"))
    if mar is None:
        mar = OxmlElement("w:tblCellMar")
        look = tblPr.find(qn("w:tblLook"))
        if look is not None:
            tblPr.insert(tblPr.index(look), mar)
        else:
            tblPr.append(mar)
    else:
        for child in list(mar):
            mar.remove(child)
    for side, val in (("top", top), ("left", left), ("bottom", bottom), ("right", right)):
        el = OxmlElement(f"w:{side}")
        el.set(qn("w:w"), str(val))
        el.set(qn("w:type"), "dxa")
        mar.append(el)


def strip_cell_margins(tbl: Table) -> None:
    """移除個別儲存格的 w:tcMar 覆寫，讓全表 w:tblCellMar 統一生效。"""
    for row in tbl.rows:
        for tc in row._tr.tc_lst:
            tcPr = tc.tcPr
            if tcPr is None:
                continue
            tcMar = tcPr.find(qn("w:tcMar"))
            if tcMar is not None:
                tcPr.remove(tcMar)


def set_cell_width(cell: _Cell, inches: float) -> None:
    cell.width = Inches(inches)


def set_row_cant_split(row) -> None:
    trPr = row._tr.get_or_add_trPr()
    if trPr.find(qn("w:cantSplit")) is None:
        trPr.append(OxmlElement("w:cantSplit"))


def mark_header_row(row) -> None:
    trPr = row._tr.get_or_add_trPr()
    if trPr.find(qn("w:tblHeader")) is None:
        th = OxmlElement("w:tblHeader")
        th.set(qn("w:val"), "true")
        trPr.append(th)
    set_row_cant_split(row)


def clear_cell(cell: _Cell, *, reset_style_id: str | None = None) -> Paragraph:
    """清空儲存格並移除誤繼承之自動編號（w:numPr），回傳首段。"""
    tc = cell._tc
    ps = tc.findall(qn("w:p"))
    for extra in ps[1:]:
        tc.remove(extra)
    for child in list(tc):
        if child.tag == qn("w:tbl"):
            tc.remove(child)
    first = ps[0]
    for child in list(first):
        if child.tag != qn("w:pPr"):
            first.remove(child)
    pPr = first.find(qn("w:pPr"))
    if pPr is not None:
        numPr = pPr.find(qn("w:numPr"))
        if numPr is not None:
            pPr.remove(numPr)
        if reset_style_id is not None:
            ps_el = pPr.find(qn("w:pStyle"))
            if ps_el is None:
                ps_el = OxmlElement("w:pStyle")
                pPr.insert(0, ps_el)
            ps_el.set(qn("w:val"), reset_style_id)
            ind = pPr.find(qn("w:ind"))
            if ind is not None:
                pPr.remove(ind)
    return Paragraph(first, cell)


def new_para_in_cell(cell: _Cell, template_p: Paragraph | None = None) -> Paragraph:
    p_el = OxmlElement("w:p")
    if template_p is not None and template_p._p.pPr is not None:
        pPr_copy = copy.deepcopy(template_p._p.pPr)
        for tag in ("w:numPr", "w:keepNext", "w:keepLines"):
            old = pPr_copy.find(qn(tag))
            if old is not None:
                pPr_copy.remove(old)
        p_el.append(pPr_copy)
    cell._tc.append(p_el)
    return Paragraph(p_el, cell)


def relax_row_height(row_el, *, remove_height: bool = False) -> None:
    """避免固定列高（exact）裁切圖片或長文字；可視需要移除範本預設列高。"""
    trPr = row_el.find(qn("w:trPr"))
    if trPr is None:
        return
    h = trPr.find(qn("w:trHeight"))
    if h is not None:
        if remove_height:
            trPr.remove(h)
        elif h.get(qn("w:hRule")) == "exact":
            h.set(qn("w:hRule"), "atLeast")


def enable_update_fields(doc) -> None:
    settings = doc.settings.element
    uf = settings.find(qn("w:updateFields"))
    if uf is None:
        uf = OxmlElement("w:updateFields")
        settings.append(uf)
    uf.set(qn("w:val"), "true")


def fig_ok(key: str) -> bool:
    path = FIGS[key]
    return path.exists() and path.stat().st_size > 0


# ---------------------------------------------------------------------------
# Body 區塊渲染（全國賽）
# ---------------------------------------------------------------------------
class BodyWriter:
    """將 Block 依序插入於某錨點元素之後。"""

    def __init__(self, doc, anchor_el, draft: bool, bm_counter: list[int] | None = None):
        self.doc = doc
        self.cursor = anchor_el
        self.draft = draft
        self.fig_count = 0
        self.table_count = 0
        self.bm_counter = bm_counter if bm_counter is not None else [10]
        self.h2_entries: list[tuple[str, str]] = []

    def _place(self, el) -> None:
        self.cursor.addnext(el)
        self.cursor = el

    def para(self) -> Paragraph:
        p = self.doc.add_paragraph()
        p.style = self.doc.styles["Normal"]
        self._place(p._p)
        return p

    def write(self, blocks: list[Block]) -> None:
        for b in blocks:
            getattr(self, f"w_{b.kind}")(b)

    def w_h2(self, b: Block) -> None:
        p = self.doc.add_paragraph(style=self.doc.styles["Heading 2"])
        self._place(p._p)
        fmt_para(p, left_indent=0, first_indent=0, space_before=8, space_after=4,
                 keep_next=True, keep_together=True)
        # 確保直屬 XML w:ind 明確覆寫任何範本樣式縮排
        pPr = p._p.get_or_add_pPr()
        ind = pPr.find(qn("w:ind"))
        if ind is None:
            ind = OxmlElement("w:ind")
            pPr.append(ind)
        ind.set(qn("w:left"), "0")
        ind.set(qn("w:firstLine"), "0")
        if "hanging" in ind.attrib or qn("w:hanging") in ind.attrib:
            ind.attrib.pop(qn("w:hanging"), None)
        add_text(p, b.text, size=13, bold=True, color=RGBColor(0x1F, 0x38, 0x64))
        bm_id = self.bm_counter[0]
        self.bm_counter[0] += 1
        bm_name = f"_TocTA_{bm_id:03d}"
        attach_bookmark(p, bm_id, bm_name)
        self.h2_entries.append((b.text, bm_name))

    def w_h3(self, b: Block) -> None:
        p = self.para()
        fmt_para(p, space_before=6, space_after=3, keep_next=True, keep_together=True)
        add_text(p, b.text, size=12, bold=True)

    def w_p(self, b: Block) -> None:
        p = self.para()
        fmt_para(p, align=WD_ALIGN_PARAGRAPH.JUSTIFY, first_indent=24)
        add_text(p, b.text)

    def w_note(self, b: Block) -> None:
        p = self.para()
        fmt_para(p, align=WD_ALIGN_PARAGRAPH.LEFT)
        add_text(p, b.text, size=10, color=RGBColor(0x59, 0x59, 0x59))

    def _list(self, items: list[str], numbered: bool) -> None:
        for i, item in enumerate(items, 1):
            p = self.para()
            fmt_para(p, align=WD_ALIGN_PARAGRAPH.JUSTIFY, left_indent=24, first_indent=-18, space_after=2)
            add_text(p, (f"{i}. " if numbered else "• ") + item)

    def w_bullets(self, b: Block) -> None:
        self._list(b.items, numbered=False)

    def w_numbered(self, b: Block) -> None:
        if b.items is PAPER_REFS:
            for i, item in enumerate(b.items, 1):
                p = self.para()
                fmt_para(p, align=WD_ALIGN_PARAGRAPH.LEFT, left_indent=28, first_indent=-28,
                         space_after=2, keep_together=True)
                add_text(p, f"[{i}] {item}", size=11)
            return
        self._list(b.items, numbered=True)

    def w_table(self, b: Block) -> None:
        self.table_count += 1
        if b.caption:
            cap = self.para()
            fmt_para(cap, align=WD_ALIGN_PARAGRAPH.CENTER, space_before=6, space_after=3,
                     keep_next=True, keep_together=True)
            add_text(cap, b.caption, size=11, bold=True)
        tbl = self.doc.add_table(rows=len(b.rows) + 1, cols=len(b.headers))
        self._place(tbl._tbl)
        build_table(tbl, b.headers, b.rows, b.widths)
        spacer = self.para()
        fmt_para(spacer, space_after=2, line=1.0)

    def w_fig(self, b: Block) -> None:
        self.fig_count += 1
        p = self.para()
        fmt_para(p, align=WD_ALIGN_PARAGRAPH.CENTER, space_before=6, space_after=2, line=1.0,
                 keep_next=True, keep_together=True)
        if fig_ok(b.fig):
            p.add_run().add_picture(str(FIGS[b.fig]), width=Inches(6.0))
        else:
            if not self.draft:
                raise FileNotFoundError(f"缺少圖檔：{FIGS[b.fig]}")
            add_text(p, f"[圖檔待產生：{FIGS[b.fig].name}]", color=RGBColor(0xC0, 0, 0))
        cap = self.para()
        fmt_para(cap, align=WD_ALIGN_PARAGRAPH.CENTER, space_after=8, keep_together=True)
        add_text(cap, b.caption, size=10.5, bold=True)


def build_table(tbl: Table, headers: list[str], rows: list[list[str]], widths: list[float]) -> None:
    tbl.alignment = WD_TABLE_ALIGNMENT.CENTER
    tbl.autofit = False
    tblPr = tbl._tbl.tblPr
    layout = tblPr.find(qn("w:tblLayout"))
    if layout is None:
        layout = OxmlElement("w:tblLayout")
        tblPr.append(layout)
    layout.set(qn("w:type"), "fixed")
    set_table_borders(tbl)
    set_table_cell_margins(tbl, top=70, bottom=70, left=108, right=108)
    # 欄寬
    grid = tbl._tbl.tblGrid
    for gc, w in zip(grid.findall(qn("w:gridCol")), widths):
        gc.set(qn("w:w"), str(int(w * 1440)))
    all_rows = [headers] + rows
    for ri, data in enumerate(all_rows):
        row = tbl.rows[ri]
        if ri == 0:
            mark_header_row(row)
        else:
            set_row_cant_split(row)
        for ci, text in enumerate(data):
            cell = row.cells[ci]
            set_cell_width(cell, widths[ci])
            is_header = ri == 0
            lines = text.split("\n")
            first_p = clear_cell(cell)
            cell_align = WD_ALIGN_PARAGRAPH.CENTER if (is_header or (len(lines) == 1 and len(text) <= 6)) else WD_ALIGN_PARAGRAPH.LEFT
            for li, line_txt in enumerate(lines):
                p = first_p if li == 0 else new_para_in_cell(cell, first_p)
                fmt_para(p, align=cell_align, space_before=0,
                         space_after=(1.5 if li < len(lines) - 1 else 0),
                         line=1.15, keep_together=True, snap_to_grid=False)
                add_text(p, line_txt, size=TABLE_PT, bold=is_header,
                         color=HEADER_FONT if is_header else None)
                if not is_header and ci == 0:
                    for r in p.runs:
                        r.font.bold = True
            if is_header:
                shade(cell._tc, HEADER_FILL)
            elif ri % 2 == 0:
                shade(cell._tc, STRIPE_FILL)


# ---------------------------------------------------------------------------
# Markdown 渲染
# ---------------------------------------------------------------------------
def md_escape_cell(s: str) -> str:
    return s.replace("|", "\\|").replace("\n", "<br>")


def md_table(headers: list[str], rows: list[list[str]]) -> list[str]:
    out = ["| " + " | ".join(md_escape_cell(h) for h in headers) + " |",
           "| " + " | ".join("---" for _ in headers) + " |"]
    for r in rows:
        out.append("| " + " | ".join(md_escape_cell(c) for c in r) + " |")
    return out


def blocks_to_md(blocks: list[Block], level: int = 3) -> list[str]:
    out: list[str] = []
    for b in blocks:
        if b.kind == "h2":
            out += [f"{'#' * level} {b.text}", ""]
        elif b.kind == "h3":
            out += [f"{'#' * (level + 1)} {b.text}", ""]
        elif b.kind in ("p", "note"):
            out += [b.text, ""]
        elif b.kind == "bullets":
            out += [f"- {i}" for i in b.items] + [""]
        elif b.kind == "numbered":
            if b.items is PAPER_REFS:
                out += [f"[{n}] {i}\n" for n, i in enumerate(b.items, 1)]
            else:
                out += [f"{n}. {i}" for n, i in enumerate(b.items, 1)] + [""]
        elif b.kind == "table":
            if b.caption:
                out += [f"**{b.caption}**", ""]
            out += md_table(b.headers, b.rows) + [""]
        elif b.kind == "fig":
            out += [f"![{b.caption}](figures/{FIGS[b.fig].name})", "", f"*{b.caption}*", ""]
    return out


# ---------------------------------------------------------------------------
# 1) 全國賽作品說明書（含書籤與目錄同步）
# ---------------------------------------------------------------------------
AI_TOC_PAGE_MAP: dict[str, int] = {
    "一、 創作動機與目的": 3,
    "（一）創作動機": 3,
    "（二）待解決之痛點": 3,
    "（三）創作目的": 3,
    "二、 前言（相關創新或產品簡介）": 4,
    "（一）作品簡介": 4,
    "（二）核心創新": 5,
    "（三）相關研究定位": 5,
    "三、 作品描述與特色說明，或與同質性作品比較": 6,
    "（一）系統架構與模組": 6,
    "（二）20 個確定性 MCP 工具分類": 7,
    "（三）三大可攜式 Skills 與 timeagent CLI": 8,
    "（四）CP-SAT 排程模型關鍵技術": 8,
    "（五）與同質性作品比較（9 維度）": 9,
    "四、 作品成果": 10,
    "（一）自動化測試": 10,
    "（二）內部 24 情境論文基準（12 Dev＋12 Held-out）": 11,
    "（三）外部公開論文資料集 100% 全量實測": 13,
    "（四）真實非中資 LLM 端到端公開基準與多模態服務實測（零正規式解析）": 14,
    "（五）端到端操作示範": 16,
    "五、 結論與建議": 16,
    "（一）結論": 16,
    "（二）限制與誠實邊界": 17,
    "（三）未來建議": 17,
    "六、 參考文獻": 18,
    "（一）學術參考文獻": 18,
    "（二）生成式 AI 工具、開源套件與公開資料集授權揭露聲明暨非中資聲明專表": 19,
}


def attach_bookmark(p: Paragraph, bm_id: int, bm_name: str) -> None:
    """移除標題上舊的 _Toc/_bookmark 書籤，並建立乾淨具決定性的書籤區間。"""
    p_el = p._p
    for tag in ("w:bookmarkStart", "w:bookmarkEnd"):
        for el in list(p_el.findall(qn(tag))):
            name = el.get(qn("w:name"), "")
            if tag == "w:bookmarkEnd" or name.startswith("_Toc") or name.startswith("_bookmark"):
                p_el.remove(el)
    bm_start = OxmlElement("w:bookmarkStart")
    bm_start.set(qn("w:id"), str(bm_id))
    bm_start.set(qn("w:name"), bm_name)
    pPr = p_el.find(qn("w:pPr"))
    if pPr is not None:
        p_el.insert(p_el.index(pPr) + 1, bm_start)
    else:
        p_el.insert(0, bm_start)
    bm_end = OxmlElement("w:bookmarkEnd")
    bm_end.set(qn("w:id"), str(bm_id))
    p_el.append(bm_end)


def _toc_rpr(size_pt: float, bold: bool) -> OxmlElement:
    half_pt = str(int(round(size_pt * 2)))
    rPr = OxmlElement("w:rPr")
    rf = OxmlElement("w:rFonts")
    rf.set(qn("w:ascii"), FONT_LATIN)
    rf.set(qn("w:eastAsia"), FONT_CJK)
    rf.set(qn("w:hAnsi"), FONT_LATIN)
    rf.set(qn("w:cs"), FONT_LATIN)
    rPr.append(rf)
    if bold:
        rPr.append(OxmlElement("w:b"))
        rPr.append(OxmlElement("w:bCs"))
    col = OxmlElement("w:color")
    col.set(qn("w:val"), "000000")
    rPr.append(col)
    sz = OxmlElement("w:sz")
    sz.set(qn("w:val"), half_pt)
    rPr.append(sz)
    szCs = OxmlElement("w:szCs")
    szCs.set(qn("w:val"), half_pt)
    rPr.append(szCs)
    u = OxmlElement("w:u")
    u.set(qn("w:val"), "none")
    rPr.append(u)
    return rPr


def rebuild_ai_toc(doc, toc_entries: list[tuple[int, str, str]]) -> None:
    """重建第 2 頁目錄 <w:sdtContent>，使每個條目皆有正確超連結與同步頁碼。"""
    sdt = doc.element.body.find(qn("w:sdt"))
    assert sdt is not None, "範本缺少目錄 <w:sdt>"
    sdt_content = sdt.find(qn("w:sdtContent"))
    assert sdt_content is not None
    for child in list(sdt_content):
        sdt_content.remove(child)

    for level, title, bm_name in toc_entries:
        page_num = str(AI_TOC_PAGE_MAP.get(title, 3))
        p_el = OxmlElement("w:p")
        pPr = OxmlElement("w:pPr")
        pStyle = OxmlElement("w:pStyle")
        pStyle.set(qn("w:val"), "10" if level == 1 else "20")
        pPr.append(pStyle)

        tabs = OxmlElement("w:tabs")
        tab = OxmlElement("w:tab")
        tab.set(qn("w:val"), "right")
        tab.set(qn("w:leader"), "dot")
        tab.set(qn("w:pos"), "10200")
        tabs.append(tab)
        pPr.append(tabs)

        stg = OxmlElement("w:snapToGrid")
        stg.set(qn("w:val"), "0")
        pPr.append(stg)

        spacing = OxmlElement("w:spacing")
        spacing.set(qn("w:before"), "60" if level == 1 else "0")
        spacing.set(qn("w:after"), "20" if level == 1 else "12")
        spacing.set(qn("w:line"), "276")
        spacing.set(qn("w:lineRule"), "auto")
        pPr.append(spacing)

        ind = OxmlElement("w:ind")
        ind.set(qn("w:left"), "0" if level == 1 else "420")
        ind.set(qn("w:firstLine"), "0")
        pPr.append(ind)
        p_el.append(pPr)

        hl = OxmlElement("w:hyperlink")
        hl.set(qn("w:anchor"), bm_name)
        hl.set(qn("w:history"), "1")

        size_pt = 12.0 if level == 1 else 10.5
        is_bold = level == 1

        r_title = OxmlElement("w:r")
        r_title.append(_toc_rpr(size_pt, is_bold))
        t_title = OxmlElement("w:t")
        t_title.set("{http://www.w3.org/XML/1998/namespace}space", "preserve")
        t_title.text = title
        r_title.append(t_title)
        hl.append(r_title)

        r_tab = OxmlElement("w:r")
        r_tab.append(_toc_rpr(size_pt, is_bold))
        r_tab.append(OxmlElement("w:tab"))
        hl.append(r_tab)

        # PAGEREF（不帶 \h，避免在 <w:hyperlink> 內形成巢狀超連結造成 Word PDF 匯出偏移）
        for kind_el in ("begin", "instr", "separate", "result", "end"):
            r_fld = OxmlElement("w:r")
            r_fld.append(_toc_rpr(size_pt, is_bold))
            if kind_el in ("begin", "separate", "end"):
                fc = OxmlElement("w:fldChar")
                fc.set(qn("w:fldCharType"), kind_el)
                r_fld.append(fc)
            elif kind_el == "instr":
                it = OxmlElement("w:instrText")
                it.set("{http://www.w3.org/XML/1998/namespace}space", "preserve")
                it.text = f" PAGEREF {bm_name} "
                r_fld.append(it)
            else:
                tv = OxmlElement("w:t")
                tv.text = page_num
                r_fld.append(tv)
            hl.append(r_fld)

        p_el.append(hl)
        sdt_content.append(p_el)


def fill_label_value(cell: _Cell, lines: list[tuple[str, str]], note: str | None = None) -> None:
    """lines: [(粗體標籤, 一般內容)]；保留原第一段 pPr 并停用格線對齊。"""
    first = clear_cell(cell)
    tpl = first
    for i, (label, value) in enumerate(lines):
        p = first if i == 0 else new_para_in_cell(cell, tpl)
        fmt_para(p, space_after=2, line=1.2, snap_to_grid=False)
        if label:
            add_text(p, label, size=12, bold=True)
        if value:
            add_text(p, value, size=12)
    if note:
        p = new_para_in_cell(cell, tpl)
        fmt_para(p, space_after=2, line=1.2, snap_to_grid=False)
        add_text(p, note, size=10, color=RGBColor(0x59, 0x59, 0x59))


def build_ai_report(draft: bool) -> dict[str, Any]:
    abstract_body = ABSTRACT_BODY
    abstract_wc = word_count_cjk_latin(abstract_body)
    assert 265 <= abstract_wc <= 290, f"摘要字數（Word 計詞）{abstract_wc} 不在 265..290"

    doc = Document(str(TPL_AI))
    ensure_math_settings(doc)

    # 清除 Heading 2 樣式繼承之 8.38 cm 左縮排，並確保 Heading 1/2 樣式不分裂
    for sname in ("Heading 1", "Heading 2"):
        st = doc.styles[sname]
        st.paragraph_format.left_indent = Pt(0)
        st.paragraph_format.first_line_indent = Pt(0)
        st.paragraph_format.keep_with_next = True
        st.paragraph_format.keep_together = True

    paras = doc.paragraphs

    # P02：類別勾選
    p02 = paras[2]
    assert "大會專題類" in p02.text, p02.text
    runs = p02.runs
    for r in runs[1:]:
        r._r.getparent().remove(r._r)
    runs[0].text = "■大會專題類  □一般專題類  □企業命題類"
    set_run_font(runs[0], size=14, bold=True)

    # TBL04（範本第 1 張表，4 列）
    t = doc.tables[0]
    assert len(t.rows) == 4
    set_table_cell_margins(t, top=70, bottom=70, left=108, right=108)
    strip_cell_margins(t)
    for row in t.rows:
        set_row_cant_split(row)
    r0, r1, r2, r3 = (row._tr.tc_lst for row in t.rows)
    fill_label_value(_Cell(r0[0], t), [("作品名稱：", PROJECT_FULL)])
    fill_label_value(_Cell(r0[1], t), [("參賽學校：", SCHOOL)])
    fill_label_value(_Cell(r1[0], t), [("組別：", AI_GROUP)], note=AI_GROUP_NOTE or None)
    fill_label_value(_Cell(r1[1], t), [("隊名：", AI_TEAM)])
    fill_label_value(_Cell(r2[0], t), [("指導老師：", ADVISOR), ("任職學校(單位)：", ADVISOR_UNIT)])
    member_lines = [("參賽隊員：", "")] + [
        ("", f"{i}. {m['name']}（{m['dept']}）" + ("　組長／聯絡人" if i == 1 else "")) for i, m in enumerate(AI_MEMBERS, 1)
    ]
    fill_label_value(_Cell(r2[1], t), member_lines)

    abs_cell = _Cell(r3[0], t)
    first = clear_cell(abs_cell)
    fmt_para(first, space_after=3, line=1.2, snap_to_grid=False)
    add_text(first, "摘要：", size=12, bold=True)
    body_p = new_para_in_cell(abs_cell, first)
    fmt_para(body_p, align=WD_ALIGN_PARAGRAPH.JUSTIFY, first_indent=24, space_after=2, line=1.22, snap_to_grid=False)
    add_text(body_p, abstract_body, size=12)
    kw = new_para_in_cell(abs_cell, first)
    fmt_para(kw, space_before=3, space_after=1, line=1.2, snap_to_grid=False)
    add_text(kw, "關鍵詞：", size=11, bold=True)
    add_text(kw, "MCP 插件、CP-SAT 約束求解、零刪除排程、生理節律、專案 WBS", size=11)

    # 確保「目錄」從第 2 頁頂端起始，避免封面頁微幅增高時把目錄或空白推亂
    for p in doc.paragraphs:
        if p.text.strip() == "目錄":
            p.paragraph_format.page_break_before = True
            break

    # 移除空白 Heading 1 佔位段落與結尾空 List Paragraph
    for p in list(doc.paragraphs):
        if p.style.name in ("Heading 1", "List Paragraph") and not p.text.strip():
            p._p.getparent().remove(p._p)

    chapters = ai_chapters()
    headings = {p.text.strip()[:1]: p for p in doc.paragraphs if p.style.name == "Heading 1" and p.text.strip()}
    total_figs = total_tables = 0
    bm_counter = [10]
    toc_entries: list[tuple[int, str, str]] = []
    for key in ["一", "二", "三", "四", "五", "六"]:
        h = headings[key]
        h_title = AI_CHAPTER_TITLES[key]
        # 同步更新「二、 前言（相關創新或產品簡介）」全形括號並鎖定標題不分裂
        if h.text.strip() != h_title:
            for r in list(h.runs)[1:]:
                r._r.getparent().remove(r._r)
            if h.runs:
                h.runs[0].text = h_title
            else:
                h.add_run(h_title)
        for r in h.runs:
            set_run_font(r, size=14, bold=True)
        fmt_para(h, align=WD_ALIGN_PARAGRAPH.LEFT, left_indent=0, first_indent=0,
                 space_before=6, space_after=4, keep_next=True, keep_together=True)
        h_bm_id = bm_counter[0]
        bm_counter[0] += 1
        h_bm_name = f"_TocTA_{h_bm_id:03d}"
        attach_bookmark(h, h_bm_id, h_bm_name)
        toc_entries.append((1, h_title, h_bm_name))

        writer = BodyWriter(doc, h._p, draft, bm_counter=bm_counter)
        writer.write(chapters[key])
        for h2_title, h2_bm in writer.h2_entries:
            toc_entries.append((2, h2_title, h2_bm))
        total_figs += writer.fig_count
        total_tables += writer.table_count

    rebuild_ai_toc(doc, toc_entries)
    enable_update_fields(doc)
    OUT_DIR.mkdir(parents=True, exist_ok=True)
    doc.save(str(OUT_AI_DOCX))

    # Markdown（100% 與 .docx 同步）
    md: list[str] = [
        "# 2026 全國 AI 專題創意競賽【作品說明書】", "",
        "■大會專題類　□一般專題類　□企業命題類", "",
    ]
    md += md_table(["欄位", "內容"], [
        ["作品名稱", PROJECT_FULL],
        ["參賽學校", SCHOOL],
        ["組別", AI_GROUP],
        ["隊名", AI_TEAM],
        ["指導老師", ADVISOR],
        ["任職學校(單位)", ADVISOR_UNIT],
        ["參賽隊員", "<br>".join(f"{i}. {m['name']}（{m['dept']}）" + ("　組長／聯絡人" if i == 1 else "") for i, m in enumerate(AI_MEMBERS, 1))],
    ])
    md += ["", "## 摘要", "", abstract_body, "",
           "**關鍵詞：** MCP 插件、CP-SAT 約束求解、零刪除排程、生理節律、專案 WBS", "", "## 目錄", ""]
    for level, title, _ in toc_entries:
        pno = AI_TOC_PAGE_MAP.get(title, 3)
        indent = "" if level == 1 else "  "
        md.append(f"{indent}- {title}（第 {pno} 頁）")
    md.append("")
    for key, title in AI_CHAPTER_TITLES.items():
        md += [f"## {title}", ""] + blocks_to_md(chapters[key])
    OUT_AI_MD.write_text("\n".join(md).rstrip() + "\n", encoding="utf-8")
    return {"abstract_len": len(abstract_body), "abstract_wc": abstract_wc, "figs": total_figs, "tables": total_tables}


# ---------------------------------------------------------------------------
# 2) 百萬專題成果報告書
# ---------------------------------------------------------------------------
def tbl_signature(t: Table) -> list[list[tuple[int, str | None]]]:
    sig = []
    for row in t.rows:
        r = []
        for tc in row._tr.tc_lst:
            tcPr = tc.tcPr
            gs = tcPr.gridSpan.val if (tcPr is not None and tcPr.gridSpan is not None) else 1
            vm = None
            if tcPr is not None and tcPr.vMerge is not None:
                vm = tcPr.vMerge.val or "continue"
            r.append((gs, vm))
        sig.append(r)
    return sig


def ncue_set_text(t: Table, ri: int, ci: int, lines: list[str] | str, align=None, size: float = 12,
                  bold_first: bool = False, *, reset_style_id: str | None = None,
                  keep_together: bool = False, keep_next_first: bool = False,
                  keep_next_all: bool = False, line_spacing: float = 1.2,
                  space_after: float = 2, bullet_hang: bool = False) -> None:
    tc = t.rows[ri]._tr.tc_lst[ci]
    cell = _Cell(tc, t)
    if isinstance(lines, str):
        lines = [lines]
    first = clear_cell(cell, reset_style_id=reset_style_id)
    for i, line in enumerate(lines):
        p = first if i == 0 else new_para_in_cell(cell, first)
        is_bullet = bullet_hang and line.startswith("• ")
        fmt_para(
            p,
            align=align,
            left_indent=(16 if is_bullet else 0),
            first_indent=(-11 if is_bullet else 0),
            space_after=space_after,
            line=line_spacing,
            keep_next=(keep_next_all or (keep_next_first and i == 0)),
            keep_together=keep_together,
            snap_to_grid=False,
        )
        add_text(p, line, size=size, bold=bold_first and i == 0)


def ncue_write_blocks(cell: _Cell, sections: list[tuple[str, list[Block]]], size: float = 11.5,
                      *, normal_style_id: str = "a") -> None:
    first = clear_cell(cell, reset_style_id=normal_style_id)
    used_first = False
    for title, blocks in sections:
        p = first if not used_first else new_para_in_cell(cell, first)
        used_first = True
        fmt_para(p, align=WD_ALIGN_PARAGRAPH.LEFT, left_indent=0, first_indent=0,
                 space_before=4, space_after=3, line=1.2,
                 keep_next=True, keep_together=True, snap_to_grid=False)
        add_text(p, title, size=size + 0.5, bold=True, color=RGBColor(0x1F, 0x38, 0x64))
        for b in blocks:
            q = new_para_in_cell(cell, first)
            fmt_para(q, align=WD_ALIGN_PARAGRAPH.JUSTIFY, left_indent=0, first_indent=size * 2,
                     space_after=3, line=1.22, keep_together=True, snap_to_grid=False)
            add_text(q, b.text, size=size)


def ncue_put_full_figure_row(t: Table, ri: int, key: str, caption: str, draft: bool,
                             *, normal_style_id: str = "a") -> None:
    """將原雙欄圖表列轉換為單欄全寬（gridSpan=8）並將 5.9 in 圖表與置中圖說置於同一儲存格。"""
    tr = t.rows[ri]._tr
    for extra_tc in list(tr.tc_lst[1:]):
        tr.remove(extra_tc)
    tc = tr.tc_lst[0]
    tcPr = tc.get_or_add_tcPr()
    tcW = tcPr.find(qn("w:tcW"))
    if tcW is None:
        tcW = OxmlElement("w:tcW")
        tcPr.insert(0, tcW)
    tcW.set(qn("w:w"), "10343")
    tcW.set(qn("w:type"), "dxa")
    gs = tcPr.find(qn("w:gridSpan"))
    if gs is None:
        gs = OxmlElement("w:gridSpan")
        tcPr.append(gs)
    gs.set(qn("w:val"), "8")

    relax_row_height(tr, remove_height=True)
    set_row_cant_split(t.rows[ri])

    cell = _Cell(tc, t)
    p_img = clear_cell(cell, reset_style_id=normal_style_id)
    fmt_para(p_img, align=WD_ALIGN_PARAGRAPH.CENTER, space_before=4, space_after=3,
             line=1.0, keep_next=True, keep_together=True, snap_to_grid=False)
    if fig_ok(key):
        p_img.add_run().add_picture(str(FIGS[key]), width=Inches(5.9))
    else:
        if not draft:
            raise FileNotFoundError(f"缺少圖檔：{FIGS[key]}")
        add_text(p_img, f"[圖檔待產生：{FIGS[key].name}]", color=RGBColor(0xC0, 0, 0))

    p_cap = new_para_in_cell(cell, p_img)
    fmt_para(p_cap, align=WD_ALIGN_PARAGRAPH.CENTER, space_before=0, space_after=4,
             line=1.15, keep_together=True, snap_to_grid=False)
    add_text(p_cap, caption, size=10, bold=True)


def build_ncue_report(draft: bool) -> dict[str, Any]:
    doc = Document(str(TPL_NCUE))
    ensure_math_settings(doc)
    normal_style_id = doc.styles["Normal"].style_id
    t = doc.tables[0]
    assert len(t.rows) == 27, len(t.rows)

    # 刪除第 4–5 列空白專題成員（原 R11–R12），保持 R8–R10 專題成員 vMerge 完整
    t._tbl.remove(t.rows[12]._tr)
    t._tbl.remove(t.rows[11]._tr)
    assert len(t.rows) == 25, len(t.rows)

    # 統一表格內距（top=60, bottom=60, left=108, right=108 dxa）並移除 10 dxa 壓縮覆寫
    set_table_cell_margins(t, top=60, bottom=60, left=108, right=108)
    strip_cell_margins(t)

    # 全表所有儲存格段落預設停用 docGrid 強制行距放大
    for row in t.rows:
        for tc in row._tr.tc_lst:
            for p_el in tc.findall(qn("w:p")):
                set_snap_to_grid(Paragraph(p_el, _Cell(tc, t)), "0")

    C = WD_ALIGN_PARAGRAPH.CENTER
    L = WD_ALIGN_PARAGRAPH.LEFT
    ncue_set_text(t, 1, 1, "■產學合作類  □跨域整合類  □競賽類 □主題式專題類 □大專學生研究計畫", align=L, reset_style_id=normal_style_id)
    ncue_set_text(t, 2, 1, COURSE, align=L, reset_style_id=normal_style_id)
    ncue_set_text(t, 4, 1, PROJECT_FULL, align=L, bold_first=True, reset_style_id=normal_style_id)
    ncue_set_text(t, 6, 1, ADVISOR, align=C, reset_style_id=normal_style_id)
    ncue_set_text(t, 6, 2, ADVISOR_UNIT, align=C, reset_style_id=normal_style_id)
    ncue_set_text(t, 6, 3, ADVISOR_PHONE, align=C, reset_style_id=normal_style_id)
    for i, m in enumerate(NCUE_MEMBERS):
        ri = 8 + i
        name_lines = [m["name"], "（聯絡人）"] if i == 0 else [m["name"]]
        ncue_set_text(t, ri, 1, name_lines, align=C, size=11, line_spacing=1.1, space_after=0, reset_style_id=normal_style_id)
        ncue_set_text(t, ri, 2, m["dept"], align=C, size=11, reset_style_id=normal_style_id)
        ncue_set_text(t, ri, 3, m["sid"], align=C, size=11, reset_style_id=normal_style_id)
        ncue_set_text(t, ri, 4, m["email"], align=C, size=9, reset_style_id=normal_style_id)
        ncue_set_text(t, ri, 5, "□", align=C, reset_style_id=normal_style_id)  # UCAN 保留由成員人工勾選

    # 原 R14..R18 現為 R12..R16
    ncue_set_text(t, 12, 2, "□國際性 ■全國性 □區域性 □校內　□院系內", align=L, reset_style_id=normal_style_id)
    ncue_set_text(t, 13, 2, COMPETITION_NAME, align=L, reset_style_id=normal_style_id)
    ncue_set_text(t, 14, 2, AWARD_STATUS, align=L, reset_style_id=normal_style_id)
    ncue_set_text(t, 15, 1, [
        "□已與廠商簽訂產學合作計畫，計畫金額＿＿＿＿＿。",
        "■已協助廠商申請產學合作相關計畫（如 SBIR、CITD 等）。",
        NCUE_R17_DETAIL,
    ], align=WD_ALIGN_PARAGRAPH.JUSTIFY, size=11.5, reset_style_id=normal_style_id)
    for row_idx in (15, 16, 24):
        relax_row_height(t.rows[row_idx]._tr, remove_height=True)
    ncue_write_blocks(_Cell(t.rows[16]._tr.tc_lst[1], t), NCUE_R18_SECTIONS, normal_style_id=normal_style_id)

    # 原 R19..R25 現為 R17..R23（R17: 三、專題成果展示，R18: 開放自訂格式說明，R19: 網址，R20..R23: 單欄全寬圖＋圖說）
    for hdr_ri in (17, 18):
        for tc in t.rows[hdr_ri]._tr.tc_lst:
            for p_el in tc.findall(qn("w:p")):
                Paragraph(p_el, _Cell(tc, t)).paragraph_format.keep_with_next = True
    ncue_set_text(t, 19, 0, DEMO_URL_LINE, align=L, reset_style_id=normal_style_id, keep_next_all=True)

    for ri, key in zip((20, 21, 22, 23), ("fig1", "fig2", "fig3", "fig4")):
        ncue_put_full_figure_row(t, ri, key, FIG_SHORT_CAPTIONS[key], draft, normal_style_id=normal_style_id)

    # 原 R26 現為 R24（量化指標暨系統交付總覽）
    ncue_set_text(
        t, 24, 0, [NCUE_R26_TITLE] + [f"• {x}" for x in NCUE_R26_ITEMS],
        align=WD_ALIGN_PARAGRAPH.LEFT, size=11, bold_first=True,
        reset_style_id=normal_style_id, keep_together=True, keep_next_first=True,
        line_spacing=1.18, space_after=2, bullet_hang=True,
    )

    # 設定 w:cantSplit 於 R0..R15（原 R0..R17）與 R17..R23（原 R19..R25）
    for ri in list(range(0, 16)) + list(range(17, 24)):
        set_row_cant_split(t.rows[ri])

    # 移除表格後方所有空白段落，避免尾頁溢出或殘留空白段
    body = doc.element.body
    tbl_idx = list(body).index(t._tbl)
    for el in list(body)[tbl_idx + 1:]:
        if el.tag == qn("w:p") and not "".join(el.itertext()).strip():
            body.remove(el)

    OUT_DIR.mkdir(parents=True, exist_ok=True)
    doc.save(str(OUT_NCUE_DOCX))

    # Markdown（100% 與 .docx 同步）
    md: list[str] = ["# 國立彰化師範大學115年百萬專題探索成果報告書", "", "## 一、專題基本資料", ""]
    md += md_table(["欄位", "內容"], [
        ["申請類別", "■產學合作類　□跨域整合類　□競賽類　□主題式專題類　□大專學生研究計畫"],
        ["課程名稱", COURSE],
        ["類別（非主題式專題免填）", "□專業領域精進　□跨領域學習　□在地文化探索　□服務學習　□其他：＿＿＿＿＿＿"],
        ["專題題目", PROJECT_FULL],
    ])
    md += ["", "**指導老師**", ""]
    md += md_table(["教師姓名", "服務單位", "聯絡電話"], [[ADVISOR, ADVISOR_UNIT, ADVISOR_PHONE]])
    md += ["", "**專題成員**", ""]
    md += md_table(["學生姓名", "系級", "學號", "E-mail", "已填寫 UCAN 職能診斷"],
                   [[(m["name"] + "<br>（聯絡人）") if i == 0 else m["name"], m["dept"], m["sid"], m["email"], "□"] for i, m in enumerate(NCUE_MEMBERS)])
    md += ["", "## 二、專題成果說明", "", "### 參加競賽情形", ""]
    md += md_table(["項目", "內容"], [
        ["競賽性質", "□國際性　■全國性　□區域性　□校內　□院系內"],
        ["競賽名稱", COMPETITION_NAME],
        ["競賽獲獎", AWARD_STATUS],
    ])
    md += ["", "### 產學合作情形", "", "- □已與廠商簽訂產學合作計畫，計畫金額＿＿＿＿＿。",
           "- ■已協助廠商申請產學合作相關計畫（如 SBIR、CITD 等）。", "", NCUE_R17_DETAIL, "",
           "### 自評與建議（成果說明／專題融入 AI 使用情形說明）", ""]
    for title, blocks in NCUE_R18_SECTIONS:
        md += [f"**{title}**", ""] + [b.text + "\n" for b in blocks]
    md += ["## 三、專題成果展示", "", "(本項目開放自訂格式)，主題式專題類請提供公開展示照片或網址或其他佐證成果", "", DEMO_URL_LINE, ""]
    for key in ("fig1", "fig2", "fig3", "fig4"):
        md += [f"![{FIG_SHORT_CAPTIONS[key]}](figures/{FIGS[key].name})", "", f"*{FIG_SHORT_CAPTIONS[key]}*", ""]
    md += [f"**{NCUE_R26_TITLE}**", ""] + [f"- {x}" for x in NCUE_R26_ITEMS]
    OUT_NCUE_MD.write_text("\n".join(md).rstrip() + "\n", encoding="utf-8")
    return {"rows": len(t.rows)}


# ---------------------------------------------------------------------------
# 自我驗證
# ---------------------------------------------------------------------------
def count_images(docx_path: Path) -> int:
    d = Document(str(docx_path))
    return len(d.element.body.findall(".//" + qn("w:drawing")))


def verify(draft: bool) -> dict[str, Any]:
    ai = Document(str(OUT_AI_DOCX))
    ncue = Document(str(OUT_NCUE_DOCX))
    assert len(ai.tables[0].rows) == 4
    assert "■大會專題類" in ai.paragraphs[2].text

    # 驗證全國賽表格內距、cantSplit、Heading 2 縮排與 TOC 重建
    for ti, tbl in enumerate(ai.tables):
        assert tbl._tbl.tblPr.find(qn("w:tblCellMar")) is not None, f"AI Table {ti} 缺少 tblCellMar"
        for ri, row in enumerate(tbl.rows):
            assert row._tr.trPr is not None and row._tr.trPr.find(qn("w:cantSplit")) is not None, f"AI Table {ti} R{ri} 缺少 cantSplit"
    for p in ai.paragraphs:
        if p.style.name == "Heading 2":
            ind = p._p.pPr.find(qn("w:ind")) if p._p.pPr is not None else None
            assert ind is not None and ind.get(qn("w:left")) == "0", f"H2 縮排未歸零：{p.text}"
            assert p.paragraph_format.keep_with_next and p.paragraph_format.keep_together, f"H2 缺 keep_next/keep_together：{p.text}"
    sdt = ai.element.body.find(qn("w:sdt"))
    assert sdt is not None
    toc_links = sdt.findall(".//" + qn("w:hyperlink"))
    assert len(toc_links) == 27, f"預期 27 筆 TOC（6 H1 + 21 H2），實得 {len(toc_links)}"
    assert "TOC \\o" not in "".join(it.text or "" for it in sdt.findall(".//" + qn("w:instrText")))

    # 驗證百萬專題：25 列結構、vMerge、全寬圖列、無 numPr、無 10 dxa 覆寫、無尾端空段
    t_ncue = ncue.tables[0]
    assert len(t_ncue.rows) == 25, f"百萬專題預期 25 列，實得 {len(t_ncue.rows)}"
    ncue_sig = tbl_signature(t_ncue)
    assert ncue_sig[7][0] == (1, "restart")
    for r_idx in (8, 9, 10):
        assert ncue_sig[r_idx][0] == (1, "continue")
    assert ncue_sig[11][0] == (8, None)
    for r_idx in (20, 21, 22, 23):
        assert ncue_sig[r_idx] == [(8, None)], f"R{r_idx} 非單欄全寬：{ncue_sig[r_idx]}"
        assert t_ncue.rows[r_idx]._tr.trPr.find(qn("w:cantSplit")) is not None
    assert t_ncue._tbl.tblPr.find(qn("w:tblCellMar")) is not None
    assert not t_ncue.rows[16]._tr.tc_lst[1].findall(".//" + qn("w:numPr")), "R16 仍殘留自動編號 w:numPr"
    assert not any(
        el.get(qn("w:w")) == "10"
        for el in t_ncue._tbl.findall(".//" + qn("w:tcMar") + "/*")
    ), "百萬專題仍殘留 10 dxa 邊距"
    body_children = [el for el in ncue.element.body if el.tag != qn("w:sectPr")]
    assert body_children[-1] is t_ncue._tbl, "百萬專題表後仍殘留空白段落"

    if not draft:
        assert count_images(OUT_AI_DOCX) >= 4, "全國賽說明書圖片數不足"
        assert count_images(OUT_NCUE_DOCX) >= 4, "百萬專題成果報告圖片數不足"
    for path in (OUT_AI_MD, OUT_NCUE_MD):
        txt = path.read_text(encoding="utf-8")
        assert txt.strip()
        assert "\u2715" not in txt, f"{path.name} 含未統一符號 U+2715"
        assert not re.search(r"^\d+\.\s+\[\d+\]", txt, flags=re.M), f"{path.name} 參考文獻含雙重編號"
        low = txt.lower()
        hits = [term for term in FORBIDDEN_TERMS if term in low]
        assert not hits, f"{path.name} 誤含禁用關鍵字：{hits}"
    ai_math = audit_docx_fonts_and_math(OUT_AI_DOCX, require_omath=True, forbidden_terms=FORBIDDEN_TERMS)
    ncue_math = audit_docx_fonts_and_math(OUT_NCUE_DOCX, require_omath=True, forbidden_terms=FORBIDDEN_TERMS)
    return {"ai_math": ai_math, "ncue_math": ncue_math}


def main() -> int:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--draft", action="store_true", help="允許圖檔缺漏（以佔位符替代）")
    args = ap.parse_args()

    missing = [str(p) for k, p in FIGS.items() if not fig_ok(k)]
    if missing and not args.draft:
        print("缺少圖檔，請先產生或改用 --draft：\n  " + "\n  ".join(missing), file=sys.stderr)
        return 2

    ai_info = build_ai_report(args.draft)
    ncue_info = build_ncue_report(args.draft)
    audit = verify(args.draft)
    print(f"[OK] {OUT_AI_DOCX.relative_to(REPO)}（摘要 Word 計詞 {ai_info['abstract_wc']} 字 / {ai_info['abstract_len']} 字元、圖 {ai_info['figs']} 張、表 {ai_info['tables']} 張；"
          f"嵌入圖片 {count_images(OUT_AI_DOCX)}；omath={audit['ai_math']['omath']} missing_glyphs={audit['ai_math']['missing_glyphs']}）")
    print(f"[OK] {OUT_AI_MD.relative_to(REPO)}")
    print(f"[OK] {OUT_NCUE_DOCX.relative_to(REPO)}（TBL01 {ncue_info['rows']} 列合併結構完整；嵌入圖片 {count_images(OUT_NCUE_DOCX)}；"
          f"omath={audit['ncue_math']['omath']} missing_glyphs={audit['ncue_math']['missing_glyphs']}）")
    print(f"[OK] {OUT_NCUE_MD.relative_to(REPO)}")
    print("[OK] Compliance & Math Font Audit passed (0 forbidden terms, 0 missing glyphs)")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
