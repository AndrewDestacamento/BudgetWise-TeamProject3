import { useEffect } from "react";
import { Link, useNavigate } from "react-router-dom";
import { useQuery, useQueryClient } from "@tanstack/react-query";
import { PartyPopper, ArrowRight, CalendarCheck2, Check, ChevronRight, Minus, PiggyBank, Plus, ReceiptText, Sparkles, TrendingUp, Wallet, Zap } from "lucide-react";
import { api, type Action, type Daily, type Goal, type Home as HomeData } from "@/lib/api";
import { CatIcon } from "@/lib/categories";
import { cn, money, plural } from "@/lib/format";
import { Big, Card, Dots, InsightList, Progress, Skeleton } from "@/components/ui";
import { Composer } from "@/components/Composer";
import { EntryRow } from "@/components/Entries";
import { useSheets, useToday } from "@/components/Sheets";

const STATE: Record<Goal["state"], { label: string; cls: string }> = {
  on_track: { label: "On track", cls: "bg-[#bdebd5]/20 text-[#bdebd5]" },
  behind: { label: "Behind pace", cls: "bg-[#f5be54]/20 text-[#f5be54]" },
  not_started: { label: "Ready to start", cls: "bg-white/15 text-white" },
  moving: { label: "Moving", cls: "bg-[#bdebd5]/20 text-[#bdebd5]" },
  past_deadline: { label: "Date passed", cls: "bg-[#f47880]/20 text-[#ffb3b8]" },
  done: { label: "Reached!", cls: "bg-[#f5be54] text-[#16241d]" },
};

export default function Home() {
  const { data, isLoading } = useQuery({ queryKey: ["home"], queryFn: api.home });
  const { data: st } = useQuery({ queryKey: ["state"], queryFn: api.state });
  if (isLoading || !data)
    return (
      <div className="grid gap-5 lg:grid-cols-12">
        <Skeleton className="h-72 lg:col-span-7" />
        <Skeleton className="h-72 lg:col-span-5" />
      </div>
    );
  const hello = greeting(st?.name);
  return (
    <div className="space-y-5">
      <div className="flex flex-wrap items-end justify-between gap-2">
        <div>
          <p className="eyebrow">{new Date(st!.today + "T12:00").toLocaleDateString("en-US", { weekday: "long", month: "long", day: "numeric" })}</p>
          <h1 className="text-[1.9rem] font-bold leading-tight sm:text-[2.2rem]">{hello}</h1>
        </div>
      </div>
      <div className="grid items-start gap-5 lg:grid-cols-12">
        <div className="space-y-5 lg:col-span-7">
          {data.goal && <GoalHero g={data.goal} />}
          <div className="lg:hidden"><QuickAdd data={data} /></div>
          <DailyCard d={data.daily} />
          {data.goal && data.goal.remaining > 0 && <Ways g={data.goal} />}
        </div>
        <div className="space-y-5 lg:col-span-5">
          <div className="hidden lg:block"><QuickAdd data={data} /></div>
          <Week data={data} />
          <Card title="What stands out" aside={<Link to="/insights" className="font-semibold text-forest hover:underline">All insights</Link>}>
            <InsightList items={data.insights} empty="Log a few days of spending or upload a bank statement, and BudgetWise will point out what stands out." />
          </Card>
          <Card title="Recent" aside={<Link to="/activity" className="font-semibold text-forest hover:underline">See all</Link>}>
            {data.recent.length ? (
              <ul className="-my-1 divide-y divide-line">{data.recent.map((e) => <EntryRow key={e.kind + e.id} e={e} showDate />)}</ul>
            ) : (
              <p className="text-muted">Nothing yet. What you log shows up here.</p>
            )}
          </Card>
        </div>
      </div>
    </div>
  );
}

function greeting(name?: string | null) {
  const h = new Date().getHours();
  const part = h < 12 ? "Good morning" : h < 18 ? "Good afternoon" : "Good evening";
  return name ? `${part}, ${name}` : part;
}

function GoalHero({ g }: { g: Goal }) {
  const { openFund } = useSheets();
  const s = STATE[g.state];
  return (
    <section className="hero relative overflow-hidden rounded-3xl p-6 shadow-soft sm:p-8">
      <div className="flex flex-wrap items-start justify-between gap-3">
        <div className="min-w-0">
          <p className="eyebrow text-white/60">Your goal</p>
          <h2 className="mt-1 truncate text-[1.6rem] font-bold leading-tight sm:text-[1.9rem]">{g.name}</h2>
          {g.why && <p className="mt-1 max-w-[36rem] text-[0.95rem] italic text-white/75">“{g.why}”</p>}
        </div>
        <span className={cn("chip font-semibold", s.cls)}>{s.label}</span>
      </div>

      <div className="mt-7 flex flex-wrap items-end gap-x-3 gap-y-1">
        <Big value={g.saved} className="text-[3.1rem] leading-none sm:text-[3.6rem]" />
        <span className="num pb-1.5 text-[1.05rem] text-white/70">of {money(g.target)}</span>
      </div>
      <Progress percent={g.percent} tone="white" className="mt-5 h-3.5" />
      <div className="mt-2 flex justify-between text-[0.85rem] text-white/70">
        <span className="num">{g.percent}% saved</span>
        <span className="num">{money(g.remaining)} to go</span>
      </div>

      <div className="mt-6 grid gap-3 sm:grid-cols-3">
        <Stat icon={CalendarCheck2} label="Goal date" value={g.deadline_text ?? "No date set"} sub={g.days_left != null && g.days_left >= 0 ? `${plural(g.days_left, "day")} left` : undefined} />
        <Stat icon={TrendingUp} label="At your pace" value={g.state === "done" ? "Done!" : g.forecast_text ?? "Add money to see"}
          sub={g.pace.deposits ? `${money(g.pace.per_week)} a week lately` : "No deposits yet"} />
        <Stat icon={Wallet} label="Added lately" value={money(g.pace.added)} sub={`last ${g.pace.window_days} days`} />
      </div>

      {g.state === "done" && (
        <div className="mt-6 flex flex-wrap items-center justify-between gap-3 rounded-2xl bg-[#f5be54]/15 px-4 py-3 ring-1 ring-[#f5be54]/40">
          <p className="font-semibold text-white">You reached your goal. That took real discipline.</p>
          <Link to="/you" className="btn bg-[#f5be54] px-4 py-2 text-[#16241d] hover:bg-[#f5be54]/90"><PartyPopper size={17} /> Start a new goal</Link>
        </div>
      )}
      <div className="mt-6 flex flex-wrap gap-2.5">
        <button className="btn-gold h-12 px-6 text-[1rem]" onClick={() => openFund({ direction: "add" })}>
          <Plus size={18} /> Add to fund
        </button>
        <button className="btn h-12 bg-white/10 px-4 text-white hover:bg-white/15" onClick={() => openFund({ direction: "take" })}>
          <Minus size={17} /> Take out
        </button>
      </div>
    </section>
  );
}

function Stat({ icon: Icon, label, value, sub }: { icon: typeof Wallet; label: string; value: string; sub?: string }) {
  return (
    <div className="rounded-2xl bg-white/[0.07] px-4 py-3 ring-1 ring-white/10">
      <p className="flex items-center gap-1.5 text-[0.78rem] font-medium text-white/60"><Icon size={14} /> {label}</p>
      <p className="num mt-0.5 font-semibold leading-snug text-white">{value}</p>
      {sub && <p className="num text-[0.78rem] text-white/55">{sub}</p>}
    </div>
  );
}

function Ways({ g }: { g: Goal }) {
  const { openFund } = useSheets();
  return (
    <Card title="Ways to get there" aside="Suggestions. Add whatever works for you.">
      <ul className="space-y-2.5">
        {g.options.map((o, i) => (
          <li key={i} className="flex items-center gap-3 rounded-2xl border border-line bg-canvas/50 px-4 py-3">
            <span className="grid h-9 w-9 shrink-0 place-items-center rounded-xl bg-forest-soft text-forest">
              {o.amount ? <PiggyBank size={18} /> : <Zap size={18} />}
            </span>
            <p className="num min-w-0 flex-1 text-[0.95rem] leading-snug">
              {o.amount ? (
                <>Add <strong className="text-ink">{money(o.amount)} {o.label}</strong></>
              ) : (
                <>Put <strong className="text-ink">{o.percent}% {o.label}</strong></>
              )}
              <span className="text-muted"> and you'll reach {money(g.target)} by {o.finish_text}.</span>
            </p>
            {o.amount && (
              <button className="btn-quiet shrink-0 px-3 py-1.5 text-[0.85rem]" onClick={() => openFund({ amount: o.amount! })}>
                Add now
              </button>
            )}
          </li>
        ))}
      </ul>
      {g.boost && (
        <p className="num mt-4 flex gap-2 rounded-2xl bg-marigold-soft px-4 py-3 text-[0.92rem]">
          <Sparkles size={17} className="mt-0.5 shrink-0 text-marigold" />
          <span>
            Adding just <strong>{money(g.boost.extra_per_week)} more a week</strong> than you do now gets you there{" "}
            <strong>{g.boost.days_sooner} days sooner</strong> ({g.boost.new_finish_text}).
          </span>
        </p>
      )}
    </Card>
  );
}

function DailyCard({ d }: { d: Daily }) {
  const qc = useQueryClient();
  const nav = useNavigate();
  const { openFund, openLog } = useSheets();
  const pending = d.kind === "advice" && d.pending;
  useEffect(() => {
    if (pending) api.dailyAdvice().then(() => qc.invalidateQueries({ queryKey: ["home"] }));
  }, [pending, qc]);
  const answer = async (a: "nothing" | "skip") => {
    await api.dailyAnswer(a);
    await qc.invalidateQueries({ queryKey: ["home"] });
  };
  const run = (a: Action) => {
    if (a.action === "fund") openFund({ amount: a.amount });
    else if (a.action === "log") openLog({ items: a.amount ? [{ amount: a.amount }] : undefined });
    else if (a.to) nav(a.to);
  };

  return (
    <section className="card relative overflow-hidden p-5 sm:p-6">
      <span className="absolute inset-y-0 left-0 w-1.5 bg-marigold" aria-hidden />
      <div className="flex items-start gap-3.5">
        <span className="grid h-10 w-10 shrink-0 place-items-center rounded-xl bg-marigold-soft text-marigold">
          {d.kind === "question" ? <ReceiptText size={19} /> : <Sparkles size={19} />}
        </span>
        <div className="min-w-0 flex-1">
          <p className="eyebrow">{d.kind === "question" ? "Daily check-in" : "Today's coaching"}</p>
          {d.kind === "question" ? (
            <>
              <h3 className="mt-0.5 text-[1.15rem] font-bold">{d.message}</h3>
              <div className="mt-4 flex flex-wrap gap-2">
                <button className="btn-primary px-4 py-2" onClick={() => openLog({ items: [{ date: d.date }] })}>Yes, log it</button>
                <button className="btn-line px-4 py-2" onClick={() => void answer("nothing")}><Check size={16} /> Nothing yesterday</button>
                <button className="btn-ghost px-3 py-2" onClick={() => void answer("skip")}>Skip</button>
              </div>
            </>
          ) : d.pending ? (
            <div className="mt-2 flex items-center gap-2 text-muted"><Dots /> Your coach is looking at your numbers…</div>
          ) : (
            <>
              <h3 className="mt-0.5 text-[1.15rem] font-bold">{d.title}</h3>
              <p className="num mt-1 text-[0.97rem] text-muted">{d.message}</p>
              <div className="mt-4 flex flex-wrap items-center gap-3">
                {d.action && (
                  <button className="btn-quiet px-4 py-2" onClick={() => run(d.action!)}>
                    {d.action.label} <ArrowRight size={16} />
                  </button>
                )}
                <span className="text-[0.78rem] text-faint">{d.source === "ai" ? "Written by your AI coach from your numbers" : "From your numbers"}</span>
              </div>
            </>
          )}
        </div>
      </div>
    </section>
  );
}

function QuickAdd({ data }: { data: HomeData }) {
  const { openLog, openFund } = useSheets();
  return (
    <Card title="What's new?" className="border-forest/30">
      <Composer />
      <div className="mt-3 flex flex-wrap gap-2">
        {data.quick.map((q) => (
          <button key={q.note} onClick={() => openLog({ items: [{ amount: q.amount, category: q.category, note: q.note }] })}
            className="pick py-1.5 pl-1.5 text-[0.85rem]">
            <CatIcon id={q.category} size={12} /> {q.note} <span className="num text-muted">{money(q.amount)}</span>
          </button>
        ))}
      </div>
      <div className="mt-4 grid grid-cols-3 gap-2">
        <button className="btn-quiet flex-col gap-1 py-3 text-[0.85rem]" onClick={() => openLog({ tab: "spend" })}><ReceiptText size={19} /> Spent</button>
        <button className="btn-quiet flex-col gap-1 py-3 text-[0.85rem]" onClick={() => openLog({ tab: "income" })}><Wallet size={19} /> Money in</button>
        <button className="btn-quiet flex-col gap-1 py-3 text-[0.85rem]" onClick={() => openFund()}><PiggyBank size={19} /> To fund</button>
      </div>
    </Card>
  );
}

function Week({ data }: { data: HomeData }) {
  const today = useToday();
  const w = data.week;
  const max = Math.max(...w.days.map((d) => d.amount), 1);
  return (
    <Card title="This week" aside={<span className="num">{money(w.spent)} spent · <span className="text-marigold">{money(w.added_to_fund)} saved</span></span>}>
      <div className="flex h-28 items-end gap-2">
        {w.days.map((d) => (
          <div key={d.date} className="flex flex-1 flex-col items-center gap-1.5">
            <div className="relative flex h-20 w-full items-end justify-center">
              <div title={money(d.amount)}
                className={cn("w-full max-w-[34px] rounded-t-lg transition-all", d.future ? "bg-sunken" : d.amount ? "bg-forest/80" : "bg-line/60")}
                style={{ height: d.future ? 6 : `${Math.max(6, (d.amount / max) * 80)}px` }} />
            </div>
            <span className={cn("text-[0.75rem] font-medium text-muted", d.date === today && "font-bold text-ink")}>{d.label}</span>
          </div>
        ))}
      </div>
      {w.spent === 0 && <p className="mt-2 text-[0.88rem] text-muted">Nothing spent yet this week.</p>}
      {data.spending.per_week != null && !data.spending.enough && (
        <p className="mt-3 border-t border-line pt-3 text-[0.88rem] text-muted">
          After a week of logging, BudgetWise will show what a usual week looks like for you.
        </p>
      )}
      {data.spending.per_week != null && data.spending.enough && (
        <p className="num mt-3 border-t border-line pt-3 text-[0.88rem] text-muted">
          You usually spend about <strong className="text-ink">{money(data.spending.per_week)}</strong> a week on everyday things.{" "}
          <Link to="/insights" className="inline-flex items-center font-semibold text-forest hover:underline">Details <ChevronRight size={14} /></Link>
        </p>
      )}
    </Card>
  );
}
