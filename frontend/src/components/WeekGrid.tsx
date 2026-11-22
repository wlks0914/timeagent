import type { DashboardBlock } from "../api";

/**
 * 7×24 隱私安全儀表板：
 * /api/dashboard 回傳的資料結構本身完全不含行程名稱，僅顯示類型顏色與時間區塊。
 */
export function WeekGrid({ blocks, weekStart }: { blocks: DashboardBlock[]; weekStart: Date }) {
  const HOUR = 3_600_000;
  const days = Array.from({ length: 7 }, (_, i) => new Date(weekStart.getTime() + i * 24 * HOUR));

  const at = (day: Date, h: number) => {
    const from = day.getTime() + h * HOUR;
    const to = from + HOUR;
    return blocks.find((b) => new Date(b.start).getTime() < to && new Date(b.end).getTime() > from);
  };

  return (
    <div className="week-grid-wrap">
      <table className="week-grid">
        <thead>
          <tr>
            <th>時段</th>
            {days.map((d) => (
              <th key={d.toISOString()}>
                {d.toLocaleDateString("zh-TW", { month: "numeric", day: "numeric", weekday: "short" })}
              </th>
            ))}
          </tr>
        </thead>
        <tbody>
          {Array.from({ length: 17 }, (_, idx) => idx + 7).map((h) => (
            <tr key={h}>
              <th>{String(h).padStart(2, "0")}:00</th>
              {days.map((d) => {
                const b = at(d, h);
                return (
                  <td
                    key={d.toISOString()}
                    title={b ? `${b.category}（隱私模式不顯示標題）` : "空檔"}
                    style={{
                      background: b ? b.color : "transparent",
                      color: b ? "#fff" : "transparent",
                      fontWeight: 600,
                    }}
                  >
                    {b ? b.category : ""}
                  </td>
                );
              })}
            </tr>
          ))}
        </tbody>
      </table>
    </div>
  );
}
