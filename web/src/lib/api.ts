// Typed calls to the BudgetWise v2 API. Every number shown in the app comes from these.

export type Option = {
  amount: number | null;
  percent?: number;
  every_days: number | null;
  label: string;
  finish: string;
  finish_text: string;
};

export type Goal = {
  id: string;
  name: string;
  why: string | null;
  target: number;
  saved: number;
  remaining: number;
  percent: number;
  deadline: string | null;
  deadline_text: string | null;
  days_left: number | null;
  pace: { window_days: number; added: number; deposits: number; per_day: number; per_week: number };
  forecast: string | null;
  forecast_text: string | null;
  state: "done" | "not_started" | "past_deadline" | "behind" | "on_track" | "moving";
  created: string;
  options: Option[];
  boost: { extra_per_week: number; days_sooner: number; new_finish_text: string } | null;
};

export type Insight = {
  id: string;
  severity: "high" | "medium" | "good" | "low";
  icon: string;
  title: string;
  detail: string;
  numbers: Record<string, unknown>;
  idea: { type: string; category: string; percent: number; per_week: number; days_sooner: number | null } | null;
};

export type Action = { label: string; action?: "fund" | "log" | "retry"; to?: string; amount?: number; text?: string };

export type Daily =
  | { kind: "question"; date: string; day_text: string; title: string; message: string }
  | { kind: "advice"; pending: true }
  | { kind: "advice"; pending?: false; title: string; message: string; action: Action | null; source: string; focus?: string };

export type Entry = {
  id: string;
  kind: "spend" | "income" | "fund";
  date: string;
  amount: number;
  title: string;
  category: string;
  note?: string | null;
  payment?: string;
  source: string;
};

export type Week = {
  start: string;
  spent: number;
  added_to_fund: number;
  days: { date: string; label: string; amount: number; future: boolean }[];
};

export type Cat = { id: string; label: string; amount: number; share: number; flexible: boolean };

export type Home = {
  goal: Goal | null;
  daily: Daily;
  week: Week;
  quick: { note: string; category: string; amount: number }[];
  insights: Insight[];
  recent: Entry[];
  spending: { per_week: number | null; range_text: string; entries: number; enough: boolean; days: number; categories: Cat[] };
};

export type DraftItem = {
  amount: number;
  category: string | null;
  category_label: string | null;
  note: string;
  date: string;
  payment: "account" | "card";
};

export type Draft =
  | { intent: "spend"; items: DraftItem[]; message: string | null }
  | { intent: "income"; amount: number; date: string; note: string }
  | { intent: "fund_add" | "fund_take"; amount: number; date: string }
  | { intent: "goal"; name: string | null; target: number | null; deadline: string | null; needs: string[] }
  | { intent: "unclear"; amount: number; date: string; note: string }
  | { intent: "afford"; amount: number; afford: { text: string; days_later: number | null } }
  | { intent: "question" };

export type ChatReply = {
  type: "text" | "draft";
  text: string;
  source: string;
  draft?: Draft;
  actions: Action[];
  sources?: string[];
  seconds?: number;
};

export type ChatMsg = { id: string; role: "user" | "assistant"; text: string; meta: ChatReply | null; created: string };

export type Spending = {
  start: string;
  end: string;
  days: number;
  shifted: boolean;
  enough: boolean;
  range_text: string;
  entries: number;
  total: number;
  flexible_total: number;
  flexible_per_day: number | null;
  flexible_per_week: number | null;
  categories: Cat[];
  top_flexible: string | null;
  weekend_per_day: number | null;
  weekday_per_day: number | null;
  merchants: { name: string; amount: number; count: number; category: string }[];
  daily: { date: string; amount: number }[];
  subscriptions: { name: string; amount: number; category: string; last: string }[];
  card_payments: number;
  has_card_import: boolean;
};

export type Income = {
  entries: number;
  total?: number;
  per_week: number | null;
  slowest_week: number | null;
  best_week: number | null;
  pattern: string;
  typical_payment: number | null;
  last_date: string | null;
  days_since_last: number | null;
  weeks: number[];
};

export type Import = {
  id: string;
  filename: string;
  kind: "bank" | "card";
  rows: number;
  added: number;
  skipped: number;
  first_date: string;
  last_date: string;
  created: string;
};

export type Review = { summary: string; points: string[]; source: string; date: string } | null;

export type Insights = {
  spending: Spending;
  income: Income;
  insights: Insight[];
  imports: Import[];
  review: Review;
  goal: Goal | null;
};

export type State = {
  today: string;
  has_goal: boolean;
  name: string | null;
  ai: { on: boolean; model: string | null };
  demo: boolean;
  categories: { id: string; label: string }[];
  default_payment: "account" | "card";
};

async function call<T>(path: string, init?: RequestInit): Promise<T> {
  const res = await fetch(`/api${path}`, {
    ...init,
    headers: init?.body instanceof FormData ? init.headers : { "Content-Type": "application/json", ...init?.headers },
  });
  if (!res.ok) {
    let msg = `Something went wrong (${res.status}).`;
    try {
      const j = await res.json();
      if (typeof j.detail === "string") msg = j.detail;
      else if (Array.isArray(j.detail) && j.detail[0]?.msg) msg = String(j.detail[0].msg).replace(/^Value error, /, "");
    } catch {
      /* not JSON */
    }
    throw new Error(msg);
  }
  return res.json();
}

const post = <T,>(path: string, body?: unknown) =>
  call<T>(path, { method: "POST", body: body === undefined ? undefined : JSON.stringify(body) });

export const api = {
  state: () => call<State>("/state"),
  home: () => call<Home>("/home"),
  activity: () => call<{ items: Entry[] }>("/activity"),
  insights: () => call<Insights>("/insights"),
  profile: () => call<any>("/profile"),
  createGoal: (g: { name: string; target: number; deadline: string | null; saved: number; why?: string | null }) =>
    post<{ goal: Goal }>("/goal", g),
  patchGoal: (id: string, g: Record<string, unknown>) =>
    call<{ goal: Goal }>(`/goal/${id}`, { method: "PATCH", body: JSON.stringify(g) }),
  finishGoal: (id: string) => post(`/goal/${id}/finish`),
  fund: (f: { amount: number; direction: "add" | "take"; date?: string; note?: string }) =>
    post<{ id: string; goal: Goal }>("/fund", f),
  spend: (items: { amount: number; category: string; note?: string; date?: string; payment: string }[]) =>
    post<{ ids: string[]; total: number }>("/spending", { items }),
  income: (i: { amount: number; date?: string; note?: string }) => post<{ id: string }>("/income", i),
  remove: (kind: string, id: string) => call<{ kind: string; row: unknown }>(`/entry/${kind}/${id}`, { method: "DELETE" }),
  restore: (kind: string, row: unknown) => post("/entry/restore", { kind, row }),
  read: (text: string) => post<Draft>("/read", { text }),
  chat: (text: string) => post<ChatReply>("/chat", { text }),
  chatHistory: () => call<{ messages: ChatMsg[] }>("/chat"),
  clearChat: () => call("/chat", { method: "DELETE" }),
  dailyAnswer: (answer: "nothing" | "logged" | "skip") => post<Daily>("/daily/answer", { answer }),
  dailyAdvice: (refresh = false) => post<Daily>(`/daily/advice${refresh ? "?refresh=true" : ""}`),
  upload: (file: File, kind: "bank" | "card") => {
    const fd = new FormData();
    fd.append("file", file);
    fd.append("kind", kind);
    return call<{ result: any; review: Review }>("/import", { method: "POST", body: fd });
  },
  review: () => post<{ review: Review }>("/review"),
  whatIf: (category: string, percent: number) =>
    call<{ per_week: number; per_month: number; days_sooner: number | null; new_finish_text: string | null; current_finish_text: string | null; label: string }>(
      `/whatif?category=${category}&percent=${percent}`,
    ),
  settings: (s: { name?: string; default_payment?: string }) =>
    call("/settings", { method: "PATCH", body: JSON.stringify(s) }),
  parseMoney: (text: string) => post<{ amount: number | null; approx: boolean }>("/parse-money", { text }),
  sample: () => post("/sample"),
  reset: () => post("/reset"),
};
