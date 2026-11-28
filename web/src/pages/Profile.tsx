import { useEffect, useState } from "react";
import { useNavigate } from "react-router-dom";
import { useQuery, useQueryClient } from "@tanstack/react-query";
import { toast } from "sonner";
import { Bot, CreditCard, Database, Flag, Landmark, Trophy, Users } from "lucide-react";
import { api } from "@/lib/api";
import { CatIcon } from "@/lib/categories";
import { cn, longDay, money } from "@/lib/format";
import { Card, MoneyField, Progress, Skeleton, addDays, parseAmount } from "@/components/ui";
import { useToday } from "@/components/Sheets";

const PATTERN: Record<string, string> = {
  weekly: "Paid every week",
  every_2_weeks: "Paid every 2 weeks",
  monthly: "Paid once a month",
  irregular: "Paid whenever you get work (it changes week to week)",
  unknown: "Not enough money-in logged yet to see a pattern",
};

export default function Profile() {
  const { data, isLoading } = useQuery({ queryKey: ["profile"], queryFn: api.profile });
  if (isLoading || !data) return <Skeleton className="h-96" />;
  return (
    <div className="space-y-5">
      <div>
        <p className="eyebrow">You</p>
        <h1 className="text-[1.9rem] font-bold leading-tight">What BudgetWise knows about you</h1>
        <p className="text-muted">Everything here comes from what you entered or uploaded. You can change any of it.</p>
      </div>
      <div className="grid items-start gap-5 lg:grid-cols-12">
        <div className="space-y-5 lg:col-span-7">
          {data.goal && <GoalEditor g={data.goal} />}
          <Habits data={data} />
          {data.goals.length > 0 && (
            <Card title="Past goals">
              <ul className="space-y-2">
                {data.goals.map((g: any) => (
                  <li key={g.id} className="flex items-center gap-3">
                    <Trophy size={17} className={g.status === "done" ? "text-marigold" : "text-faint"} />
                    <span className="flex-1 font-medium">{g.name}</span>
                    <span className="num text-[0.9rem] text-muted">{money(g.saved)} of {money(g.target)} · {g.status === "done" ? "reached" : "paused"}</span>
                  </li>
                ))}
              </ul>
            </Card>
          )}
        </div>
        <div className="space-y-5 lg:col-span-5">
          <Settings data={data} />
          <DataCard data={data} />
        </div>
      </div>
    </div>
  );
}

function GoalEditor({ g }: { g: any }) {
  const qc = useQueryClient();
  const nav = useNavigate();
  const today = useToday();
  const [name, setName] = useState(g.name);
  const [target, setTarget] = useState(String(g.target));
  const [deadline, setDeadline] = useState<string>(g.deadline ?? "");
  const [why, setWhy] = useState(g.why ?? "");
  const [busy, setBusy] = useState(false);
  const [confirm, setConfirm] = useState(false);
  useEffect(() => { setName(g.name); setTarget(String(g.target)); setDeadline(g.deadline ?? ""); setWhy(g.why ?? ""); }, [g]);
  const save = async () => {
    const t = parseAmount(target);
    if (!t || !name.trim()) return toast.error("The goal needs a name and an amount.");
    setBusy(true);
    try {
      await api.patchGoal(g.id, { name: name.trim(), target: t, why, ...(deadline ? { deadline } : { clear_deadline: true }) });
      await qc.invalidateQueries();
      toast.success("Goal updated");
    } catch (e) {
      toast.error((e as Error).message);
    } finally {
      setBusy(false);
    }
  };
  const finish = async () => {
    await api.finishGoal(g.id);
    await qc.invalidateQueries();
    toast.success(g.remaining <= 0 ? "Congratulations! Goal reached." : "Goal closed.");
    nav("/welcome");
  };
  return (
    <Card title="Your goal" aside={<span className="num">{money(g.saved)} saved</span>}>
      <Progress percent={g.percent} />
      <div className="mt-5 grid gap-4 sm:grid-cols-2">
        <div>
          <label className="label" htmlFor="gname">Name</label>
          <input id="gname" className="field" value={name} maxLength={60} onChange={(e) => setName(e.target.value)} />
        </div>
        <div>
          <span className="label">Amount</span>
          <MoneyField value={target} onChange={setTarget} />
        </div>
        <div>
          <label className="label" htmlFor="gdate">Goal date</label>
          <div className="flex gap-2">
            <input id="gdate" type="date" className="field" min={addDays(today, 1)} value={deadline} onChange={(e) => setDeadline(e.target.value)} />
            {deadline && <button className="btn-line px-3" onClick={() => setDeadline("")}>No date</button>}
          </div>
          {deadline && <p className="mt-1 text-[0.82rem] text-muted">{longDay(deadline)}</p>}
        </div>
        <div>
          <label className="label" htmlFor="gwhy">Why it matters</label>
          <input id="gwhy" className="field" value={why} maxLength={140} onChange={(e) => setWhy(e.target.value)} placeholder="Optional" />
        </div>
      </div>
      <div className="mt-5 flex flex-wrap items-center gap-2">
        <button className="btn-primary" onClick={() => void save()} disabled={busy}>Save changes</button>
        {!confirm ? (
          <button className="btn-ghost" onClick={() => setConfirm(true)}><Flag size={16} /> {g.remaining <= 0 ? "Celebrate and start a new goal" : "Close this goal"}</button>
        ) : (
          <span className="flex items-center gap-2 rounded-xl bg-marigold-soft px-3 py-1.5 text-[0.9rem]">
            Close {g.name} and set a new goal?
            <button className="btn-primary px-3 py-1" onClick={() => void finish()}>Yes</button>
            <button className="btn-ghost px-2 py-1" onClick={() => setConfirm(false)}>No</button>
          </span>
        )}
      </div>
    </Card>
  );
}

function Habits({ data }: { data: any }) {
  const sp = data.spending;
  const inc = data.income;
  return (
    <Card title="Your patterns">
      <div className="grid gap-4 sm:grid-cols-2">
        <div className="rounded-2xl bg-sunken/60 p-4">
          <p className="eyebrow">Money in</p>
          <p className="mt-1 font-semibold">{PATTERN[inc.pattern] ?? PATTERN.unknown}</p>
          {inc.entries > 0 && (
            <p className="num mt-1 text-[0.9rem] text-muted">About {money(inc.per_week)} a week. Slowest week {money(inc.slowest_week)}.</p>
          )}
        </div>
        <div className="rounded-2xl bg-sunken/60 p-4">
          <p className="eyebrow">Everyday spending</p>
          {sp.entries ? (
            <>
              <p className="num mt-1 font-semibold">About {money(sp.flexible_per_week)} a week</p>
              <p className="num mt-1 text-[0.9rem] text-muted">Weekends {money(sp.weekend_per_day)}/day, weekdays {money(sp.weekday_per_day)}/day</p>
            </>
          ) : (
            <p className="mt-1 text-muted">Nothing logged yet</p>
          )}
        </div>
      </div>
      {sp.categories.length > 0 && (
        <>
          <p className="eyebrow mt-5">Top categories ({sp.range_text})</p>
          <ul className="mt-2 grid gap-2 sm:grid-cols-2">
            {sp.categories.slice(0, 6).map((c: any) => (
              <li key={c.id} className="flex items-center gap-2.5">
                <CatIcon id={c.id} size={13} />
                <span className="flex-1 truncate text-[0.92rem]">{c.label}</span>
                <span className="num text-[0.92rem] font-semibold">{money(c.amount)}</span>
              </li>
            ))}
          </ul>
        </>
      )}
      {sp.subscriptions.length > 0 && (
        <>
          <p className="eyebrow mt-5">Repeating charges</p>
          <p className="num mt-1 text-[0.92rem] text-muted">{sp.subscriptions.map((s: any) => `${s.name} ${money(s.amount)}`).join(" · ")}</p>
        </>
      )}
    </Card>
  );
}

function Settings({ data }: { data: any }) {
  const qc = useQueryClient();
  const [name, setName] = useState(data.name ?? "");
  const [pay, setPay] = useState(data.default_payment);
  const save = async (p: { name?: string; default_payment?: string }) => {
    await api.settings(p);
    await qc.invalidateQueries();
    toast.success("Saved");
  };
  return (
    <Card title="Settings">
      <label className="label" htmlFor="pname">Your first name</label>
      <div className="flex gap-2">
        <input id="pname" className="field" value={name} maxLength={40} onChange={(e) => setName(e.target.value)} placeholder="Optional" />
        <button className="btn-quiet" onClick={() => void save({ name })}>Save</button>
      </div>
      <span className="label mt-5">Usually pay with</span>
      <div className="flex gap-2">
        {[["account", "Debit/cash", Landmark], ["card", "Credit card", CreditCard]].map(([id, l, I]: any) => (
          <button key={id} onClick={() => { setPay(id); void save({ default_payment: id }); }} className={cn("pick", pay === id && "pick-on")}><I size={15} /> {l}</button>
        ))}
      </div>
      <div className="mt-5 flex items-start gap-3 rounded-2xl bg-sunken/60 p-4">
        <Bot size={19} className={data.ai.on ? "text-forest" : "text-faint"} />
        <div className="text-[0.9rem]">
          <p className="font-semibold">{data.ai.on ? `AI coach is on (${data.ai.model})` : "AI coach is off"}</p>
          <p className="text-muted">
            {data.ai.on
              ? "The AI only reads a summary of your numbers and writes advice. It can't change your data."
              : "Add NRP_API_KEY and NRP_BASE_URL to a .env file to turn it on. Everything else still works."}
          </p>
        </div>
      </div>
    </Card>
  );
}

function DataCard({ data }: { data: any }) {
  const qc = useQueryClient();
  const nav = useNavigate();
  const [sure, setSure] = useState(false);
  const c = data.counts;
  return (
    <Card title="Your data" aside={<Database size={17} />}>
      <ul className="num space-y-1.5 text-[0.92rem]">
        <li className="flex justify-between"><span className="text-muted">Purchases</span><span className="font-semibold">{c.spending}</span></li>
        <li className="flex justify-between"><span className="text-muted">Money-in entries</span><span className="font-semibold">{c.income}</span></li>
        <li className="flex justify-between"><span className="text-muted">Fund deposits and withdrawals</span><span className="font-semibold">{c.fund}</span></li>
        <li className="flex justify-between"><span className="text-muted">Statements uploaded</span><span className="font-semibold">{c.imports}</span></li>
        <li className="flex justify-between"><span className="text-muted">Days you logged by hand</span><span className="font-semibold">{data.days_logged}</span></li>
      </ul>
      <p className="mt-4 text-[0.82rem] text-muted">Stored in one file on this computer (data/budgetwise.db). Nothing is sent anywhere except the short summary the AI coach reads.</p>
      <div className="mt-4 flex flex-wrap gap-2 border-t border-line pt-4">
        <button className="btn-line" onClick={async () => { await api.sample(); await qc.invalidateQueries(); nav("/"); }}><Users size={16} /> Load sample person</button>
        {!sure ? (
          <button className="btn-ghost text-berry hover:text-berry" onClick={() => setSure(true)}>Delete all my data</button>
        ) : (
          <button className="btn bg-berry text-white hover:bg-berry/90" onClick={async () => { await api.reset(); await qc.invalidateQueries(); nav("/welcome"); }}>
            Yes, delete everything
          </button>
        )}
      </div>
    </Card>
  );
}
