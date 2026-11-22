export const TOKEN_KEY = "timeportal_owner_token";

export function getToken(): string {
  return localStorage.getItem(TOKEN_KEY) || "";
}

export function setToken(token: string): void {
  localStorage.setItem(TOKEN_KEY, token.trim());
}

export async function apiFetch<T>(path: string, init: RequestInit = {}): Promise<T> {
  const token = getToken();
  const headers = new Headers(init.headers);
  if (token) {
    headers.set("Authorization", `Bearer ${token}`);
  }
  if (init.body && !(init.body instanceof FormData) && !headers.has("Content-Type")) {
    headers.set("Content-Type", "application/json");
  }
  const resp = await fetch(path, { ...init, headers });
  const data = await resp.json().catch(() => ({}));
  if (!resp.ok) {
    throw new Error(data.detail || `API 錯誤 (${resp.status})`);
  }
  return data as T;
}

export interface DashboardBlock {
  start: string;
  end: string;
  category: string;
  color: string;
}

export interface EventItem {
  id: number;
  category_id: number;
  category_name: string;
  category_color: string;
  allow_reschedule: boolean;
  title: string;
  location: string | null;
  start_at: string;
  end_at: string;
  pinned: boolean;
  status: "active" | "conflict";
  energy_level: "high" | "medium" | "low";
  project_task_id: number | null;
}

export interface CategoryItem {
  id: number;
  name: string;
  color: string;
  pinned: boolean;
  allow_reschedule: boolean;
}

export interface ProjectTask {
  id: number;
  project_id: number;
  title: string;
  estimated_minutes: number;
  actual_minutes: number | null;
  energy_level: "high" | "medium" | "low";
  priority: number;
  depends_on_task_id: number | null;
  deadline_at: string | null;
  status: string;
  scheduled_event_id: number | null;
  scheduled_start: string | null;
  scheduled_end: string | null;
}

export interface ProjectItem {
  id: number;
  name: string;
  description: string;
  deadline_at: string | null;
  status: string;
  tasks: ProjectTask[];
}

export interface RiskAlert {
  task_id: number;
  task_title: string;
  project_id: number;
  project_name: string;
  severity: "high" | "medium";
  reason: string;
  downstream_impacted: string[];
  suggested_actions: string[];
}

export interface SolveResult {
  solved: boolean;
  guard_passed: boolean;
  solve_ms: number;
  snapshot_id: number | null;
  duration_multiplier: number;
  buffers: Record<string, number>;
  energy_curve: {
    energy_score: number;
    fatigue_level: string;
    recovery_break_minutes: number;
    hourly_curve: Record<string, number>;
    summary: string;
    is_fallback: boolean;
  };
  moves: Array<{
    event_id: number;
    title: string;
    old_start: string;
    old_end: string;
    new_start: string;
    new_end: string;
  }>;
  conflicts: Array<{ event_id: number; title: string }>;
  scheduled_tasks: Array<{
    task_id: number;
    title: string;
    status: string;
    start_at: string | null;
    end_at: string | null;
    reason: string;
  }>;
  risk_alerts: RiskAlert[];
}

export interface SnapshotItem {
  id: number;
  parent_id: number | null;
  kind: string;
  message: string;
  restored_from: number | null;
  created_at: string;
}

export interface ContextResponse {
  context: {
    weather?: { status?: string; location?: string; condition?: string; rain_prob?: number; min_temp_c?: number; max_temp_c?: number };
    traffic?: { status?: string; origin?: string; destination?: string; delay_minutes?: number; duration_minutes?: number };
    health?: { status?: string; sleep_hours?: number; hrv_ms?: number; resting_hr?: number; steps_today?: number; subjective_energy?: number };
  };
  energy_curve: SolveResult["energy_curve"];
  habit_profile: {
    sample_count: number;
    duration_multiplier: number;
    move_count: number;
    chronotype: string;
  };
  memory_provider: string;
}

export interface MemoryItem {
  namespace: string;
  key: string;
  content: string;
  metadata: Record<string, unknown>;
  updated_at: string;
}

export interface SuggestionItem {
  id: number;
  body: string;
  status: string;
  created_at: string;
}
