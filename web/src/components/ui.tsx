import { useEffect, useState, type ReactNode } from "react";
import {
  AlertTriangle,
  CalendarDays,
  CheckCircle2,
  CreditCard,
  Receipt,
  Repeat,
  Shield,
  Target,
  TrendingUp,
  Waves,
  type LucideIcon,
} from "lucide-react";
import type { Insight } from "@/lib/api";
import { cn, money } from "@/lib/format";

export function Logo({ className = "" }: { className?: string }) {
  return (
    <span className={cn("flex items-center gap-2.5", className)}>
      <svg className="brand-mark" width="27" height="27" viewBox="0 0 64 64" aria-hidden>
        <path className="brand-mark-primary" d="M5 48 24 28 36 38 57 12" stroke="rgb(var(--forest))" strokeWidth="5"
          fill="none" strokeLinecap="round" strokeLinejoin="round" />
        <path d="M43 12h14v14" stroke="rgb(var(--marigold))" strokeWidth="5" fill="none" strokeLinecap="round"
          strokeLinejoin="round" />
      </svg>
      <span className="font-display text-[1.18rem] font-bold tracking-tight">BudgetWise</span>
    </span>
  );
}

export function Card({ title, aside, children, className = "", pad = true }: {
  title?: ReactNode; aside?: ReactNode; children: ReactNode; className?: string; pad?: boolean;
}) {
  return (
    <section className={cn("card animate-rise", pad && "p-5 sm:p-6", className)}>
      {title && (
        <div className="mb-4 flex items-center justify-between gap-3">
          <h2 className="text-[1.12rem] font-bold">{title}</h2>
          {aside && <div className="text-[0.85rem] text-muted">{aside}</div>}
        </div>
      )}
      {children}
    </section>
  );
}

export function Skeleton({ className = "" }: { className?: string }) {
  return <div className={cn("animate-pulse rounded-xl bg-sunken", className)} />;
}

export function Big({ value, className = "" }: { value: number; className?: string }) {
  const s = money(Math.abs(value));
  const dot = s.lastIndexOf(".");
  return (
    <span className={cn("num font-display font-bold tracking-tight", className)}>
      {value < 0 ? "−" : ""}{s.slice(0, dot)}
      <span className="text-[0.55em] opacity-70">{s.slice(dot)}</span>
    </span>
  );
}

export function Progress({ percent, className = "", tone = "forest" }: { percent: number; className?: string; tone?: "forest" | "gold" | "white" }) {
  const bar = tone === "gold" ? "bg-marigold" : tone === "white" ? "bg-[#f5be54]" : "bg-forest";
  return (
    <div className={cn("h-3 overflow-hidden rounded-full", tone === "white" ? "bg-white/15" : "bg-sunken", className)}
      role="progressbar" aria-valuenow={percent} aria-valuemin={0} aria-valuemax={100}>
      <div className={cn("h-full origin-left rounded-full animate-grow", bar)}
        style={{ width: `${Math.max(percent > 0 ? 2 : 0, Math.min(percent, 100))}%` }} />
    </div>
  );
}

const ICONS: Record<string, LucideIcon> = {
  alert: AlertTriangle, "trending-up": TrendingUp, repeat: Repeat, target: Target, receipt: Receipt,
  wave: Waves, check: CheckCircle2, shield: Shield, calendar: CalendarDays, card: CreditCard,
};
export const TONE: Record<Insight["severity"], string> = {
  high: "text-berry bg-berry-soft",
  medium: "text-marigold bg-marigold-soft",
  low: "text-sky bg-sky/10",
  good: "text-forest bg-forest-soft",
};

export function InsightIcon({ i, size = 18 }: { i: Insight; size?: number }) {
  const Icon = ICONS[i.icon] ?? AlertTriangle;
  return (
    <span className={cn("grid h-9 w-9 shrink-0 place-items-center rounded-xl", TONE[i.severity])}>
      <Icon size={size} />
    </span>
  );
}

export function InsightList({ items, empty }: { items: Insight[]; empty?: string }) {
  if (!items.length) return <p className="text-muted">{empty ?? "Nothing stands out yet. Log a few days or upload a statement."}</p>;
  return (
    <ul className="divide-y divide-line">
      {items.map((i) => (
        <li key={i.id} className="flex gap-3.5 py-3.5 first:pt-0 last:pb-0">
          <InsightIcon i={i} />
          <div className="min-w-0">
            <p className="font-semibold leading-snug">{i.title}</p>
            <p className="num mt-0.5 text-[0.9rem] text-muted">{i.detail}</p>
          </div>
        </li>
      ))}
    </ul>
  );
}

/** A money field that understands "about 1900", "$2,678" or "2.5k". */
export function MoneyField({ value, onChange, placeholder = "0.00", autoFocus, id, large }: {
  value: string; onChange: (v: string) => void; placeholder?: string; autoFocus?: boolean; id?: string; large?: boolean;
}) {
  const parsed = parseAmount(value);
  return (
    <div>
      <div className="relative">
        <span className={cn("pointer-events-none absolute left-3.5 top-1/2 -translate-y-1/2 font-semibold text-faint", large && "text-xl")}>$</span>
        <input id={id} inputMode="decimal" autoFocus={autoFocus} value={value} placeholder={placeholder}
          onChange={(e) => onChange(e.target.value)}
          className={cn("field num pl-8", large && "h-14 font-display text-2xl font-bold")} />
      </div>
      {value && parsed !== null && String(parsed) !== value.replace(/[$,\s]/g, "") && (
        <p className="num mt-1 text-[0.82rem] font-medium text-forest">= {money(parsed)}</p>
      )}
      {value && parsed === null && <p className="mt-1 text-[0.82rem] text-berry">Type an amount like 24.50</p>}
    </div>
  );
}

/** Reads "about 1900", "$2,678", "2.5k". Returns null only when there is no number at all,
 *  so a deliberate 0 (nothing set aside yet) is a real answer, not an error. Callers that
 *  need a positive amount already treat 0 as missing. */
export function parseAmount(text: string): number | null {
  const m = text.toLowerCase().replace(/,/g, "").match(/(\d+(?:\.\d{1,2})?)\s*(k\b)?/);
  if (!m) return null;
  const v = parseFloat(m[1]) * (m[2] ? 1000 : 1);
  return v >= 0 ? Math.round(v * 100) / 100 : null;
}

const iso = (d: Date) => `${d.getFullYear()}-${String(d.getMonth() + 1).padStart(2, "0")}-${String(d.getDate()).padStart(2, "0")}`;
export const todayIso = () => iso(new Date());
export const addDays = (isoDay: string, n: number) => {
  const [y, m, d] = isoDay.split("-").map(Number);
  return iso(new Date(y, m - 1, d + n));
};

/** Exactly one of Today / Yesterday / a picked date is selected at a time. */
export function DayPicker({ value, onChange, today }: { value: string; onChange: (v: string) => void; today: string }) {
  const y = addDays(today, -1);
  const custom = value !== today && value !== y;
  return (
    <div className="flex flex-wrap items-center gap-2">
      <button type="button" className={cn("pick", value === today && "pick-on")} onClick={() => onChange(today)}>Today</button>
      <button type="button" className={cn("pick", value === y && "pick-on")} onClick={() => onChange(y)}>Yesterday</button>
      <input type="date" value={value} max={addDays(today, 1)} onChange={(e) => e.target.value && onChange(e.target.value)}
        className={cn("field h-[42px] w-auto rounded-full py-1.5 text-[0.9rem]", custom && "border-forest ring-2 ring-forest/30")}
        aria-label="Pick a date" />
    </div>
  );
}

export function useDebounced<T>(value: T, ms = 250) {
  const [v, setV] = useState(value);
  useEffect(() => {
    const t = setTimeout(() => setV(value), ms);
    return () => clearTimeout(t);
  }, [value, ms]);
  return v;
}

export function Dots() {
  return (
    <span className="inline-flex gap-1" aria-label="Working">
      {[0, 1, 2].map((i) => (
        <span key={i} className="h-1.5 w-1.5 rounded-full bg-current animate-pulseDot" style={{ animationDelay: `${i * 0.18}s` }} />
      ))}
    </span>
  );
}
