import { useEffect, useState } from "react";
import {
  apiFetch,
  getToken,
  setToken,
  type CategoryItem,
  type ContextResponse,
  type DashboardBlock,
  type EventItem,
  type MemoryItem,
  type ProjectItem,
  type SnapshotItem,
  type SolveResult,
  type SuggestionItem,
} from "./api";
import { WeekGrid } from "./components/WeekGrid";

type Tab = "schedule" | "pm" | "ingest" | "context";

function fmtTime(iso: string | null): string {
  if (!iso) return "—";
  return new Date(iso).toLocaleString("zh-TW", {
    month: "numeric",
    day: "numeric",
    hour: "2-digit",
    minute: "2-digit",
    hour12: false,
  });
}

export function App() {
  const [tokenInput, setTokenInput] = useState(getToken());
  const [authed, setAuthed] = useState(Boolean(getToken()));
  const [tab, setTab] = useState<Tab>("schedule");
  const [busyMsg, setBusyMsg] = useState<string>("");
  const [errorMsg, setErrorMsg] = useState<string>("");

  const [blocks, setBlocks] = useState<DashboardBlock[]>([]);
  const [events, setEvents] = useState<EventItem[]>([]);
  const [categories, setCategories] = useState<CategoryItem[]>([]);
  const [projects, setProjects] = useState<ProjectItem[]>([]);
  const [snapshots, setSnapshots] = useState<SnapshotItem[]>([]);
  const [ctxData, setCtxData] = useState<ContextResponse | null>(null);
  const [memories, setMemories] = useState<MemoryItem[]>([]);
  const [memoryProvider, setMemoryProvider] = useState("lite");
  const [suggestions, setSuggestions] = useState<SuggestionItem[]>([]);
  const [solveResult, setSolveResult] = useState<SolveResult | null>(null);
  const [freeBusyText, setFreeBusyText] = useState("");

  // 行程新增表單
  const [newTitle, setNewTitle] = useState("");
  const [newStart, setNewStart] = useState("");
  const [newEnd, setNewEnd] = useState("");
  const [newLocation, setNewLocation] = useState("");
  const [newCatId, setNewCatId] = useState<number>(0);

  // PM 表單
  const [projName, setProjName] = useState("");
  const [projGoal, setProjGoal] = useState("");

  // 多模態輸入
  const [draftText, setDraftText] = useState("明天下午兩點到三點跟老師討論專題");
  const [draftJob, setDraftJob] = useState<Record<string, unknown> | null>(null);

  // 健康模擬滑桿
  const [simSleep, setSimSleep] = useState(5.0);
  const [simHrv, setSimHrv] = useState(28);
  const [simEnergy, setSimEnergy] = useState(2);

  // 記憶輸入
  const [memKey, setMemKey] = useState("morning_focus");
  const [memContent, setMemContent] = useState("上午 09:00–12:00 頭腦最清醒，優先安排高耗能研究與程式開發。");

  const weekStart = new Date();
  weekStart.setHours(0, 0, 0, 0);

  async function refreshAll() {
    if (!getToken()) return;
    try {
      setErrorMsg("");
      const [b, ev, cats, projs, snaps, ctx, mem, sugg] = await Promise.all([
        apiFetch<DashboardBlock[]>("/api/dashboard"),
        apiFetch<EventItem[]>("/api/events?days=7"),
        apiFetch<CategoryItem[]>("/api/categories"),
        apiFetch<ProjectItem[]>("/api/projects"),
        apiFetch<SnapshotItem[]>("/api/snapshots"),
        apiFetch<ContextResponse>("/api/context"),
        apiFetch<{ provider: string; items: MemoryItem[] }>("/api/memory"),
        apiFetch<SuggestionItem[]>("/api/suggestions"),
      ]);
      setBlocks(b);
      setEvents(ev);
      setCategories(cats);
      if (cats.length && !newCatId) setNewCatId(cats[0].id);
      setProjects(projs);
      setSnapshots(snaps);
      setCtxData(ctx);
      setMemories(mem.items);
      setMemoryProvider(mem.provider);
      setSuggestions(sugg);
      setAuthed(true);
    } catch (e) {
      setErrorMsg(e instanceof Error ? e.message : "載入失敗");
    }
  }

  useEffect(() => {
    if (getToken()) {
      void refreshAll();
    }
  }, []);

  async function runAction(label: string, fn: () => Promise<void>) {
    try {
      setErrorMsg("");
      setBusyMsg(label);
      await fn();
      await refreshAll();
    } catch (e) {
      setErrorMsg(e instanceof Error ? e.message : "操作失敗");
    } finally {
      setBusyMsg("");
    }
  }

  function handleLogin(tok: string) {
    setToken(tok);
    setTokenInput(tok);
    setAuthed(true);
    void refreshAll();
  }

  const w = ctxData?.context.weather;
  const tr = ctxData?.context.traffic;
  const ec = ctxData?.energy_curve;
  const hp = ctxData?.habit_profile;

  return (
    <>
      <header className="topbar">
        <div className="topbar-title">
          <h1>TimeAgent 時間代理人 — 情境感知 × PM 工作夥伴</h1>
          <p>Google OR-Tools CP-SAT 確定性求解 ＋ Guard 零刪除保證 ＋ 跨 Harness MCP/Skills 核心</p>
        </div>
        <div className="topbar-actions">
          <a className="btn secondary" href="/settings">
            ⚙️ AI 模型清單 (/settings)
          </a>
          <a className="btn secondary" href="/docs" target="_blank" rel="noreferrer">
            📘 OpenAPI 文件
          </a>
        </div>
      </header>

      <main className="container">
        {!authed && (
          <section className="card">
            <h2>登入本人實例（Owner Token）</h2>
            <p style={{ color: "var(--muted)", fontSize: "0.9rem" }}>
              請輸入 <code>.env</code> 設定的 <code>TP_OWNER_TOKEN</code>；若為本機開發測試，可直接點擊「使用預設開發 Token」。
            </p>
            <div className="row">
              <input
                type="password"
                value={tokenInput}
                onChange={(e) => setTokenInput(e.target.value)}
                placeholder="輸入 TP_OWNER_TOKEN"
                style={{ minWidth: 260 }}
              />
              <button onClick={() => handleLogin(tokenInput)}>連線載入</button>
              <button className="secondary" onClick={() => handleLogin("dev-owner-token-change-me")}>
                使用預設開發 Token
              </button>
            </div>
          </section>
        )}

        {errorMsg && (
          <div className="alert-box">
            <strong>發生錯誤：</strong> {errorMsg}
            {errorMsg.includes("401") && (
              <div style={{ marginTop: 6 }}>
                <button className="secondary" onClick={() => setAuthed(false)}>
                  重新輸入 Token
                </button>
              </div>
            )}
          </div>
        )}

        {authed && (
          <>
            {/* 頂部即時外部感知與精力狀態列 */}
            <section className="status-strip">
              <div className="pill-card">
                <div className="pill-label">氣象署 CWA 天氣</div>
                <div className="pill-val">
                  {w?.status === "ok" ? `${w.location ?? ""} ${w.condition ?? ""} (${w.rain_prob ?? 0}%)` : "unknown（安全降級）"}
                </div>
                <div className="pill-sub">降雨 ≥ 70% 自動對外出行程加 10 分緩衝</div>
              </div>
              <div className="pill-card">
                <div className="pill-label">Google Routes 即時路況</div>
                <div className="pill-val">
                  {tr?.status === "ok" ? `延誤 +${tr.delay_minutes ?? 0} 分鐘` : "unknown（安全降級）"}
                </div>
                <div className="pill-sub">
                  {tr?.status === "ok" ? `${tr.origin} → ${tr.destination}（${tr.duration_minutes} 分）` : "失效時加 0 分鐘緩衝"}
                </div>
              </div>
              <div className="pill-card">
                <div className="pill-label">Apple Watch 精力曲線</div>
                <div className="pill-val">
                  {ec ? `${ec.energy_score} / 100（疲勞：${ec.fatigue_level}）` : "尚無資料"}
                </div>
                <div className="pill-sub">
                  {ec?.recovery_break_minutes ? `高耗能後強制插入 ${ec.recovery_break_minutes} 分恢復空檔` : "正常體力，不額外插緩衝"}
                </div>
              </div>
              <div className="pill-card">
                <div className="pill-label">記憶與習慣校準（{memoryProvider}）</div>
                <div className="pill-val">工時係數 {hp?.duration_multiplier ?? 1.0}x</div>
                <div className="pill-sub">樣本 {hp?.sample_count ?? 0} 筆 · 節律 {hp?.chronotype ?? "balanced"}</div>
              </div>
            </section>

            {/* 一鍵 Demo 與重排控制列 */}
            <section className="demo-bar">
              <div className="row">
                <button onClick={() => void runAction("載入示範資料中…", () => apiFetch("/api/demo/seed", { method: "POST" }))}>
                  1. 載入競賽示範資料
                </button>
                <button
                  className="warn"
                  onClick={() =>
                    void runAction("模擬暴雨塞車＋低睡眠中…", () =>
                      apiFetch("/api/context/simulate", {
                        method: "POST",
                        body: JSON.stringify({ scenario: "storm_low_sleep" }),
                      })
                    )
                  }
                >
                  2. 模擬突發：暴雨90%＋塞車25m＋只睡4.5h
                </button>
                <button
                  className="secondary"
                  onClick={() =>
                    void runAction("恢復晴天睡飽情境…", () =>
                      apiFetch("/api/context/simulate", {
                        method: "POST",
                        body: JSON.stringify({ scenario: "sunny_well_rested" }),
                      })
                    )
                  }
                >
                  恢復晴天睡飽
                </button>
                <button
                  className="secondary"
                  onClick={() => void runAction("同步真實 CWA / Google API…", () => apiFetch("/api/context/sync", { method: "POST" }))}
                >
                  同步真實外部 API
                </button>
              </div>
              <div className="row">
                {busyMsg && <span className="badge warn">{busyMsg}</span>}
                <button
                  onClick={() =>
                    void runAction("CP-SAT 聯合求解中…", async () => {
                      const res = await apiFetch<SolveResult>("/api/schedule/solve", {
                        method: "POST",
                        body: JSON.stringify({ horizon_days: 3, apply: true }),
                      });
                      setSolveResult(res);
                    })
                  }
                >
                  ⚡ 3. 執行 CP-SAT 智慧重排＋風險檢查
                </button>
              </div>
            </section>

            {/* 分頁導覽 */}
            <nav className="tabs">
              <button className={`tab-btn ${tab === "schedule" ? "active" : ""}`} onClick={() => setTab("schedule")}>
                📅 時間軸、重排與 Git 快照
              </button>
              <button className={`tab-btn ${tab === "pm" ? "active" : ""}`} onClick={() => setTab("pm")}>
                🤝 PM 工作夥伴與風險預警 {solveResult?.risk_alerts.length ? `(${solveResult.risk_alerts.length})` : ""}
              </button>
              <button className={`tab-btn ${tab === "ingest" ? "active" : ""}`} onClick={() => setTab("ingest")}>
                🎙️ 多模態輸入 & 空忙查詢
              </button>
              <button className={`tab-btn ${tab === "context" ? "active" : ""}`} onClick={() => setTab("context")}>
                ❤️ 健康精力曲線 & 記憶系統
              </button>
            </nav>

            {/* TAB 1 */}
            {tab === "schedule" && (
              <div className="grid-2">
                <section className="card">
                  <h2>7×24 隱私安全儀表板（結構上不含行程名稱）</h2>
                  <p style={{ color: "var(--muted)", fontSize: "0.84rem", marginTop: 0 }}>
                    此區塊資料直接來自 <code>/api/dashboard</code>，回傳 JSON 本身無 <code>title</code> 欄位，保證對外不洩漏細節。
                  </p>
                  <WeekGrid blocks={blocks} weekStart={weekStart} />

                  {solveResult && (
                    <div style={{ marginTop: 14 }}>
                      <h3>最近一次 CP-SAT 求解結果（{solveResult.solve_ms} ms）</h3>
                      <div className="row" style={{ marginBottom: 8 }}>
                        <span className="badge ok">Guard：{solveResult.guard_passed ? "通過（0 刪除）" : "已攔截"}</span>
                        <span className="badge">移動 {solveResult.moves.length} 筆</span>
                        <span className={solveResult.conflicts.length ? "badge danger" : "badge"}>
                          衝突 {solveResult.conflicts.length} 筆
                        </span>
                        {solveResult.snapshot_id && <span className="badge">快照 #{solveResult.snapshot_id}</span>}
                      </div>
                      {solveResult.moves.map((m) => (
                        <div key={m.event_id} className="list-item">
                          <div>
                            <strong>{m.title}</strong>
                            <div style={{ fontSize: "0.8rem", color: "var(--muted)" }}>
                              {fmtTime(m.old_start)} → <strong>{fmtTime(m.new_start)}</strong>
                            </div>
                          </div>
                          <span className="badge">已避開衝突</span>
                        </div>
                      ))}
                    </div>
                  )}
                </section>

                <section className="card">
                  <h2>本人行程明細（釘選保護與手動管理）</h2>
                  <div className="row" style={{ marginBottom: 10 }}>
                    <input placeholder="行程名稱" value={newTitle} onChange={(e) => setNewTitle(e.target.value)} />
                    <select value={newCatId} onChange={(e) => setNewCatId(Number(e.target.value))}>
                      {categories.map((c) => (
                        <option key={c.id} value={c.id}>
                          {c.name}
                        </option>
                      ))}
                    </select>
                    <input type="datetime-local" value={newStart} onChange={(e) => setNewStart(e.target.value)} />
                    <input type="datetime-local" value={newEnd} onChange={(e) => setNewEnd(e.target.value)} />
                    <input placeholder="地點（選填，將計入通勤緩衝）" value={newLocation} onChange={(e) => setNewLocation(e.target.value)} />
                    <button
                      onClick={() => {
                        if (!newTitle || !newStart || !newEnd || !newCatId) return;
                        void runAction("新增行程中…", () =>
                          apiFetch("/api/events", {
                            method: "POST",
                            body: JSON.stringify({
                              category_id: newCatId,
                              title: newTitle,
                              start_at: new Date(newStart).toISOString(),
                              end_at: new Date(newEnd).toISOString(),
                              location: newLocation || null,
                            }),
                          })
                        );
                        setNewTitle("");
                      }}
                    >
                      ＋ 新增
                    </button>
                  </div>

                  {events.map((e) => (
                    <div key={e.id} className={`list-item ${e.status === "conflict" ? "conflict" : ""}`}>
                      <div>
                        <span className="badge" style={{ background: e.category_color, color: "#fff", marginRight: 6 }}>
                          {e.category_name}
                        </span>
                        <strong>{e.title}</strong>
                        {e.pinned && <span className="badge warn" style={{ marginLeft: 6 }}>📌 已釘選</span>}
                        {!e.allow_reschedule && <span className="badge" style={{ marginLeft: 6 }}>🔒 未授權重排</span>}
                        {e.status === "conflict" && <span className="badge danger" style={{ marginLeft: 6 }}>⚠️ 衝突保留</span>}
                        <div style={{ fontSize: "0.8rem", color: "var(--muted)", marginTop: 2 }}>
                          {fmtTime(e.start_at)} ～ {fmtTime(e.end_at)} {e.location ? `｜📍 ${e.location}` : ""}
                        </div>
                      </div>
                      <div className="row">
                        <button
                          className="secondary"
                          onClick={() =>
                            void runAction("切換釘選…", () =>
                              apiFetch(`/api/events/${e.id}/pin?pinned=${!e.pinned}`, { method: "POST" })
                            )
                          }
                        >
                          {e.pinned ? "取消釘選" : "📌 釘選"}
                        </button>
                        <button
                          className="danger"
                          onClick={() =>
                            void runAction("刪除行程…", () => apiFetch(`/api/events/${e.id}`, { method: "DELETE" }))
                          }
                        >
                          刪
                        </button>
                      </div>
                    </div>
                  ))}

                  <h3 style={{ marginTop: 18 }}>Git 式版本快照（一鍵恢復／撤銷）</h3>
                  {snapshots.slice(0, 6).map((s) => (
                    <div key={s.id} className="list-item">
                      <div>
                        <strong>#{s.id}</strong> [{s.kind}] {s.message}
                        <div style={{ fontSize: "0.76rem", color: "var(--muted)" }}>{fmtTime(s.created_at)}</div>
                      </div>
                      <button
                        className="secondary"
                        onClick={() =>
                          void runAction(`恢復快照 #${s.id}…`, () =>
                            apiFetch(`/api/snapshots/${s.id}/restore`, { method: "POST" })
                          )
                        }
                      >
                        ↩️ 恢復此版本
                      </button>
                    </div>
                  ))}
                </section>
              </div>
            )}

            {/* TAB 2 */}
            {tab === "pm" && (
              <div className="grid-2">
                <section className="card">
                  <h2>⚠️ 專案連鎖風險預警（Cascade Risk Alerts）</h2>
                  {(!solveResult || solveResult.risk_alerts.length === 0) ? (
                    <p style={{ color: "var(--muted)" }}>
                      目前無風險預警。試著點擊上方「模擬突發：暴雨90%＋塞車25m＋只睡4.5h」後再執行「CP-SAT 智慧重排」，觀察下游專案任務受波及的連鎖預警！
                    </p>
                  ) : (
                    solveResult.risk_alerts.map((a) => (
                      <div key={a.task_id} className={`alert-box ${a.severity === "medium" ? "medium" : ""}`}>
                        <div>
                          <span className="badge danger">{a.severity === "high" ? "高風險" : "中風險"}</span>{" "}
                          <strong>
                            [{a.project_name}] {a.task_title}
                          </strong>
                        </div>
                        <p style={{ margin: "6px 0", fontSize: "0.88rem" }}>{a.reason}</p>
                        {a.downstream_impacted.length > 0 && (
                          <div style={{ fontSize: "0.84rem", marginBottom: 4 }}>
                            <strong>下游連帶受阻任務：</strong> {a.downstream_impacted.join(" → ")}
                          </div>
                        )}
                        <ul style={{ margin: "4px 0 0 18px", padding: 0, fontSize: "0.84rem" }}>
                          {a.suggested_actions.map((act, idx) => (
                            <li key={idx}>{act}</li>
                          ))}
                        </ul>
                      </div>
                    ))
                  )}

                  <h3 style={{ marginTop: 16 }}>建立專案並自動拆解 WBS（DAG 相依鏈）</h3>
                  <div className="row">
                    <input placeholder="專案名稱" value={projName} onChange={(e) => setProjName(e.target.value)} />
                    <input placeholder="目標描述（例如：期末系統發表）" value={projGoal} onChange={(e) => setProjGoal(e.target.value)} style={{ flex: 1 }} />
                    <button
                      onClick={() => {
                        if (!projName || !projGoal) return;
                        void runAction("建立專案與 WBS 中…", async () => {
                          const p = await apiFetch<{ id: number }>("/api/projects", {
                            method: "POST",
                            body: JSON.stringify({ name: projName, description: projGoal }),
                          });
                          await apiFetch(`/api/projects/${p.id}/decompose`, {
                            method: "POST",
                            body: JSON.stringify({ goal_text: projGoal }),
                          });
                          setProjName("");
                          setProjGoal("");
                        });
                      }}
                    >
                      ✨ 拆解 WBS
                    </button>
                  </div>
                </section>

                <section className="card">
                  <h2>專案 WBS 子任務清單（已自動套用習慣工時 {hp?.duration_multiplier ?? 1}x）</h2>
                  {projects.map((p) => (
                    <div key={p.id} style={{ marginBottom: 16 }}>
                      <h3 style={{ margin: "4px 0 8px" }}>
                        📁 {p.name}{" "}
                        {p.deadline_at && <span className="badge">截止 {fmtTime(p.deadline_at)}</span>}
                      </h3>
                      <table className="data-tbl">
                        <thead>
                          <tr>
                            <th>任務</th>
                            <th>預估</th>
                            <th>精力</th>
                            <th>狀態 / 排程</th>
                            <th>回報完成</th>
                          </tr>
                        </thead>
                        <tbody>
                          {p.tasks.map((t) => (
                            <tr key={t.id}>
                              <td>
                                <strong>{t.title}</strong>
                                {t.depends_on_task_id && (
                                  <div style={{ fontSize: "0.74rem", color: "var(--muted)" }}>
                                    前置任務 #{t.depends_on_task_id}
                                  </div>
                                )}
                              </td>
                              <td>{t.estimated_minutes}m</td>
                              <td>
                                <span className="badge">{t.energy_level}</span>
                              </td>
                              <td>
                                <span
                                  className={`badge ${
                                    t.status === "at_risk" ? "danger" : t.status === "done" || t.status === "scheduled" ? "ok" : ""
                                  }`}
                                >
                                  {t.status}
                                </span>
                                {t.scheduled_start && (
                                  <div style={{ fontSize: "0.75rem", color: "var(--muted)" }}>{fmtTime(t.scheduled_start)}</div>
                                )}
                              </td>
                              <td>
                                {t.status !== "done" && (
                                  <button
                                    className="secondary"
                                    onClick={() =>
                                      void runAction("回報實際耗時並蒸餾習慣…", () =>
                                        apiFetch(`/api/projects/tasks/${t.id}`, {
                                          method: "PATCH",
                                          body: JSON.stringify({ status: "done", actual_minutes: Math.round(t.estimated_minutes * 1.25) }),
                                        })
                                      )
                                    }
                                  >
                                    ✓ 完成(實測1.25x)
                                  </button>
                                )}
                              </td>
                            </tr>
                          ))}
                        </tbody>
                      </table>
                    </div>
                  ))}
                </section>
              </div>
            )}

            {/* TAB 3 */}
            {tab === "ingest" && (
              <div className="grid-2">
                <section className="card">
                  <h2>多模態行程解析（需於 /settings 配置 Azure 或 Gemini 模型）</h2>
                  <textarea
                    rows={3}
                    value={draftText}
                    onChange={(e) => setDraftText(e.target.value)}
                    style={{ width: "100%", marginBottom: 8 }}
                  />
                  <div className="row">
                    <button
                      onClick={() =>
                        void runAction("呼叫模型解析文字草稿…", async () => {
                          const res = await apiFetch<Record<string, unknown>>("/api/ingest/text", {
                            method: "POST",
                            body: JSON.stringify({ text: draftText }),
                          });
                          setDraftJob(res);
                        })
                      }
                    >
                      📝 解析文字成草稿
                    </button>
                    <label className="btn secondary" style={{ cursor: "pointer" }}>
                      🖼️ 上傳截圖解析
                      <input
                        type="file"
                        accept="image/*"
                        hidden
                        onChange={(e) => {
                          const f = e.target.files?.[0];
                          if (!f) return;
                          const fd = new FormData();
                          fd.append("file", f);
                          void runAction("上傳截圖解析中…", async () => {
                            const res = await apiFetch<Record<string, unknown>>("/api/ingest/image", {
                              method: "POST",
                              body: fd,
                            });
                            setDraftJob(res);
                          });
                        }}
                      />
                    </label>
                  </div>
                  {draftJob && (
                    <pre style={{ background: "#f7f9fc", padding: 12, borderRadius: 8, overflow: "auto", fontSize: "0.8rem", marginTop: 12 }}>
                      {JSON.stringify(draftJob, null, 2)}
                    </pre>
                  )}
                </section>

                <section className="card">
                  <h2>隱私安全「空／忙文字清單」（可貼給他人或 Agent）</h2>
                  <button
                    onClick={() =>
                      void runAction("產生空忙文字中…", async () => {
                        const res = await apiFetch<{ text: string }>("/api/freebusy?days=7&text=true");
                        setFreeBusyText(res.text);
                      })
                    }
                  >
                    產生未來 7 天空忙清單
                  </button>
                  {freeBusyText && (
                    <pre style={{ background: "#f7f9fc", padding: 12, borderRadius: 8, overflow: "auto", fontSize: "0.84rem", marginTop: 12 }}>
                      {freeBusyText}
                    </pre>
                  )}
                </section>
              </div>
            )}

            {/* TAB 4 */}
            {tab === "context" && (
              <div className="grid-2">
                <section className="card">
                  <h2>Apple Watch 精力曲線 & Webhook 模擬測試</h2>
                  <p style={{ fontSize: "0.86rem", color: "var(--muted)", marginTop: 0 }}>{ec?.summary}</p>
                  <div className="energy-bars">
                    {Array.from({ length: 24 }, (_, h) => {
                      const val = ec?.hourly_curve?.[String(h)] ?? 2;
                      const bg = val === 3 ? "#1e4e86" : val === 2 ? "#6996c8" : "#d0d8e6";
                      return (
                        <div key={h} className="energy-bar-col" title={`${h}:00 精力等級 ${val}/3`}>
                          <div className="energy-bar" style={{ height: `${val * 30}%`, background: bg }} />
                          <span className="energy-hr">{h % 3 === 0 ? h : ""}</span>
                        </div>
                      );
                    })}
                  </div>

                  <h3 style={{ marginTop: 18 }}>模擬 iPhone 捷徑送出健康數據（呼叫真實 <code>/api/webhooks/health</code>）</h3>
                  <div style={{ display: "grid", gap: 8 }}>
                    <label className="row">
                      <span>睡眠時數（{simSleep} 小時）</span>
                      <input type="range" min={3} max={10} step={0.5} value={simSleep} onChange={(e) => setSimSleep(Number(e.target.value))} />
                    </label>
                    <label className="row">
                      <span>HRV（{simHrv} ms）</span>
                      <input type="range" min={15} max={85} step={1} value={simHrv} onChange={(e) => setSimHrv(Number(e.target.value))} />
                    </label>
                    <label className="row">
                      <span>主觀精神（{simEnergy} / 5）</span>
                      <input type="range" min={1} max={5} step={1} value={simEnergy} onChange={(e) => setSimEnergy(Number(e.target.value))} />
                    </label>
                    <button
                      onClick={() =>
                        void runAction("送出健康 Webhook 更新精力曲線…", () =>
                          apiFetch("/api/webhooks/health", {
                            method: "POST",
                            body: JSON.stringify({
                              sleep_hours: simSleep,
                              hrv_ms: simHrv,
                              subjective_energy: simEnergy,
                              source_device: "pwa_simulator",
                            }),
                          })
                        )
                      }
                    >
                      ❤️ 送出健康數據並更新曲線
                    </button>
                  </div>
                </section>

                <section className="card">
                  <h2>可審計記憶系統（目前引擎：{memoryProvider}）</h2>
                  <div className="row" style={{ marginBottom: 10 }}>
                    <input placeholder="記憶 Key" value={memKey} onChange={(e) => setMemKey(e.target.value)} />
                    <input placeholder="偏好內容" value={memContent} onChange={(e) => setMemContent(e.target.value)} style={{ flex: 1 }} />
                    <button
                      onClick={() =>
                        void runAction("寫入記憶…", () =>
                          apiFetch("/api/memory", {
                            method: "POST",
                            body: JSON.stringify({ namespace: "preferences", key: memKey, content: memContent }),
                          })
                        )
                      }
                    >
                      寫入偏好
                    </button>
                  </div>
                  {memories.map((m) => (
                    <div key={`${m.namespace}:${m.key}`} className="list-item">
                      <div>
                        <span className="badge">{m.namespace}</span> <strong>{m.key}</strong>
                        <div style={{ fontSize: "0.84rem", marginTop: 3 }}>{m.content}</div>
                      </div>
                    </div>
                  ))}

                  <h3 style={{ marginTop: 16 }}>個人化建議（只通知，絕不自動改行程）</h3>
                  {suggestions.map((sg) => (
                    <div key={sg.id} className="list-item">
                      <div>
                        <div>{sg.body}</div>
                        <span className="badge">{sg.status}</span>
                      </div>
                      {sg.status === "notified" && (
                        <div className="row">
                          <button
                            className="secondary"
                            onClick={() =>
                              void runAction("採納建議…", () =>
                                apiFetch(`/api/suggestions/${sg.id}/respond?status=accepted`, { method: "POST" })
                              )
                            }
                          >
                            採納
                          </button>
                          <button
                            className="secondary"
                            onClick={() =>
                              void runAction("忽略建議…", () =>
                                apiFetch(`/api/suggestions/${sg.id}/respond?status=dismissed`, { method: "POST" })
                              )
                            }
                          >
                            忽略
                          </button>
                        </div>
                      )}
                    </div>
                  ))}
                </section>
              </div>
            )}
          </>
        )}
      </main>
    </>
  );
}
