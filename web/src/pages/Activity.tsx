import { useMemo, useState } from "react";
import { useQuery } from "@tanstack/react-query";
import { PiggyBank, ReceiptText, Search, Wallet } from "lucide-react";
import { api, type Entry } from "@/lib/api";
import { cn, longDay, money } from "@/lib/format";
import { Card, Skeleton } from "@/components/ui";
import { EntryRow } from "@/components/Entries";
import { useSheets } from "@/components/Sheets";

const TABS = [
  { id: "all", label: "Everything" },
  { id: "spend", label: "Spending" },
  { id: "income", label: "Money in" },
  { id: "fund", label: "Goal fund" },
] as const;

export default function Activity() {
  const { data, isLoading } = useQuery({ queryKey: ["activity"], queryFn: api.activity });
  const { openLog, openFund } = useSheets();
  const [tab, setTab] = useState<(typeof TABS)[number]["id"]>("all");
  const [q, setQ] = useState("");

  const groups = useMemo(() => {
    const items = (data?.items ?? []).filter(
      (e) => (tab === "all" || e.kind === tab) && (!q || e.title.toLowerCase().includes(q.toLowerCase())),
    );
    const m = new Map<string, Entry[]>();
    for (const e of items) m.set(e.date, [...(m.get(e.date) ?? []), e]);
    return [...m.entries()];
  }, [data, tab, q]);

  return (
    <div className="space-y-5">
      <div className="flex flex-wrap items-end justify-between gap-3">
        <div>
          <p className="eyebrow">Activity</p>
          <h1 className="text-[1.9rem] font-bold leading-tight">Everything you've logged</h1>
        </div>
        <div className="flex flex-wrap gap-2">
          <button className="btn-primary" onClick={() => openLog({ tab: "spend" })}><ReceiptText size={17} /> Log spending</button>
          <button className="btn-line" onClick={() => openLog({ tab: "income" })}><Wallet size={17} /> Money in</button>
          <button className="btn-line" onClick={() => openFund()}><PiggyBank size={17} /> Add to fund</button>
        </div>
      </div>
      <Card pad={false} className="overflow-hidden">
        <div className="flex flex-wrap items-center justify-between gap-3 border-b border-line p-4 sm:px-6">
          <div className="flex flex-wrap gap-1 rounded-xl bg-sunken p-1">
            {TABS.map((t) => (
              <button key={t.id} onClick={() => setTab(t.id)}
                className={cn("rounded-lg px-3 py-1.5 text-sm font-semibold text-muted", tab === t.id && "bg-surface text-ink shadow-sm")}>
                {t.label}
              </button>
            ))}
          </div>
          <label className="relative w-full sm:w-64">
            <Search size={16} className="absolute left-3 top-1/2 -translate-y-1/2 text-faint" />
            <input className="field h-10 pl-9" placeholder="Search" value={q} onChange={(e) => setQ(e.target.value)} />
          </label>
        </div>
        <div className="px-4 pb-4 sm:px-6">
          {isLoading ? (
            <Skeleton className="mt-4 h-40" />
          ) : groups.length ? (
            groups.map(([day, items]) => {
              const spent = items.filter((e) => e.kind === "spend").reduce((s, e) => s - e.amount, 0);
              return (
                <div key={day}>
                  <div className="sticky top-[64px] z-10 -mx-4 flex items-center justify-between bg-surface/95 px-4 pb-1.5 pt-4 backdrop-blur sm:-mx-6 sm:px-6">
                    <p className="text-[0.85rem] font-semibold text-muted">{longDay(day)}</p>
                    {spent > 0 && <p className="num text-[0.8rem] text-faint">{money(spent)} spent</p>}
                  </div>
                  <ul className="divide-y divide-line">{items.map((e) => <EntryRow key={e.kind + e.id} e={e} removable />)}</ul>
                </div>
              );
            })
          ) : (
            <p className="py-10 text-center text-muted">Nothing here yet.</p>
          )}
        </div>
      </Card>
    </div>
  );
}
