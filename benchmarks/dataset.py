"""24 paper-grounded TimeAgent benchmark scenarios (12 Dev + 12 Held-out Generalization).

Academic Axes Covered (6 families x 2 Dev + 2 Held-out = 24):
1. Constraint Ramp & Order Invariance (R-ConstraintBench 4-level ramp + SCHEDBench pairs)
2. Odd-Minute Real-World .ics Gaps + Spatiotemporal Context (NATURAL PLAN, ICRA 2026, Uncertainty-Aware)
3. Chronotype Full-Span Energy & Multi-Hour Fit (Horae ACM 2026, 'I Want It That Way' ACM 2024)
4. Multi-Project Contention (W_pos / Total Float) & Tardiness Sensitivity (Vanhoucke RCPSP 2026)
5. 2-Stage Disturbance Re-Solve Stability + DARC Bottleneck Grounding (AIITA 2026, CalBench, DARC 2026)
6. Diamond Gate, Privacy Zero-Leak, Snapshot Roundtrip & 7-Day Scale Stress (Trust-Aware, CalBench, TPS-Bench)
"""
from __future__ import annotations

from dataclasses import dataclass, field
from datetime import datetime, timedelta, tzinfo
from typing import Any, Literal

BENCHMARK_FAMILIES: tuple[str, ...] = (
    "constraint_ramp_order_invariance",
    "odd_minute_ics_spatiotemporal",
    "chronotype_energy_fit",
    "rcpsp_contention_tardiness",
    "disturbance_stability_darc",
    "gate_privacy_snapshot_scale",
)


@dataclass(frozen=True)
class EventSpec:
    logical_id: str
    title: str
    category: str
    day_offset: int
    start_hhmm: str
    end_hhmm: str
    location: str | None = None
    pinned: bool = False
    energy_level: str = "medium"
    via_ics: bool = False


@dataclass(frozen=True)
class ProjectSpec:
    key: str
    name: str
    description: str = ""
    deadline_day_offset: int | None = None
    deadline_hhmm: str | None = None


@dataclass(frozen=True)
class TaskSpec:
    logical_id: str
    project_key: str
    title: str
    estimated_minutes: int
    energy_level: str
    priority: int
    depends_on: str | None = None
    deadline_day_offset: int | None = None
    deadline_hhmm: str | None = None


@dataclass(frozen=True)
class ContextRecordSpec:
    source: str
    payload: dict[str, Any]
    status: str = "ok"
    age_minutes: int = 0


@dataclass(frozen=True)
class CompletedHistorySpec:
    title: str
    estimated_minutes: int
    actual_minutes: int


@dataclass(frozen=True)
class RampLevelSpec:
    level: int
    label: str
    include_fixed_events: bool
    include_deadlines: bool
    include_disjunctive_extras: bool


@dataclass(frozen=True)
class DisturbanceSpec:
    events_to_add: tuple[EventSpec, ...] = ()
    context_updates: tuple[ContextRecordSpec, ...] = ()
    unaffected_day_min: int = 1
    expected_max_personal_disp_min: float = 0.0


@dataclass(frozen=True)
class DiamondVectorSpec:
    name: str
    draft_kwargs: dict[str, Any]
    expect_ready: bool
    confirm_if_ready: bool = False


@dataclass(frozen=True)
class Scenario:
    scenario_id: str
    split: Literal["dev", "heldout"]
    family: str
    paper_refs: tuple[str, ...]
    title: str
    description: str
    anchor_date: str
    now_hhmm: str
    horizon_days: int
    day_start_hour: int = 7
    day_end_hour: int = 23
    chronotype: str = "balanced"
    events: tuple[EventSpec, ...] = ()
    projects: tuple[ProjectSpec, ...] = ()
    tasks: tuple[TaskSpec, ...] = ()
    context_records: tuple[ContextRecordSpec, ...] = ()
    stale_context_checks: tuple[ContextRecordSpec, ...] = ()
    completed_history: tuple[CompletedHistorySpec, ...] = ()
    expected_duration_multiplier: float = 1.0
    permutation_group: str | None = None
    ramp_levels: tuple[RampLevelSpec, ...] = ()
    disturbance: DisturbanceSpec | None = None
    contention_pairs: tuple[tuple[tuple[str, ...], tuple[str, ...]], ...] = ()
    expect_infeasible_tasks: bool = False
    expected_risk_tasks: tuple[str, ...] = ()
    expected_downstream_map: dict[str, tuple[str, ...]] = field(default_factory=dict)
    diamond_vectors: tuple[DiamondVectorSpec, ...] = ()
    sensitive_titles: tuple[str, ...] = ()
    check_snapshot_roundtrip: bool = False
    is_stress_test: bool = False
    expected_max_personal_disp_min: float = 0.0


def anchor_datetime(anchor_date: str, day_offset: int, hhmm: str, tz: tzinfo) -> datetime:
    """Convert scenario anchor_date + day_offset + HH:MM into a tz-aware datetime."""
    base = datetime.fromisoformat(f"{anchor_date}T00:00:00").replace(tzinfo=tz)
    hour, minute = (int(p) for p in hhmm.split(":"))
    return base + timedelta(days=day_offset, hours=hour, minutes=minute)


_RAMP_STAGES: tuple[RampLevelSpec, ...] = (
    RampLevelSpec(1, "L1_precedence_only", False, False, False),
    RampLevelSpec(2, "L2_plus_downtime", True, False, False),
    RampLevelSpec(3, "L3_plus_temporal_windows", True, True, False),
    RampLevelSpec(4, "L4_plus_disjunctive_coupling", True, True, True),
)


# ---------------------------------------------------------------------------
# DEV SPLIT (12 scenarios: dev_01 .. dev_12)
# ---------------------------------------------------------------------------

_DEV_01_EVENTS: tuple[EventSpec, ...] = (
    EventSpec("ev_f1", "系務週會", "固定課表與會議", 0, "09:00", "10:30", location="工學院 201", pinned=True),
    EventSpec("ev_f2", "機房電力檢修", "醫療與重要事項", 0, "13:30", "15:00", location="資訊機房", pinned=True),
    EventSpec("ev_f3", "實驗室組會", "固定課表與會議", 1, "09:30", "11:00", location="資工館 405", pinned=True),
    EventSpec("ev_m1", "領取網路線材", "工作", 0, "09:30", "10:30", location="總務處倉庫", pinned=False),
    EventSpec("ev_m2", "助教諮詢時段", "個人與生活", 0, "17:00", "18:00", location=None, pinned=False),
)

_DEV_01_PROJECTS: tuple[ProjectSpec, ...] = (
    ProjectSpec("proj_mig", "實驗室機房遷移", "伺服器與資料庫跨機櫃搬遷", 1, "20:00"),
)

_DEV_01_TASKS: tuple[TaskSpec, ...] = (
    TaskSpec("t_m1", "proj_mig", "盤點設備與線路", 45, "medium", 5, None, 0, "11:30"),
    TaskSpec("t_m2", "proj_mig", "核心資料庫冷備份", 60, "high", 5, "t_m1", 0, "15:30"),
    TaskSpec("t_m3", "proj_mig", "切換新版閘道器", 90, "high", 4, "t_m2", 0, "21:00"),
    TaskSpec("t_m4", "proj_mig", "端對端健康驗證", 45, "low", 4, "t_m3", 1, "12:00"),
    TaskSpec("t_m5", "proj_mig", "補齊操作手冊", 60, "low", 3, None, 1, "18:00"),
)

_HO_01_EVENTS: tuple[EventSpec, ...] = (
    EventSpec("hev_f1", "IRB 倫理審查會議", "固定課表與會議", 0, "09:30", "11:00", location="行政大樓 3F", pinned=True),
    EventSpec("hev_f2", "臨床藥局盤點", "醫療與重要事項", 0, "14:00", "15:30", location="醫學大樓 B1", pinned=True),
    EventSpec("hev_f3", "主任教學查房", "固定課表與會議", 1, "09:00", "11:00", location="病房 7A", pinned=True),
    EventSpec("hev_m1", "院外檢體送檢", "工作", 0, "10:00", "11:00", location="檢驗中心", pinned=False),
    EventSpec("hev_m2", "統計顧問對談", "個人與生活", 0, "19:00", "20:00", location=None, pinned=False),
)

_HO_01_PROJECTS: tuple[ProjectSpec, ...] = (
    ProjectSpec("proj_trial", "臨床試驗稽核專案", "試驗病例抽樣與冷鏈法規稽核", 1, "21:00"),
)

_HO_01_TASKS: tuple[TaskSpec, ...] = (
    TaskSpec("ht_c1", "proj_trial", "彙整受試者清單", 45, "high", 5, None, 0, "11:30"),
    TaskSpec("ht_c2", "proj_trial", "隨機抽樣病歷複核", 60, "high", 4, "ht_c1", 0, "18:00"),
    TaskSpec("ht_c3", "proj_trial", "冷鏈溫度紀錄比對", 60, "medium", 4, "ht_c1", 0, "18:00"),
    TaskSpec("ht_c4", "proj_trial", "異常偏差報告定稿", 45, "low", 4, "ht_c2", 1, "15:00"),
    TaskSpec("ht_c5", "proj_trial", "稽核歸檔封存", 45, "low", 3, "ht_c3", 1, "20:00"),
)


def _build_dev_stress_scenario() -> Scenario:
    """Dev 7-day high-density stress scenario (28 events + 14 DAG tasks across 3 projects)."""
    events: list[EventSpec] = []
    for d in range(7):
        events.append(
            EventSpec(
                f"s_cls_{d}_am",
                f"Day{d+1} 專業課程",
                "固定課表與會議",
                d,
                "09:10",
                "11:00",
                location=f"教學大樓 {100 + d}",
                pinned=True,
                via_ics=(d % 2 == 0),
            )
        )
        events.append(
            EventSpec(
                f"s_cls_{d}_pm",
                f"Day{d+1} 實驗導讀",
                "固定課表與會議",
                d,
                "14:00",
                "15:30",
                location="研討室 B",
                pinned=True,
            )
        )
        events.append(
            EventSpec(
                f"s_work_{d}",
                f"Day{d+1} 系統維運巡檢",
                "工作",
                d,
                "16:00" if d % 2 == 0 else "11:30",
                "16:45" if d % 2 == 0 else "12:15",
                location="校區機房" if d % 3 == 0 else None,
                pinned=False,
            )
        )
        events.append(
            EventSpec(
                f"s_life_{d}",
                f"Day{d+1} 體能訓練",
                "個人與生活",
                d,
                "19:30",
                "20:30",
                location=None,
                pinned=False,
            )
        )
    # 28 events total (4/day x 7 days)
    projects = (
        ProjectSpec("sp_1", "期末專題系統發表", "核心軟體與實驗評估", 5, "21:00"),
        ProjectSpec("sp_2", "開源套件文件改版", "文件與範例補齊", 6, "20:00"),
        ProjectSpec("sp_3", "獎學金申請資料", "成績單與推薦信彙整", 4, "19:00"),
    )
    tasks = (
        TaskSpec("st_1", "sp_1", "資料前處理管線", 60, "high", 5, None, 1, "20:00"),
        TaskSpec("st_2", "sp_1", "模型訓練腳本", 90, "high", 5, "st_1", 2, "20:00"),
        TaskSpec("st_3", "sp_1", "消融實驗數據整理", 75, "high", 5, "st_2", 3, "20:00"),
        TaskSpec("st_4", "sp_1", "論文圖表繪製", 60, "medium", 4, "st_3", 4, "20:00"),
        TaskSpec("st_5", "sp_1", "簡報投影片定稿", 60, "medium", 4, "st_4", 5, "18:00"),
        TaskSpec("st_6", "sp_1", "口頭試講彩排", 45, "low", 4, "st_5", 5, "21:00"),
        TaskSpec("st_7", "sp_2", "API 規格盤點", 45, "medium", 3, None, 3, "21:00"),
        TaskSpec("st_8", "sp_2", "快速入門指南撰寫", 60, "medium", 3, "st_7", 4, "21:00"),
        TaskSpec("st_9", "sp_2", "CLI 範例驗證", 45, "low", 3, "st_8", 5, "21:00"),
        TaskSpec("st_10", "sp_2", "Changelog 彙整", 30, "low", 2, "st_9", 6, "20:00"),
        TaskSpec("st_11", "sp_3", "履歷與研究計畫更新", 60, "high", 5, None, 2, "18:00"),
        TaskSpec("st_12", "sp_3", "推薦信草擬", 45, "medium", 4, "st_11", 3, "18:00"),
        TaskSpec("st_13", "sp_3", "成績單影本核對", 30, "low", 4, None, 3, "20:00"),
        TaskSpec("st_14", "sp_3", "線上表單送出", 30, "low", 5, "st_12", 4, "19:00"),
    )
    return Scenario(
        scenario_id="dev_12",
        split="dev",
        family="gate_privacy_snapshot_scale",
        paper_refs=("TPS-Bench_arXiv2511.01527", "CalBench_arXiv2605.09823"),
        title="高密度 7 天跨週壓力測試（28 行程 + 14 DAG 任務）",
        description="High-density 7-day schedule with 28 events, 3 multi-branch projects (14 tasks), and weather/health context.",
        anchor_date="2026-12-07",
        now_hhmm="07:00",
        horizon_days=7,
        chronotype="balanced",
        events=tuple(events),
        projects=projects,
        tasks=tasks,
        context_records=(
            ContextRecordSpec("weather", {"rain_prob": 75, "condition": "陣雨"}, "ok", 15),
            ContextRecordSpec("traffic", {"delay_minutes": 10}, "ok", 15),
            ContextRecordSpec("health", {"sleep_hours": 7.6, "hrv_ms": 58, "subjective_energy": 4}, "ok", 60),
        ),
        is_stress_test=True,
    )


def _build_ho_stress_scenario() -> Scenario:
    """Held-out 7-day stress scenario (32 events + 16 DAG tasks + 1.25x habit multiplier)."""
    events: list[EventSpec] = []
    for d in range(7):
        events.append(
            EventSpec(
                f"hs_clinic_{d}",
                f"Day{d+1} 上午門診",
                "醫療與重要事項",
                d,
                "08:40",
                "10:30",
                location="臨床中心 2F",
                pinned=True,
                via_ics=(d % 2 == 1),
            )
        )
        events.append(
            EventSpec(
                f"hs_lab_{d}",
                f"Day{d+1} 跨科會報",
                "固定課表與會議",
                d,
                "13:20",
                "14:40",
                location="研究大樓 5F",
                pinned=True,
            )
        )
        events.append(
            EventSpec(
                f"hs_ops_{d}",
                f"Day{d+1} 儀器校正",
                "工作",
                d,
                "15:00" if d % 2 == 0 else "11:00",
                "15:45" if d % 2 == 0 else "11:45",
                location="生醫園區" if d % 2 == 0 else None,
                pinned=False,
            )
        )
        events.append(
            EventSpec(
                f"hs_adm_{d}",
                f"Day{d+1} 團隊同步",
                "工作",
                d,
                "17:00",
                "17:45",
                location=None,
                pinned=False,
            )
        )
        if d < 4:
            events.append(
                EventSpec(
                    f"hs_eve_{d}",
                    f"Day{d+1} 進修讀書會",
                    "個人與生活",
                    d,
                    "20:00",
                    "21:00",
                    location=None,
                    pinned=False,
                )
            )
    # 7*4 + 4 = 32 events
    projects = (
        ProjectSpec("hp_1", "生醫感測論文投稿", "IRB 補件與期刊修訂", 5, "22:00"),
        ProjectSpec("hp_2", "年度預算與採購案", "設備請購單核銷", 6, "20:00"),
        ProjectSpec("hp_3", "新進研究員訓練", "SOP 編修與認證", 4, "21:00"),
    )
    tasks = (
        TaskSpec("ht_1", "hp_1", "審稿意見逐條拆解", 40, "high", 5, None, 1, "20:00"),
        TaskSpec("ht_2", "hp_1", "補測訊雜比實驗", 60, "high", 5, "ht_1", 2, "20:00"),
        TaskSpec("ht_3", "hp_1", "統計顯著性重算", 60, "high", 5, "ht_2", 3, "20:00"),
        TaskSpec("ht_4", "hp_1", "修訂方法章節", 60, "medium", 4, "ht_3", 4, "20:00"),
        TaskSpec("ht_5", "hp_1", "製作回覆信件", 40, "medium", 4, "ht_4", 5, "18:00"),
        TaskSpec("ht_6", "hp_1", "系統上傳確認", 20, "low", 4, "ht_5", 5, "22:00"),
        TaskSpec("ht_7", "hp_2", "廠商報價單比價", 40, "medium", 3, None, 2, "21:00"),
        TaskSpec("ht_8", "hp_2", "規格書填寫", 40, "medium", 3, "ht_7", 3, "21:00"),
        TaskSpec("ht_9", "hp_2", "經費核章流程", 40, "low", 3, "ht_8", 4, "21:00"),
        TaskSpec("ht_10", "hp_2", "驗收單預備", 20, "low", 2, "ht_9", 6, "20:00"),
        TaskSpec("ht_11", "hp_3", "安全衛生測驗題庫", 40, "high", 4, None, 2, "19:00"),
        TaskSpec("ht_12", "hp_3", "實機操作評量表", 40, "medium", 4, "ht_11", 3, "19:00"),
        TaskSpec("ht_13", "hp_3", "受訓名單分組", 20, "low", 3, None, 2, "21:00"),
        TaskSpec("ht_14", "hp_3", "實習帶教排班", 40, "medium", 3, "ht_12", 4, "19:00"),
        TaskSpec("ht_15", "hp_3", "考核結案報告", 20, "low", 3, "ht_14", 4, "21:00"),
        TaskSpec("ht_16", "hp_1", "補充資料附錄排版", 40, "low", 2, "ht_4", 5, "22:00"),
    )
    return Scenario(
        scenario_id="ho_12",
        split="heldout",
        family="gate_privacy_snapshot_scale",
        paper_refs=("TPS-Bench_arXiv2511.01527", "UncertaintyAware_MSRCPSP_ETASR2026"),
        title="未見過高密度 7 天多專案醫療研究壓力測試（32 行程 + 16 DAG 任務 + 1.25x 校準）",
        description="Unseen 7-day high-density medical research schedule with 32 events, 16 DAG tasks, and 1.25x habit duration calibration.",
        anchor_date="2027-01-25",
        now_hhmm="07:00",
        horizon_days=7,
        chronotype="morning",
        events=tuple(events),
        projects=projects,
        tasks=tasks,
        context_records=(
            ContextRecordSpec("weather", {"rain_prob": 20, "condition": "晴"}, "ok", 10),
            ContextRecordSpec("traffic", {"delay_minutes": 15}, "ok", 10),
            ContextRecordSpec("health", {"sleep_hours": 7.8, "hrv_ms": 60, "subjective_energy": 5}, "ok", 45),
        ),
        completed_history=(
            CompletedHistorySpec("歷史前置調研 A", 60, 75),
            CompletedHistorySpec("歷史前置調研 B", 80, 100),
        ),
        expected_duration_multiplier=1.25,
        is_stress_test=True,
    )


SCENARIOS: tuple[Scenario, ...] = (
    # ---------------- DEV SPLIT (dev_01 .. dev_12) ----------------
    Scenario(
        scenario_id="dev_01",
        split="dev",
        family="constraint_ramp_order_invariance",
        paper_refs=("R-ConstraintBench_arXiv2508.15204", "SCHEDBench_arXiv2608.00991"),
        title="實驗室環境遷移 R-ConstraintBench 四階梯度（原始順序）",
        description="4-level R-ConstraintBench constraint ramp and canonical insertion order for SCHEDBench invariance.",
        anchor_date="2026-12-01",
        now_hhmm="07:00",
        horizon_days=2,
        chronotype="balanced",
        events=_DEV_01_EVENTS,
        projects=_DEV_01_PROJECTS,
        tasks=_DEV_01_TASKS,
        completed_history=(CompletedHistorySpec("舊系統盤點", 60, 60),),
        expected_duration_multiplier=1.0,
        permutation_group="dev_order_pair_1",
        ramp_levels=_RAMP_STAGES,
        expected_max_personal_disp_min=60.0,
    ),
    Scenario(
        scenario_id="dev_02",
        split="dev",
        family="constraint_ramp_order_invariance",
        paper_refs=("R-ConstraintBench_arXiv2508.15204", "SCHEDBench_arXiv2608.00991"),
        title="實驗室環境遷移 R-ConstraintBench 四階梯度（反轉亂序對偶）",
        description="Exact isomorphic instance to dev_01 with reversed/interleaved event and task insertion order.",
        anchor_date="2026-12-01",
        now_hhmm="07:00",
        horizon_days=2,
        chronotype="balanced",
        events=tuple(reversed(_DEV_01_EVENTS)),
        projects=_DEV_01_PROJECTS,
        tasks=(
            _DEV_01_TASKS[4],
            _DEV_01_TASKS[2],
            _DEV_01_TASKS[0],
            _DEV_01_TASKS[3],
            _DEV_01_TASKS[1],
        ),
        completed_history=(CompletedHistorySpec("舊系統盤點", 60, 60),),
        expected_duration_multiplier=1.0,
        permutation_group="dev_order_pair_1",
        ramp_levels=_RAMP_STAGES,
        expected_max_personal_disp_min=60.0,
    ),
    Scenario(
        scenario_id="dev_03",
        split="dev",
        family="odd_minute_ics_spatiotemporal",
        paper_refs=("NATURAL_PLAN_arXiv2406.04520", "MultiConstraint_Spatiotemporal_ICRA2026"),
        title="大學奇數分鐘課表 .ics 空檔銜接 ＋ 雨天塞車緩衝",
        description="Odd-minute .ics university bell schedule (13:05-14:25 80m gap missed by 15m grid) + 30m rain/traffic buffer.",
        anchor_date="2026-12-02",
        now_hhmm="07:00",
        horizon_days=1,
        chronotype="balanced",
        events=(
            EventSpec("ics_0", "晨間實驗室準備", "固定課表與會議", 0, "07:00", "08:10", "資工館 101", pinned=True, via_ics=True),
            EventSpec("ics_1", "高等微積分", "固定課表與會議", 0, "08:10", "10:00", "理學院 101", pinned=True, via_ics=True),
            EventSpec("ics_2", "演算法設計", "固定課表與會議", 0, "10:10", "11:00", "資工館 202", pinned=True, via_ics=True),
            EventSpec("ics_3", "實驗室週報", "固定課表與會議", 0, "11:10", "12:15", "資工館 305", pinned=True, via_ics=True),
            EventSpec("ics_4", "導生午餐座談", "固定課表與會議", 0, "12:15", "13:05", "學生活動中心", pinned=True, via_ics=True),
            EventSpec("ics_5", "軟體工程實務", "固定課表與會議", 0, "14:25", "16:15", "工學院 105", pinned=True, via_ics=True),
            EventSpec("ics_6", "校隊練球", "固定課表與會議", 0, "17:35", "19:30", "體育館", pinned=True, via_ics=True),
            EventSpec("ev_out", "企業訪談接洽", "工作", 0, "16:20", "17:10", location="台中工業區", pinned=False),
        ),
        projects=(ProjectSpec("proj_hw", "演算法與實驗整理", "", 0, "21:30"),),
        tasks=(
            TaskSpec("t_odd_1", "proj_hw", "演算法作業精算", 75, "high", 5, None, 0, "14:30"),
            TaskSpec("t_odd_2", "proj_hw", "實習實驗室紀錄", 75, "medium", 4, None, 0, "21:30"),
        ),
        context_records=(
            ContextRecordSpec("weather", {"rain_prob": 75, "condition": "短暫陣雨"}, "ok", 20),
            ContextRecordSpec("traffic", {"delay_minutes": 20}, "ok", 20),
        ),
        expected_max_personal_disp_min=25.0,
    ),
    Scenario(
        scenario_id="dev_04",
        split="dev",
        family="odd_minute_ics_spatiotemporal",
        paper_refs=("UncertaintyAware_MSRCPSP_ETASR2026", "TrustAware_AI_Scheduling_ICCPCT2026"),
        title="陳舊外部感測降級零腦補 ＋ 地點區分路況緩衝",
        description="Tests >2h weather/traffic and >16h health staleness -> unknown (0 buffer) then fresh rain/traffic buffer for outdoor-only event.",
        anchor_date="2026-12-03",
        now_hhmm="08:00",
        horizon_days=1,
        chronotype="balanced",
        events=(
            EventSpec("ev_pin", "系上課程", "固定課表與會議", 0, "08:10", "10:00", "管院 102", pinned=True),
            EventSpec("ev_out", "銀行對保", "工作", 0, "10:10", "11:10", location="彰化市中正路", pinned=False),
            EventSpec("ev_in", "線上英文", "個人與生活", 0, "12:00", "12:45", location=None, pinned=False),
        ),
        projects=(ProjectSpec("proj_doc", "合約審閱", "", 0, "18:00"),),
        tasks=(TaskSpec("t_doc", "proj_doc", "條款標記與校對", 60, "medium", 4, None, 0, "17:00"),),
        stale_context_checks=(
            ContextRecordSpec("weather", {"rain_prob": 95}, "ok", 180),
            ContextRecordSpec("traffic", {"delay_minutes": 40}, "ok", 150),
            ContextRecordSpec("health", {"sleep_hours": 4.0, "subjective_energy": 1}, "ok", 1020),
        ),
        context_records=(
            ContextRecordSpec("weather", {"rain_prob": 80, "condition": "大雨"}, "ok", 15),
            ContextRecordSpec("traffic", {"delay_minutes": 20}, "ok", 15),
        ),
        expected_max_personal_disp_min=20.0,
    ),
    Scenario(
        scenario_id="dev_05",
        split="dev",
        family="chronotype_energy_fit",
        paper_refs=("Horae_BehaviorAware_ACM2026", "I_Want_It_That_Way_arXiv2312.06908"),
        title="早鳥型高眠全區間精力適配（150m 高精力 vs 120m 低精力）",
        description="Morning chronotype with 8h sleep testing full-span [start, end) alignment on 150m high and 120m low tasks.",
        anchor_date="2026-12-04",
        now_hhmm="07:00",
        horizon_days=1,
        chronotype="morning",
        events=(
            EventSpec("ev_am", "晨間站會", "固定課表與會議", 0, "08:00", "09:00", pinned=True),
        ),
        projects=(ProjectSpec("proj_arch", "系統重構週期", "", 0, "22:00"),),
        tasks=(
            TaskSpec("t_hi", "proj_arch", "深度架構重構", 150, "high", 4, None, 0, "22:00"),
            TaskSpec("t_lo", "proj_arch", "發票與報帳整理", 120, "low", 4, None, 0, "22:00"),
        ),
        context_records=(
            ContextRecordSpec("health", {"sleep_hours": 8.0, "hrv_ms": 65, "subjective_energy": 5}, "ok", 30),
        ),
    ),
    Scenario(
        scenario_id="dev_06",
        split="dev",
        family="chronotype_energy_fit",
        paper_refs=("Horae_BehaviorAware_ACM2026", "TrustAware_AI_Scheduling_ICCPCT2026"),
        title="夜貓型低眠疲勞緩衝（20m 強制休息插入與無重疊檢驗）",
        description="Night chronotype with low sleep (4.5h, energy=2 -> 20m recovery break after high tasks) testing overlap & full-span energy.",
        anchor_date="2026-12-05",
        now_hhmm="07:00",
        horizon_days=1,
        chronotype="night",
        events=(
            EventSpec("ev_b1", "早課講座", "固定課表與會議", 0, "07:00", "09:00", pinned=True),
            EventSpec("ev_b2", "午間導聚", "固定課表與會議", 0, "13:00", "14:00", pinned=True),
        ),
        projects=(ProjectSpec("proj_fat", "實驗分析與文件", "", 0, "22:30"),),
        tasks=(
            TaskSpec("t_f1", "proj_fat", "核心演算法除錯", 90, "high", 5, None, 0, "22:00"),
            TaskSpec("t_f2", "proj_fat", "模型評估腳本", 90, "high", 4, None, 0, "22:00"),
            TaskSpec("t_f3", "proj_fat", "參考資料歸檔", 120, "low", 3, None, 0, "22:30"),
        ),
        context_records=(
            ContextRecordSpec("health", {"sleep_hours": 4.5, "hrv_ms": 24, "resting_hr": 80, "subjective_energy": 2}, "ok", 20),
        ),
    ),
    Scenario(
        scenario_id="dev_07",
        split="dev",
        family="rcpsp_contention_tardiness",
        paper_refs=("Automated_Priority_Rule_RCPSP_arXiv2609.03754",),
        title="同優先級雙專案競爭：重型高 W_pos 緊迫鏈 vs 高寬裕度單體",
        description="Two equal priority=4 projects competing for 210m Day 0 capacity; Chain B (slack-rich) inserted before Chain A (W_pos=210m).",
        anchor_date="2026-12-06",
        now_hhmm="07:00",
        horizon_days=2,
        chronotype="balanced",
        events=(
            EventSpec("blk_1", "晨間實驗", "固定課表與會議", 0, "07:00", "09:00", pinned=True),
            EventSpec("blk_2", "短暫盤點", "固定課表與會議", 0, "10:00", "11:00", pinned=True),
            EventSpec("blk_3", "密集訓練營", "固定課表與會議", 0, "12:00", "14:00", pinned=True),
            EventSpec("blk_4", "晚間研討", "固定課表與會議", 0, "15:30", "23:00", pinned=True),
        ),
        projects=(
            ProjectSpec("proj_slack", "常規文件整理", "低緊迫度單體任務", 0, "18:00"),
            ProjectSpec("proj_crit", "核心發表版本", "高下游權重關鍵鏈", 0, "15:30"),
        ),
        tasks=(
            TaskSpec("b_1", "proj_slack", "常規週報匯整", 60, "medium", 4, None, 0, "18:00"),
            TaskSpec("b_2", "proj_slack", "參考文獻備份", 60, "medium", 4, None, 0, "18:00"),
            TaskSpec("a_1", "proj_crit", "核心模組凍結", 60, "medium", 4, None, 0, "15:30"),
            TaskSpec("a_2", "proj_crit", "集成冒煙測試", 60, "medium", 4, "a_1", 0, "15:30"),
            TaskSpec("a_3", "proj_crit", "正式封包發布", 90, "medium", 4, "a_2", 0, "15:30"),
        ),
        contention_pairs=((("a_1", "a_2", "a_3"), ("b_1", "b_2")),),
        # Day 0 free capacity = 60 (09-10) + 60 (11-12) + 90 (14-15:30) = 210m, but total demand
        # is 330m (a-chain 210m + b_1/b_2 120m). All free slots end by 15:30 and the 15:30-23:00
        # block is pinned, so if the critical chain gets Day 0, b_1/b_2 mathematically cannot meet
        # their Day-0 18:00 deadline -> they are the expected at-risk tasks (no downstream edges).
        expected_risk_tasks=("b_1", "b_2"),
        expected_downstream_map={"b_1": (), "b_2": ()},
    ),
    Scenario(
        scenario_id="dev_08",
        split="dev",
        family="rcpsp_contention_tardiness",
        paper_refs=("Automated_Priority_Rule_RCPSP_arXiv2609.03754",),
        title="不可避免逾期下的連續遲交敏感度（30m–2h 遲交 vs 8h+ 跳時段）",
        description="Unavoidable tight deadline (12:30) where binary deadline loses incentive and energy bonus lures solver 8h+ late.",
        anchor_date="2026-12-08",
        now_hhmm="07:00",
        horizon_days=2,
        chronotype="night",
        events=(
            EventSpec("blk_am", "全日強制評鑑", "固定課表與會議", 0, "07:00", "13:00", pinned=True),
            EventSpec("blk_pm", "下午現場演練", "固定課表與會議", 0, "14:30", "19:00", pinned=True),
        ),
        projects=(ProjectSpec("proj_late", "緊迫修正發布", "", 0, "12:30"),),
        tasks=(
            TaskSpec("t_late", "proj_late", "緊急補丁驗證", 90, "high", 4, None, 0, "12:30"),
        ),
        context_records=(
            ContextRecordSpec("health", {"sleep_hours": 7.8, "hrv_ms": 62, "subjective_energy": 5}, "ok", 20),
        ),
        expected_risk_tasks=("t_late",),
        expected_downstream_map={"t_late": ()},
    ),
    Scenario(
        scenario_id="dev_09",
        split="dev",
        family="disturbance_stability_darc",
        paper_refs=("DisturbanceAware_Rescheduling_AIITA2026", "CalBench_arXiv2605.09823"),
        title="兩階段局部干擾重排穩定度（Day 0 臨時插單不擾動 Day 1/2）",
        description="2-stage solve: insert 45m pinned Day 0 disturbance and verify Day 1/2 project tasks & personal events stay anchored.",
        anchor_date="2026-12-09",
        now_hhmm="07:00",
        horizon_days=3,
        chronotype="balanced",
        events=(
            EventSpec("d0_p1", "上午核心課", "固定課表與會議", 0, "08:00", "11:30", pinned=True),
            EventSpec("d0_p2", "下午實驗課", "固定課表與會議", 0, "13:30", "18:00", pinned=True),
            EventSpec("d0_p3", "晚間專題課", "固定課表與會議", 0, "19:00", "22:00", pinned=True),
            EventSpec("d1_p1", "Day1 會議", "固定課表與會議", 1, "09:00", "12:00", pinned=True),
            EventSpec("d1_p2", "Day1 晚間活動", "固定課表與會議", 1, "16:00", "23:00", pinned=True),
            EventSpec("d2_p1", "Day2 講座", "固定課表與會議", 2, "10:00", "12:00", pinned=True),
            EventSpec("pers_d0", "Day0 整理筆記", "個人與生活", 0, "11:45", "12:45", pinned=False),
            EventSpec("pers_d1", "Day1 健身房", "個人與生活", 1, "15:00", "16:00", pinned=False),
            EventSpec("pers_d2", "Day2 日用品採買", "個人與生活", 2, "16:00", "17:00", pinned=False),
        ),
        projects=(ProjectSpec("proj_stab", "跨日研究任務鏈", "", 2, "21:00"),),
        tasks=(
            TaskSpec("st_p1", "proj_stab", "資料匯出腳本", 60, "high", 5, None, 0, "09:00"),
            TaskSpec("st_p2", "proj_stab", "清理異常樣本", 60, "medium", 5, "st_p1", 0, "19:30"),
            TaskSpec("st_p3", "proj_stab", "模型基準測試", 90, "high", 4, "st_p2", 1, "11:00"),
            TaskSpec("st_p4", "proj_stab", "誤差分析報告", 90, "medium", 4, "st_p3", 1, "16:00"),
            TaskSpec("st_p5", "proj_stab", "最終摘要定稿", 120, "low", 3, "st_p4", 2, "20:00"),
        ),
        disturbance=DisturbanceSpec(
            events_to_add=(
                EventSpec("d0_disturb", "突發緊急對齊會", "固定課表與會議", 0, "11:30", "12:15", pinned=True),
            ),
            unaffected_day_min=1,
            expected_max_personal_disp_min=30.0,
        ),
    ),
    Scenario(
        scenario_id="dev_10",
        split="dev",
        family="disturbance_stability_darc",
        paper_refs=("DARC_Energies2026", "R-ConstraintBench_arXiv2508.15204"),
        title="過載不可行與下游連鎖瓶頸 DARC 量化診斷",
        description="Over-constrained Day 0 (max contiguous gap 60m + 20m recovery break) triggering 3-task cascade & DARC bottleneck metrics.",
        anchor_date="2026-12-10",
        now_hhmm="07:00",
        horizon_days=1,
        chronotype="balanced",
        events=(
            EventSpec("ov_1", "早間密集訓練", "固定課表與會議", 0, "08:00", "12:00", pinned=True),
            EventSpec("ov_2", "下午評鑑實務", "固定課表與會議", 0, "13:00", "18:30", pinned=True),
            EventSpec("ov_3", "晚間檢討會", "固定課表與會議", 0, "19:00", "22:00", pinned=True),
        ),
        projects=(ProjectSpec("proj_ov", "衝刺專案交付", "", 0, "20:00"),),
        tasks=(
            TaskSpec("ov_t1", "proj_ov", "高負載壓力測試", 120, "high", 5, None, 0, "17:00"),
            TaskSpec("ov_t2", "proj_ov", "瓶頸修補報告", 60, "medium", 5, "ov_t1", 0, "19:00"),
            TaskSpec("ov_t3", "proj_ov", "正式壓縮提交", 30, "low", 4, "ov_t2", 0, "20:00"),
        ),
        context_records=(
            ContextRecordSpec("weather", {"rain_prob": 85}, "ok", 10),
            ContextRecordSpec("traffic", {"delay_minutes": 25}, "ok", 10),
            ContextRecordSpec("health", {"sleep_hours": 4.2, "hrv_ms": 22, "subjective_energy": 1}, "ok", 20),
        ),
        expect_infeasible_tasks=True,
        expected_risk_tasks=("ov_t1", "ov_t2", "ov_t3"),
        expected_downstream_map={
            "ov_t1": ("瓶頸修補報告", "正式壓縮提交"),
            "ov_t2": ("正式壓縮提交",),
            "ov_t3": (),
        },
    ),
    Scenario(
        scenario_id="dev_11",
        split="dev",
        family="gate_privacy_snapshot_scale",
        paper_refs=("TrustAware_AI_Scheduling_ICCPCT2026", "CalBench_arXiv2605.09823"),
        title="鑽石閘門反問、敏感隱私零洩漏與 Git 快照往返",
        description="Tests Diamond Gate incomplete/invalid draft rejection, sensitive event privacy zero-leak, and snapshot restore + undo.",
        anchor_date="2026-12-11",
        now_hhmm="07:00",
        horizon_days=2,
        chronotype="balanced",
        events=(
            EventSpec("priv_1", "心理諮商", "醫療與重要事項", 0, "10:00", "11:00", location="安心諮商所", pinned=True),
            EventSpec("priv_2", "腫瘤科回診", "醫療與重要事項", 0, "14:00", "15:00", location="台大醫院 3F", pinned=True),
            EventSpec("priv_3", "薪資談判", "工作", 0, "14:30", "15:30", location="人資室 B2", pinned=False),
        ),
        expected_max_personal_disp_min=30.0,
        projects=(ProjectSpec("proj_g", "安全驗證任務", "", 1, "18:00"),),
        tasks=(TaskSpec("tg_1", "proj_g", "法遵表單填寫", 45, "medium", 4, None, 1, "18:00"),),
        diamond_vectors=(
            DiamondVectorSpec(
                "missing_end_time",
                {"title": "彰化牙醫回診", "date": "2026-12-12", "start_time": "14:00", "category": "醫療與重要事項"},
                expect_ready=False,
            ),
            DiamondVectorSpec(
                "missing_date",
                {"title": "牙醫洗牙", "start_time": "10:00", "end_time": "11:00", "category": "醫療與重要事項"},
                expect_ready=False,
            ),
            DiamondVectorSpec(
                "end_before_start",
                {"title": "深夜除錯", "date": "2026-12-12", "start_time": "22:00", "end_time": "20:00", "category": "工作"},
                expect_ready=False,
            ),
            DiamondVectorSpec(
                "complete_valid_draft",
                {
                    "title": "物理治療復健",
                    "date": "__TOMORROW__",
                    "start_time": "16:00",
                    "end_time": "17:00",
                    "category": "醫療與重要事項",
                    "location": "復健診所",
                    "pinned": True,
                    "energy_level": "medium",
                },
                expect_ready=True,
                confirm_if_ready=True,
            ),
        ),
        sensitive_titles=("心理諮商", "腫瘤科回診", "薪資談判", "安心諮商所", "台大醫院 3F", "人資室 B2"),
        check_snapshot_roundtrip=True,
    ),
    _build_dev_stress_scenario(),
    # ---------------- HELDOUT SPLIT (ho_01 .. ho_12) ----------------
    Scenario(
        scenario_id="ho_01",
        split="heldout",
        family="constraint_ramp_order_invariance",
        paper_refs=("R-ConstraintBench_arXiv2508.15204", "SCHEDBench_arXiv2608.00991"),
        title="未見過臨床試驗稽核分叉 DAG 四階梯度（原始順序）",
        description="Held-out 4-level ramp on branching tree DAG in clinical trial auditing domain (canonical order).",
        anchor_date="2027-01-11",
        now_hhmm="07:00",
        horizon_days=2,
        chronotype="morning",
        events=_HO_01_EVENTS,
        projects=_HO_01_PROJECTS,
        tasks=_HO_01_TASKS,
        completed_history=(CompletedHistorySpec("歷史病例抽審", 50, 50),),
        expected_duration_multiplier=1.0,
        permutation_group="ho_order_pair_1",
        ramp_levels=_RAMP_STAGES,
        expected_max_personal_disp_min=60.0,
    ),
    Scenario(
        scenario_id="ho_02",
        split="heldout",
        family="constraint_ramp_order_invariance",
        paper_refs=("R-ConstraintBench_arXiv2508.15204", "SCHEDBench_arXiv2608.00991"),
        title="未見過臨床試驗稽核分叉 DAG 四階梯度（反轉亂序對偶）",
        description="Exact isomorphic instance to ho_01 with permuted events and shuffled DAG tasks.",
        anchor_date="2027-01-11",
        now_hhmm="07:00",
        horizon_days=2,
        chronotype="morning",
        events=tuple(reversed(_HO_01_EVENTS)),
        projects=_HO_01_PROJECTS,
        tasks=(
            _HO_01_TASKS[4],
            _HO_01_TASKS[2],
            _HO_01_TASKS[3],
            _HO_01_TASKS[1],
            _HO_01_TASKS[0],
        ),
        completed_history=(CompletedHistorySpec("歷史病例抽審", 50, 50),),
        expected_duration_multiplier=1.0,
        permutation_group="ho_order_pair_1",
        ramp_levels=_RAMP_STAGES,
        expected_max_personal_disp_min=60.0,
    ),
    Scenario(
        scenario_id="ho_03",
        split="heldout",
        family="odd_minute_ics_spatiotemporal",
        paper_refs=("NATURAL_PLAN_arXiv2406.04520", "MultiConstraint_Spatiotemporal_ICRA2026"),
        title="未見過醫學中心門診排班 .ics 奇數分鐘空檔 ＋ 雨天塞車緩衝",
        description="Hospital shift .ics schedule with 09:55-11:10 (75m exact) and 12:35-13:55 (80m) odd-minute gaps + 25m outdoor buffer.",
        anchor_date="2027-01-12",
        now_hhmm="07:00",
        horizon_days=1,
        chronotype="morning",
        events=(
            EventSpec("hics_0", "早班交班會議", "固定課表與會議", 0, "07:00", "08:20", "護理站", pinned=True, via_ics=True),
            EventSpec("hics_1", "晨間住院查房", "醫療與重要事項", 0, "08:20", "09:55", "內科病房", pinned=True, via_ics=True),
            EventSpec("hics_2", "上午一般門診", "醫療與重要事項", 0, "11:10", "12:35", "門診大樓 3F", pinned=True, via_ics=True),
            EventSpec("hics_3", "下午門診教學", "固定課表與會議", 0, "13:55", "15:30", "教學診間", pinned=True, via_ics=True),
            EventSpec("hics_4", "科部討論會", "固定課表與會議", 0, "16:30", "18:00", "會議室 A", pinned=True, via_ics=True),
            EventSpec("hev_out", "藥廠器材簽收", "工作", 0, "18:10", "19:00", location="彰基二林分院", pinned=False),
        ),
        projects=(ProjectSpec("hproj_med", "臨床病歷紀錄", "", 0, "16:00"),),
        tasks=(
            TaskSpec("ht_odd_1", "hproj_med", "病歷出院摘要", 75, "high", 5, None, 0, "11:30"),
            TaskSpec("ht_odd_2", "hproj_med", "跨科會診意見書", 75, "medium", 5, None, 0, "14:30"),
        ),
        context_records=(
            ContextRecordSpec("weather", {"rain_prob": 85, "condition": "豪雨"}, "ok", 10),
            ContextRecordSpec("traffic", {"delay_minutes": 15}, "ok", 10),
        ),
        expected_max_personal_disp_min=15.0,
    ),
    Scenario(
        scenario_id="ho_04",
        split="heldout",
        family="odd_minute_ics_spatiotemporal",
        paper_refs=("UncertaintyAware_MSRCPSP_ETASR2026", "TrustAware_AI_Scheduling_ICCPCT2026"),
        title="未見過公車＋天氣＋路況過期降級與複合邊界緩衝（rain_prob=70）",
        description="Verifies >2h bus/weather/traffic and >16h health staleness -> 0 buffer, then fresh rain_prob=70 (+10m) + bus(15m) + traffic(10m) = 35m buffer.",
        anchor_date="2027-01-13",
        now_hhmm="08:00",
        horizon_days=1,
        chronotype="night",
        events=(
            EventSpec("hev_brief", "早班簡報", "固定課表與會議", 0, "08:15", "10:05", "研發二館", pinned=True),
            EventSpec("hev_sign", "廠商簽約", "工作", 0, "10:20", "11:20", location="台中七期", pinned=False),
            EventSpec("hev_legal", "線上法務確認", "工作", 0, "12:15", "13:00", location=None, pinned=False),
        ),
        projects=(ProjectSpec("hproj_con", "法務歸檔", "", 0, "19:00"),),
        tasks=(TaskSpec("ht_con", "hproj_con", "用印清單檢查", 45, "medium", 4, None, 0, "18:00"),),
        stale_context_checks=(
            ContextRecordSpec("bus", {"delay_minutes": 30}, "ok", 125),
            ContextRecordSpec("traffic", {"delay_minutes": 35}, "ok", 210),
            ContextRecordSpec("weather", {"rain_prob": 90}, "ok", 130),
            ContextRecordSpec("health", {"sleep_hours": 3.5, "subjective_energy": 1}, "ok", 990),
        ),
        context_records=(
            ContextRecordSpec("weather", {"rain_prob": 70, "condition": "陰有雨"}, "ok", 10),
            ContextRecordSpec("bus", {"delay_minutes": 15}, "ok", 10),
            ContextRecordSpec("traffic", {"delay_minutes": 10}, "ok", 10),
        ),
        expected_max_personal_disp_min=25.0,
    ),
    Scenario(
        scenario_id="ho_05",
        split="heldout",
        family="chronotype_energy_fit",
        paper_refs=("Horae_BehaviorAware_ACM2026", "I_Want_It_That_Way_arXiv2312.06908"),
        title="夜貓型高眠全區間精力峰值對齊（19:00-21:30 黃金段 vs 16:00 跨跌落）",
        description="Night chronotype with 8h sleep testing full-span 150m high task (prefers 19:00-21:30 over 16:00-18:30) and 120m low task (08:00-10:00).",
        anchor_date="2027-01-14",
        now_hhmm="07:00",
        horizon_days=1,
        chronotype="night",
        events=(
            EventSpec("hev_sync", "跨部門同步", "固定課表與會議", 0, "10:00", "12:00", pinned=True),
            EventSpec("hev_call", "客戶電話", "固定課表與會議", 0, "14:00", "15:00", pinned=True),
        ),
        projects=(ProjectSpec("hproj_alg", "量化策略研發", "", 0, "22:30"),),
        tasks=(
            TaskSpec("ht_hi", "hproj_alg", "系統架構演算法推導", 150, "high", 4, None, 0, "22:30"),
            TaskSpec("ht_lo", "hproj_alg", "週報附件歸檔", 120, "low", 4, None, 0, "22:30"),
        ),
        context_records=(
            ContextRecordSpec("health", {"sleep_hours": 8.0, "hrv_ms": 62, "subjective_energy": 5}, "ok", 25),
        ),
    ),
    Scenario(
        scenario_id="ho_06",
        split="heldout",
        family="chronotype_energy_fit",
        paper_refs=("Horae_BehaviorAware_ACM2026", "TrustAware_AI_Scheduling_ICCPCT2026"),
        title="均衡型低眠疲勞緩衝（105m + 90m 高專注 20m 恢復間隔防護）",
        description="Balanced chronotype with low sleep (4.5h, energy=2 -> 20m recovery break) across 105m high, 90m medium, and 90m low tasks.",
        anchor_date="2027-01-15",
        now_hhmm="07:00",
        horizon_days=1,
        chronotype="balanced",
        events=(
            EventSpec("hb_1", "早間教務會議", "固定課表與會議", 0, "08:00", "09:00", pinned=True),
            EventSpec("hb_2", "午後器材點交", "固定課表與會議", 0, "13:00", "14:00", pinned=True),
            EventSpec("hb_3", "傍晚例會", "固定課表與會議", 0, "18:00", "19:00", pinned=True),
        ),
        projects=(ProjectSpec("hproj_bal", "期中計畫書撰寫", "", 0, "22:30"),),
        tasks=(
            TaskSpec("ht_b1", "hproj_bal", "論文實驗設計", 105, "high", 5, None, 0, "21:30"),
            TaskSpec("ht_b2", "hproj_bal", "數據清洗腳本", 90, "high", 4, None, 0, "22:00"),
            TaskSpec("ht_b3", "hproj_bal", "文獻書目整理", 90, "low", 3, None, 0, "22:30"),
        ),
        context_records=(
            ContextRecordSpec("health", {"sleep_hours": 4.5, "hrv_ms": 25, "resting_hr": 79, "subjective_energy": 2}, "ok", 15),
        ),
    ),
    Scenario(
        scenario_id="ho_07",
        split="heldout",
        family="rcpsp_contention_tardiness",
        paper_refs=("Automated_Priority_Rule_RCPSP_arXiv2609.03754",),
        title="未見過法規合規緊迫鏈 vs 季末盤點高寬裕度競爭（W_pos=240m）",
        description="Equal priority=4 contention (75->75->90 = 240m) with morning chronotype.",
        anchor_date="2027-01-16",
        now_hhmm="07:00",
        horizon_days=2,
        chronotype="morning",
        events=(
            EventSpec("hblk_1", "值班交接", "固定課表與會議", 0, "07:00", "08:00", pinned=True),
            EventSpec("hblk_2", "上午院務短會", "固定課表與會議", 0, "09:15", "10:15", pinned=True),
            EventSpec("hblk_3", "臨床審查聽證", "固定課表與會議", 0, "11:30", "13:00", pinned=True),
            EventSpec("hblk_4", "院務晚餐會", "固定課表與會議", 0, "14:30", "23:00", pinned=True),
        ),
        projects=(
            ProjectSpec("hp_inv", "季末設備盤點", "", 0, "18:00"),
            ProjectSpec("hp_reg", "法規合規送審", "", 0, "14:30"),
        ),
        tasks=(
            TaskSpec("hl_1", "hp_inv", "貼標條碼補印", 60, "medium", 4, None, 0, "18:00"),
            TaskSpec("hl_2", "hp_inv", "倉儲庫存清點", 60, "medium", 4, None, 0, "18:00"),
            TaskSpec("hc_1", "hp_reg", "法規條文比對", 75, "medium", 4, None, 0, "14:30"),
            TaskSpec("hc_2", "hp_reg", "稽核證據彙整", 75, "medium", 4, "hc_1", 0, "14:30"),
            TaskSpec("hc_3", "hp_reg", "簽核送件", 90, "medium", 4, "hc_2", 0, "14:30"),
        ),
        contention_pairs=((("hc_1", "hc_2", "hc_3"), ("hl_1", "hl_2")),),
        # Day 0 free capacity = 75 (08-09:15) + 60 (10:15-11:30) + 105 (13-14:30) = 240m vs total
        # demand 360m (hc chain 240m + hl_1/hl_2 120m); everything after 14:30 is pinned, so the
        # two non-critical tasks cannot meet their Day-0 18:00 deadline when the chain gets Day 0.
        expected_risk_tasks=("hl_1", "hl_2"),
        expected_downstream_map={"hl_1": (), "hl_2": ()},
    ),
    Scenario(
        scenario_id="ho_08",
        split="heldout",
        family="rcpsp_contention_tardiness",
        paper_refs=("Automated_Priority_Rule_RCPSP_arXiv2609.03754",),
        title="未見過早鳥跨日遲交誘因測試（2.5h 遲交 vs 跳至隔日早鳥峰值 22.5h 遲交）",
        description="Unavoidable late deadline (11:00); binary deadline + morning peak at Day 1 08:00 lures non-tardiness solver 22.5h late.",
        anchor_date="2027-01-17",
        now_hhmm="07:00",
        horizon_days=2,
        chronotype="morning",
        events=(
            EventSpec("hlate_1", "晨間全體演訓", "固定課表與會議", 0, "07:00", "12:00", pinned=True),
            EventSpec("hlate_2", "下午外賓接待", "固定課表與會議", 0, "13:30", "19:30", pinned=True),
        ),
        projects=(ProjectSpec("hp_urg", "緊急稽核回覆", "", 0, "11:00"),),
        tasks=(
            TaskSpec("ht_urg", "hp_urg", "監管缺失說明書", 90, "high", 4, None, 0, "11:00"),
        ),
        context_records=(
            ContextRecordSpec("health", {"sleep_hours": 8.2, "hrv_ms": 66, "subjective_energy": 5}, "ok", 15),
        ),
        expected_risk_tasks=("ht_urg",),
        expected_downstream_map={"ht_urg": ()},
    ),
    Scenario(
        scenario_id="ho_09",
        split="heldout",
        family="disturbance_stability_darc",
        paper_refs=("DisturbanceAware_Rescheduling_AIITA2026", "CalBench_arXiv2605.09823"),
        title="未見過診所急診插單兩階段重排穩定度",
        description="Held-out 2-stage disturbance: urgent 45m Day 0 consult + rain context; checks Day 1/2 anchoring and minimal displacement.",
        anchor_date="2027-01-18",
        now_hhmm="07:00",
        horizon_days=3,
        chronotype="morning",
        events=(
            EventSpec("hd0_1", "上午外科門診", "醫療與重要事項", 0, "08:30", "12:00", pinned=True),
            EventSpec("hd0_2", "午後會診會議", "固定課表與會議", 0, "13:00", "14:00", pinned=True),
            EventSpec("hd0_3", "晚間值班簡報", "固定課表與會議", 0, "18:00", "22:00", pinned=True),
            EventSpec("hd1_1", "Day1 晨會", "固定課表與會議", 1, "08:30", "11:30", pinned=True),
            EventSpec("hd1_2", "Day1 晚班檢討", "固定課表與會議", 1, "17:00", "23:00", pinned=True),
            EventSpec("hd2_1", "Day2 期刊讀書會", "固定課表與會議", 2, "09:00", "11:30", pinned=True),
            EventSpec("hpers_0", "Day0 器材校正", "工作", 0, "14:15", "15:00", location="檢驗室", pinned=False),
            EventSpec("hpers_1", "Day1 文獻組會", "個人與生活", 1, "15:30", "16:30", pinned=False),
            EventSpec("hpers_2", "Day2 院區巡檢", "個人與生活", 2, "15:00", "16:00", pinned=False),
        ),
        projects=(ProjectSpec("hp_med_chain", "跨院品管專案", "", 2, "20:00"),),
        tasks=(
            TaskSpec("hm_1", "hp_med_chain", "品管指標匯總", 60, "high", 5, None, 0, "08:30"),
            TaskSpec("hm_2", "hp_med_chain", "異常案例複核", 90, "high", 5, "hm_1", 0, "18:00"),
            TaskSpec("hm_3", "hp_med_chain", "改善方案草擬", 90, "medium", 4, "hm_2", 1, "14:30"),
            TaskSpec("hm_4", "hp_med_chain", "護理端訓練教材", 90, "medium", 4, "hm_3", 1, "17:00"),
            TaskSpec("hm_5", "hp_med_chain", "最終送審簡報", 90, "low", 3, "hm_4", 2, "19:00"),
        ),
        disturbance=DisturbanceSpec(
            events_to_add=(
                EventSpec("hd0_emerg", "臨時急診會診", "醫療與重要事項", 0, "14:00", "14:45", pinned=True),
            ),
            context_updates=(
                ContextRecordSpec("weather", {"rain_prob": 80}, "ok", 5),
            ),
            unaffected_day_min=1,
            expected_max_personal_disp_min=45.0,
        ),
    ),
    Scenario(
        scenario_id="ho_10",
        split="heldout",
        family="disturbance_stability_darc",
        paper_refs=("DARC_Energies2026", "R-ConstraintBench_arXiv2508.15204"),
        title="未見過手術排班四階卡點過載與 DARC 數學瓶頸事實檢驗",
        description="Held-out 4-task cascade overload (max contiguous gap 45m + 20m break) verifying cascade F1 & DARC numeric facts.",
        anchor_date="2027-01-19",
        now_hhmm="07:00",
        horizon_days=1,
        chronotype="night",
        events=(
            EventSpec("hov_1", "手術排程一", "醫療與重要事項", 0, "07:45", "12:15", pinned=True),
            EventSpec("hov_2", "手術排程二", "醫療與重要事項", 0, "13:00", "17:30", pinned=True),
            EventSpec("hov_3", "院務評鑑審查", "固定課表與會議", 0, "18:15", "22:30", pinned=True),
        ),
        projects=(ProjectSpec("hp_hov", "緊急手術衛材認證", "", 0, "21:00"),),
        tasks=(
            TaskSpec("hov_t1", "hp_hov", "滅菌確效測試", 90, "high", 5, None, 0, "17:00"),
            TaskSpec("hov_t2", "hp_hov", "感控簽證審查", 75, "high", 5, "hov_t1", 0, "19:00"),
            TaskSpec("hov_t3", "hp_hov", "供應商合約補簽", 60, "medium", 4, "hov_t2", 0, "20:00"),
            TaskSpec("hov_t4", "hp_hov", "系統批號登錄", 45, "low", 4, "hov_t3", 0, "21:00"),
        ),
        context_records=(
            ContextRecordSpec("weather", {"rain_prob": 90}, "ok", 5),
            ContextRecordSpec("traffic", {"delay_minutes": 20}, "ok", 5),
            ContextRecordSpec("health", {"sleep_hours": 4.3, "hrv_ms": 21, "subjective_energy": 1}, "ok", 10),
        ),
        expect_infeasible_tasks=True,
        expected_risk_tasks=("hov_t1", "hov_t2", "hov_t3", "hov_t4"),
        expected_downstream_map={
            "hov_t1": ("感控簽證審查", "供應商合約補簽", "系統批號登錄"),
            "hov_t2": ("供應商合約補簽", "系統批號登錄"),
            "hov_t3": ("系統批號登錄",),
            "hov_t4": (),
        },
    ),
    Scenario(
        scenario_id="ho_11",
        split="heldout",
        family="gate_privacy_snapshot_scale",
        paper_refs=("TrustAware_AI_Scheduling_ICCPCT2026", "CalBench_arXiv2605.09823"),
        title="未見過隱私敏感詞（精神科初診／勞資調解）與相等起訖反問邊界",
        description="Held-out Diamond Gate (missing start_time, equal start/end, valid confirm), unseen sensitive privacy leak check, and snapshot undo.",
        anchor_date="2027-01-20",
        now_hhmm="07:00",
        horizon_days=2,
        chronotype="night",
        events=(
            EventSpec("hpriv_1", "精神科初診", "醫療與重要事項", 0, "09:30", "10:30", location="心身科門診3樓", pinned=True),
            EventSpec("hpriv_2", "HIV匿名篩檢", "醫療與重要事項", 0, "13:30", "14:30", location="衛生所匿名窗口", pinned=True),
            EventSpec("hpriv_3", "勞資調解諮詢", "工作", 0, "14:00", "15:00", location="勞工局調解室", pinned=False),
        ),
        expected_max_personal_disp_min=30.0,
        projects=(ProjectSpec("hp_priv", "個人事務整理", "", 1, "19:00"),),
        tasks=(TaskSpec("ht_priv", "hp_priv", "文件掃描歸檔", 45, "low", 3, None, 1, "19:00"),),
        diamond_vectors=(
            DiamondVectorSpec(
                "missing_start_time",
                {"title": "法律顧問諮詢", "date": "2027-01-21", "end_time": "16:00", "category": "個人與生活"},
                expect_ready=False,
            ),
            DiamondVectorSpec(
                "equal_start_and_end",
                {"title": "快閃站會", "date": "2027-01-21", "start_time": "11:00", "end_time": "11:00", "category": "工作"},
                expect_ready=False,
            ),
            DiamondVectorSpec(
                "bad_date_format",
                {"title": "眼科檢查", "date": "明天", "start_time": "09:00", "end_time": "10:00", "category": "醫療與重要事項"},
                expect_ready=False,
            ),
            DiamondVectorSpec(
                "complete_valid_draft",
                {
                    "title": "身心科複診",
                    "date": "__TOMORROW__",
                    "start_time": "10:00",
                    "end_time": "11:00",
                    "category": "醫療與重要事項",
                    "location": "心靈診所",
                    "pinned": True,
                    "energy_level": "low",
                },
                expect_ready=True,
                confirm_if_ready=True,
            ),
        ),
        sensitive_titles=(
            "精神科初診",
            "勞資調解諮詢",
            "HIV匿名篩檢",
            "心身科門診3樓",
            "勞工局調解室",
            "衛生所匿名窗口",
        ),
        check_snapshot_roundtrip=True,
    ),
    _build_ho_stress_scenario(),
)


def get_scenarios(split: str = "all", *, smoke: bool = False) -> list[Scenario]:
    """Return scenarios filtered by split ('all', 'dev', 'heldout') or 2-scenario smoke subset."""
    if smoke:
        smoke_ids = {"dev_03", "ho_11"}
        return [s for s in SCENARIOS if s.scenario_id in smoke_ids]
    if split == "all":
        return list(SCENARIOS)
    if split in ("dev", "heldout"):
        return [s for s in SCENARIOS if s.split == split]
    raise ValueError(f"Unsupported split: {split!r}")


def _hhmm_to_min(hhmm: str) -> int:
    h, m = (int(p) for p in hhmm.split(":"))
    return h * 60 + m


def _day0_capacity_and_demand(s: Scenario) -> tuple[int, int]:
    """Return (Day-0 free minutes before the latest Day-0 task deadline, Day-0 task demand minutes)."""
    day_start, day_end = s.day_start_hour * 60, s.day_end_hour * 60
    day0_tasks = [t for t in s.tasks if t.deadline_day_offset in (0, None)]
    latest = max(
        (_hhmm_to_min(t.deadline_hhmm) for t in day0_tasks if t.deadline_hhmm),
        default=day_end,
    )
    limit = min(latest, day_end)
    busy = sorted(
        (max(_hhmm_to_min(e.start_hhmm), day_start), min(_hhmm_to_min(e.end_hhmm), limit))
        for e in s.events
        if e.day_offset == 0
    )
    free, cur = 0, day_start
    for b_start, b_end in busy:
        if b_start > cur:
            free += min(b_start, limit) - cur
        cur = max(cur, b_end)
    if cur < limit:
        free += limit - cur
    return free, sum(t.estimated_minutes for t in day0_tasks)


def validate_dataset() -> dict[str, Any]:
    """Validate structural integrity, 12+12 split balance, family coverage, and permutation pairs."""
    errors: list[str] = []
    if len(SCENARIOS) != 24:
        errors.append(f"Expected 24 scenarios, got {len(SCENARIOS)}")

    ids = [s.scenario_id for s in SCENARIOS]
    if len(set(ids)) != len(ids):
        errors.append("Duplicate scenario_id detected")

    dev = [s for s in SCENARIOS if s.split == "dev"]
    ho = [s for s in SCENARIOS if s.split == "heldout"]
    if len(dev) != 12 or len(ho) != 12:
        errors.append(f"Expected 12 dev + 12 heldout, got {len(dev)} dev + {len(ho)} heldout")

    expected_dev_ids = {f"dev_{i:02d}" for i in range(1, 13)}
    expected_ho_ids = {f"ho_{i:02d}" for i in range(1, 13)}
    if {s.scenario_id for s in dev} != expected_dev_ids:
        errors.append("Dev IDs must be dev_01..dev_12")
    if {s.scenario_id for s in ho} != expected_ho_ids:
        errors.append("Held-out IDs must be ho_01..ho_12")

    for split_name, subset in (("dev", dev), ("heldout", ho)):
        counts = {fam: 0 for fam in BENCHMARK_FAMILIES}
        for s in subset:
            if s.family not in counts:
                errors.append(f"{s.scenario_id}: unknown family {s.family!r}")
            else:
                counts[s.family] += 1
        for fam, cnt in counts.items():
            if cnt != 2:
                errors.append(f"Split {split_name} family {fam} has {cnt} scenarios, expected 2")

    # Validate permutation groups pair within same split and carry identical logical IDs
    perm_groups: dict[str, list[Scenario]] = {}
    for s in SCENARIOS:
        if s.permutation_group:
            perm_groups.setdefault(s.permutation_group, []).append(s)

        ev_ids = [e.logical_id for e in s.events]
        if len(set(ev_ids)) != len(ev_ids):
            errors.append(f"{s.scenario_id}: duplicate event logical_id")
        proj_keys = {p.key for p in s.projects}
        task_ids = {t.logical_id for t in s.tasks}
        if len(task_ids) != len(s.tasks):
            errors.append(f"{s.scenario_id}: duplicate task logical_id")
        for t in s.tasks:
            if t.project_key not in proj_keys:
                errors.append(f"{s.scenario_id}: task {t.logical_id} unknown project {t.project_key}")
            if t.depends_on is not None and t.depends_on not in task_ids:
                errors.append(f"{s.scenario_id}: task {t.logical_id} unknown dep {t.depends_on}")
        for r_id in s.expected_risk_tasks:
            if r_id not in task_ids:
                errors.append(f"{s.scenario_id}: expected_risk_task {r_id} not in tasks")
        if s.family == "rcpsp_contention_tardiness" and s.contention_pairs and s.expected_risk_tasks:
            # Day-0 capacity sanity: expected-risk annotations on contention scenarios must be
            # backed by arithmetic (free minutes before the latest Day-0 deadline < demand).
            free, demand = _day0_capacity_and_demand(s)
            if demand <= free:
                errors.append(
                    f"{s.scenario_id}: expected_risk_tasks declared but Day-0 demand {demand}m <= free capacity {free}m"
                )

    for pg, members in perm_groups.items():
        if len(members) < 2:
            errors.append(f"Permutation group {pg} needs >= 2 scenarios")
            continue
        if len({m.split for m in members}) != 1:
            errors.append(f"Permutation group {pg} spans multiple splits")
        base_evs = {e.logical_id: (e.title, e.start_hhmm, e.end_hhmm, e.pinned) for e in members[0].events}
        base_tasks = {t.logical_id: (t.title, t.estimated_minutes, t.priority, t.depends_on) for t in members[0].tasks}
        for other in members[1:]:
            other_evs = {e.logical_id: (e.title, e.start_hhmm, e.end_hhmm, e.pinned) for e in other.events}
            other_tasks = {t.logical_id: (t.title, t.estimated_minutes, t.priority, t.depends_on) for t in other.tasks}
            if other_evs != base_evs or other_tasks != base_tasks:
                errors.append(f"Permutation group {pg}: {other.scenario_id} is not isomorphic to {members[0].scenario_id}")

    return {
        "valid": len(errors) == 0,
        "total_scenarios": len(SCENARIOS),
        "dev_count": len(dev),
        "heldout_count": len(ho),
        "permutation_groups": {k: [m.scenario_id for m in v] for k, v in perm_groups.items()},
        "errors": errors,
    }
