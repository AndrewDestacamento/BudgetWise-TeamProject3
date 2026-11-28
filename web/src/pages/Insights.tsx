import { useEffect, useRef, useState } from "react";
import { useSearchParams } from "react-router-dom";
import { useQuery, useQueryClient } from "@tanstack/react-query";
import { Bar, BarChart, Cell, Pie, PieChart, ResponsiveContainer, Tooltip, XAxis } from "recharts";
import { toast } from "sonner";
import { CreditCard, FileUp, Landmark, RefreshCw, Sparkles, Upload } from "lucide-react";
import { api, type Insights as Data } from "@/lib/api";
import { CatIcon, catInfo } from "@/lib/categories";
import { cn, money, shortDay } from "@/lib/format";
import { Card, Dots, InsightList, Skeleton, useDebounced } from "@/components/ui";

export default function Insights() {
  const { data, isLoading } = useQuery({ queryKey: ["insights"], queryFn: api.insights });
  if (isLoading || !data) return <Skeleton className="h-96" />;
  const sp = data.spending;
  const empty = sp.entries === 0;
  return (
    <div className="space-y-5">
      <div className="flex flex-wrap items-end justify-between gap-3">
        <div>
          <p className="eyebrow">Insights</p>
          <h1 className="text-[1.9rem] font-bold leading-tight">How you spend</h1>
          {!empty && <p className="text-muted">{sp.range_text}{sp.shifted && " (the newest 30 days in your statement)"}</p>}
        </div>
      </div>

      <div className="grid items-start gap-5 lg:grid-cols-12">
        <div className="space-y-5 lg:col-span-8">
          {empty ? (
            <Card title="Nothing to analyze yet">
              <p className="text-muted">Upload a bank or credit card statement (CSV), or log spending for a few days. BudgetWise will show where your money goes and what would help your goal.</p>
            </Card>
          ) : (
            <>
              <Review data={data} />
              <Stats data={data} />
              <Categories data={data} />
              <WhatIf data={data} />
              <DailyChart data={data} />
            </>
          )}
        </div>
        <div className="space-y-5 lg:col-span-4">
          <UploadCard data={data} />
          {!empty && (
            <Card title="What stands out">
              <InsightList items={data.insights.filter((i) => !i.id.startsWith("goal_"))} />
            </Card>
          )}
          {!empty && <Places data={data} />}
          <IncomeCard data={data} />
        </div>
      </div>
    </div>
  );
}

function Review({ data }: { data: Data }) {
  const qc = useQueryClient();
  const [busy, setBusy] = useState(false);
  const r = data.review;
  const asked = useRef(false);
  useEffect(() => {
    // write the first review on its own, so nobody has to find the button
    if (!r && !asked.current && data.insights.some((i) => !i.id.startsWith("goal_") && i.id !== "early")) {
      asked.current = true;
      void refresh();
    }
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [r]);
  const refresh = async () => {
    setBusy(true);
    await api.review();
    await qc.invalidateQueries({ queryKey: ["insights"] });
    setBusy(false);
  };
  return (
    <section className="hero rounded-3xl p-6 shadow-soft sm:p-7">
      <div className="flex items-start justify-between gap-3">
        <p className="eyebrow flex items-center gap-1.5 text-white/60"><Sparkles size={14} /> Spending review</p>
        <button onClick={() => void refresh()} disabled={busy} className="btn h-9 bg-white/10 px-3 text-[0.85rem] text-white hover:bg-white/15">
          {busy ? <Dots /> : <RefreshCw size={15} />} {r ? "Refresh" : "Write my review"}
        </button>
      </div>
      {r ? (
        <>
          <p className="num mt-2 font-display text-[1.3rem] font-semibold leading-snug">{r.summary}</p>
          <ul className="mt-4 space-y-2.5">
            {r.points.map((p, i) => (
              <li key={i} className="num flex gap-3 text-[0.96rem] text-white/85">
                <span className="mt-0.5 grid h-6 w-6 shrink-0 place-items-center rounded-full bg-white/15 text-[0.78rem] font-bold">{i + 1}</span>
                {p}
              </li>
            ))}
          </ul>
          <p className="mt-4 text-[0.78rem] text-white/50">{r.source === "ai" ? "Written by your AI coach from the numbers below. Every amount was checked." : "Written from the numbers below."}</p>
        </>
      ) : (
        <p className="mt-2 text-white/80">Get a short review of your spending, written for your goal.</p>
      )}
    </section>
  );
}

function Stats({ data }: { data: Data }) {
  const sp = data.spending;
  const subs = sp.subscriptions.reduce((s, x) => s + x.amount, 0);
  const early = !sp.enough;
  const tiles = [
    { label: "Everyday spending", value: money(sp.flexible_per_week), sub: "a week, on average" },
    { label: "Per day", value: money(sp.flexible_per_day), sub: "food, gas, shopping, fun" },
    { label: "Weekends", value: money(sp.weekend_per_day), sub: `vs ${money(sp.weekday_per_day)} on weekdays` },
    { label: "Repeating charges", value: money(subs), sub: `${sp.subscriptions.length} found, per month` },
  ];
  return (
    <>
    {early && (
      <p className="rounded-2xl bg-marigold-soft px-4 py-3 text-[0.9rem]">
        <strong>Early numbers:</strong> only {sp.days} day{sp.days === 1 ? "" : "s"} of spending so far, so weekly amounts are rough guesses. They get accurate after about a week.
      </p>
    )}
    <div className="grid grid-cols-2 gap-3 lg:grid-cols-4">
      {tiles.map((t) => (
        <div key={t.label} className="card p-4">
          <p className="text-[0.8rem] font-medium text-muted">{t.label}</p>
          <p className="num mt-1 font-display text-[1.45rem] font-bold leading-tight">{t.value}</p>
          <p className="num text-[0.78rem] text-faint">{t.sub}</p>
        </div>
      ))}
    </div>
    </>
  );
}

function Categories({ data }: { data: Data }) {
  const cats = data.spending.categories;
  return (
    <Card title="Where it went" aside={`${money(data.spending.total)} total`}>
      <div className="grid items-center gap-6 sm:grid-cols-[200px_1fr]">
        <div className="relative mx-auto h-[200px] w-[200px]">
          <ResponsiveContainer>
            <PieChart>
              <Pie data={cats} dataKey="amount" nameKey="label" innerRadius={62} outerRadius={94} paddingAngle={1.5} stroke="none">
                {cats.map((c) => <Cell key={c.id} fill={catInfo(c.id).hue} />)}
              </Pie>
              <Tooltip formatter={(v: number) => money(v)} contentStyle={{ borderRadius: 12, border: "1px solid rgb(var(--line))", background: "rgb(var(--surface))" }} />
            </PieChart>
          </ResponsiveContainer>
          <div className="pointer-events-none absolute inset-0 grid place-items-center text-center">
            <div>
              <p className="text-[0.75rem] text-muted">{data.spending.days} days</p>
              <p className="num font-display text-lg font-bold">{money(data.spending.total, true)}</p>
            </div>
          </div>
        </div>
        <ul className="space-y-2.5">
          {cats.slice(0, 7).map((c) => (
            <li key={c.id} className="flex items-center gap-3">
              <CatIcon id={c.id} size={14} />
              <div className="min-w-0 flex-1">
                <div className="flex justify-between gap-2 text-[0.92rem]">
                  <span className="truncate font-medium">{c.label}</span>
                  <span className="num font-semibold">{money(c.amount)}</span>
                </div>
                <div className="mt-1 h-1.5 overflow-hidden rounded-full bg-sunken">
                  <div className="h-full rounded-full" style={{ width: `${c.share}%`, background: catInfo(c.id).hue }} />
                </div>
              </div>
            </li>
          ))}
        </ul>
      </div>
    </Card>
  );
}

function WhatIf({ data }: { data: Data }) {
  const [params] = useSearchParams();
  const flex = data.spending.categories.filter((c) => c.flexible && c.id !== "other");
  const [cat, setCat] = useState(params.get("whatif") ?? data.spending.top_flexible ?? flex[0]?.id);
  const [pct, setPct] = useState(25);
  const ref = useRef<HTMLDivElement>(null);
  const dp = useDebounced(pct, 150);
  const { data: r } = useQuery({ queryKey: ["whatif", cat, dp], queryFn: () => api.whatIf(cat!, dp), enabled: !!cat });
  useEffect(() => {
    if (params.get("whatif")) ref.current?.scrollIntoView({ behavior: "smooth", block: "center" });
  }, [params]);
  if (!flex.length) return null;
  const g = data.goal;
  return (
    <div ref={ref}>
      <Card title="What if I cut back?" aside="Try it. Nothing changes until you do.">
        <div className="flex flex-wrap gap-2">
          {flex.slice(0, 6).map((c) => (
            <button key={c.id} onClick={() => setCat(c.id)} className={cn("pick py-1.5 pl-1.5", cat === c.id && "pick-on")}>
              <CatIcon id={c.id} size={12} /> {c.label}
            </button>
          ))}
        </div>
        <div className="mt-5 flex items-center gap-4">
          <span className="w-28 text-[0.9rem] font-medium">Cut by <strong className="num text-forest">{pct}%</strong></span>
          <input type="range" min={5} max={75} step={5} value={pct} onChange={(e) => setPct(Number(e.target.value))}
            className="flex-1 accent-[rgb(var(--forest))]" aria-label="Percent to cut" />
        </div>
        {r && (
          <div className="mt-5 grid gap-3 sm:grid-cols-2">
            <div className="rounded-2xl bg-forest-soft p-4">
              <p className="text-[0.82rem] font-medium text-forest">You'd free up</p>
              <p className="num font-display text-[1.6rem] font-bold text-forest">{money(r.per_week)}<span className="text-base font-semibold"> a week</span></p>
              <p className="num text-[0.85rem] text-muted">about {money(r.per_month)} a month</p>
            </div>
            <div className="rounded-2xl bg-marigold-soft p-4">
              <p className="text-[0.82rem] font-medium text-marigold">If it goes to {g?.name ?? "your goal"}</p>
              {r.days_sooner ? (
                <>
                  <p className="num font-display text-[1.6rem] font-bold">{r.days_sooner} days sooner</p>
                  <p className="num text-[0.85rem] text-muted">{r.new_finish_text} instead of {r.current_finish_text}</p>
                </>
              ) : (
                <p className="mt-1 text-[0.9rem] text-muted">Make a few deposits first, then BudgetWise can show how much sooner you'd finish.</p>
              )}
            </div>
          </div>
        )}
      </Card>
    </div>
  );
}

function DailyChart({ data }: { data: Data }) {
  const rows = data.spending.daily.map((d) => ({ ...d, day: shortDay(d.date) }));
  return (
    <Card title="Day by day" aside="Everyday spending, bills not included">
      <div className="h-44">
        <ResponsiveContainer>
          <BarChart data={rows} margin={{ left: 14, right: 14, top: 4, bottom: 0 }}>
            <XAxis dataKey="day" tickLine={false} axisLine={false} interval={6} tick={{ fontSize: 12, fill: "rgb(var(--muted))" }} />
            <Tooltip cursor={{ fill: "rgb(var(--sunken))" }} formatter={(v: number) => [money(v), "Spent"]}
              contentStyle={{ borderRadius: 12, border: "1px solid rgb(var(--line))", background: "rgb(var(--surface))" }} />
            <Bar dataKey="amount" radius={[5, 5, 0, 0]}>
              {rows.map((r) => {
                const wd = new Date(r.date + "T12:00").getDay();
                return <Cell key={r.date} fill={wd === 0 || wd === 6 ? "rgb(var(--marigold))" : "rgb(var(--forest))"} />;
              })}
            </Bar>
          </BarChart>
        </ResponsiveContainer>
      </div>
      <p className="mt-2 flex gap-4 text-[0.8rem] text-muted">
        <span className="flex items-center gap-1.5"><span className="h-2.5 w-2.5 rounded-sm bg-forest" /> Weekday</span>
        <span className="flex items-center gap-1.5"><span className="h-2.5 w-2.5 rounded-sm bg-marigold" /> Weekend</span>
      </p>
    </Card>
  );
}

function UploadCard({ data }: { data: Data }) {
  const qc = useQueryClient();
  const [kind, setKind] = useState<"bank" | "card">("bank");
  const [busy, setBusy] = useState(false);
  const [drag, setDrag] = useState(false);
  const [result, setResult] = useState<any>(null);
  const input = useRef<HTMLInputElement>(null);
  const upload = async (f?: File | null) => {
    if (!f) return;
    setBusy(true);
    setResult(null);
    try {
      const r = await api.upload(f, kind);
      setResult(r.result);
      await qc.invalidateQueries();
      toast.success(`Read ${r.result.rows} rows from ${f.name}`);
    } catch (e) {
      toast.error((e as Error).message);
    } finally {
      setBusy(false);
      if (input.current) input.current.value = "";
    }
  };
  return (
    <Card title="Add a statement" aside={<FileUp size={18} />}>
      <p className="text-[0.9rem] text-muted">Download a CSV from your bank or card website and drop it here. It stays on this computer.</p>
      <div className="mt-4 grid grid-cols-2 gap-1 rounded-xl bg-sunken p-1">
        {(["bank", "card"] as const).map((k) => (
          <button key={k} onClick={() => setKind(k)}
            className={cn("flex items-center justify-center gap-1.5 rounded-lg py-2 text-sm font-semibold text-muted", kind === k && "bg-surface text-ink shadow-sm")}>
            {k === "bank" ? <Landmark size={15} /> : <CreditCard size={15} />} {k === "bank" ? "Bank account" : "Credit card"}
          </button>
        ))}
      </div>
      <button onClick={() => input.current?.click()} disabled={busy}
        onDragOver={(e) => { e.preventDefault(); setDrag(true); }} onDragLeave={() => setDrag(false)}
        onDrop={(e) => { e.preventDefault(); setDrag(false); void upload(e.dataTransfer.files[0]); }}
        className={cn("mt-3 flex w-full flex-col items-center gap-2 rounded-2xl border-2 border-dashed border-line px-4 py-7 text-center transition-colors hover:border-forest/50 hover:bg-forest-soft/40",
          drag && "border-forest bg-forest-soft/60")}>
        <span className="grid h-11 w-11 place-items-center rounded-xl bg-forest-soft text-forest">{busy ? <Dots /> : <Upload size={20} />}</span>
        <span className="font-semibold">{busy ? "Reading your file…" : "Choose a CSV file"}</span>
        <span className="text-[0.82rem] text-muted">or drag it here</span>
      </button>
      <input ref={input} type="file" accept=".csv,text/csv" hidden onChange={(e) => void upload(e.target.files?.[0])} />
      {result && (
        <div className="mt-4 rounded-2xl bg-forest-soft p-4 text-[0.9rem]">
          <p className="font-semibold text-forest">Added {result.added} new entries</p>
          <ul className="num mt-1 space-y-0.5 text-muted">
            <li>{result.spending} purchases, {result.income} money-in</li>
            {result.already_had > 0 && <li>{result.already_had} were already here (skipped, no doubles)</li>}
            {result.matched_manual > 0 && <li>{result.matched_manual} matched things you logged by hand</li>}
            {result.skipped > 0 && <li>{result.skipped} card payments or refunds left out</li>}
          </ul>
        </div>
      )}
      {data.imports.length > 0 && (
        <ul className="mt-4 space-y-1.5 border-t border-line pt-3 text-[0.85rem]">
          {data.imports.slice(0, 4).map((i) => (
            <li key={i.id} className="flex items-center gap-2 text-muted">
              {i.kind === "bank" ? <Landmark size={14} /> : <CreditCard size={14} />}
              <span className="min-w-0 flex-1 truncate">{i.filename}</span>
              <span className="num shrink-0">{shortDay(i.first_date)} – {shortDay(i.last_date)}</span>
            </li>
          ))}
        </ul>
      )}
    </Card>
  );
}

function Places({ data }: { data: Data }) {
  const sp = data.spending;
  return (
    <Card title="Top places">
      <ul className="space-y-1">
        {sp.merchants.slice(0, 6).map((m) => (
          <li key={m.name} className="flex items-center gap-3 py-1.5">
            <CatIcon id={m.category} size={14} />
            <div className="min-w-0 flex-1">
              <p className="truncate font-medium leading-tight">{m.name}</p>
              <p className="text-[0.78rem] text-muted">{m.count} {m.count === 1 ? "visit" : "visits"}</p>
            </div>
            <p className="num font-semibold">{money(m.amount)}</p>
          </li>
        ))}
      </ul>
      {sp.subscriptions.length > 0 && (
        <>
          <p className="eyebrow mt-4 border-t border-line pt-4">Repeating charges</p>
          <ul className="mt-2 space-y-1.5">
            {sp.subscriptions.map((s) => (
              <li key={s.name} className="flex justify-between text-[0.9rem]">
                <span className="truncate">{s.name}</span>
                <span className="num font-medium">{money(s.amount)}/mo</span>
              </li>
            ))}
          </ul>
        </>
      )}
    </Card>
  );
}

const PATTERN: Record<string, string> = {
  weekly: "Paid every week",
  every_2_weeks: "Paid every 2 weeks",
  monthly: "Paid once a month",
  irregular: "Paid whenever you get work",
  unknown: "Not enough data yet",
};

function IncomeCard({ data }: { data: Data }) {
  const inc = data.income;
  if (!inc.entries)
    return (
      <Card title="Money in">
        <p className="text-[0.92rem] text-muted">Log paychecks, gigs or tips as they come in, and BudgetWise will learn your pattern. No schedule needed.</p>
      </Card>
    );
  const weeks = inc.weeks.map((v, i) => ({ v, i }));
  return (
    <Card title="Money in" aside={PATTERN[inc.pattern] ?? ""}>
      <div className="grid grid-cols-2 gap-3">
        <div>
          <p className="text-[0.8rem] text-muted">Average week</p>
          <p className="num font-display text-xl font-bold">{money(inc.per_week)}</p>
        </div>
        {inc.pattern === "irregular" || inc.pattern === "unknown" ? (
          <div>
            <p className="text-[0.8rem] text-muted">Slowest week</p>
            <p className="num font-display text-xl font-bold text-marigold">{money(inc.slowest_week)}</p>
          </div>
        ) : (
          <div>
            <p className="text-[0.8rem] text-muted">Typical paycheck</p>
            <p className="num font-display text-xl font-bold">{money(inc.typical_payment)}</p>
          </div>
        )}
      </div>
      <div className="mt-3 h-24">
        <ResponsiveContainer>
          <BarChart data={weeks} margin={{ left: 0, right: 0, top: 4, bottom: 0 }}>
            <Tooltip cursor={{ fill: "rgb(var(--sunken))" }} formatter={(v: number) => [money(v), "Week"]} labelFormatter={() => ""}
              contentStyle={{ borderRadius: 12, border: "1px solid rgb(var(--line))", background: "rgb(var(--surface))" }} />
            <Bar dataKey="v" radius={[4, 4, 0, 0]} fill="rgb(var(--forest))" />
          </BarChart>
        </ResponsiveContainer>
      </div>
      <p className="text-[0.78rem] text-faint">Last {inc.weeks.length} weeks, oldest first</p>
    </Card>
  );
}
