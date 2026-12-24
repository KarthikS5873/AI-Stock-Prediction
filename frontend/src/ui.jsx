import { cloud } from "./cloud";
import axios from "axios";
import { useState, useEffect, useId } from "react";
import {
  AreaChart,
  Area,
  ResponsiveContainer,
  XAxis,
  YAxis,
  Tooltip,
} from "recharts";
import { ChartNoAxesCombined, RefreshCw } from "lucide-react";
export const api = axios.create({ baseURL: "/api/v1", timeout: 55000 });
api.interceptors.request.use(async (c) => {
  const token = cloud
    ? (await cloud.auth.getSession()).data.session?.access_token
    : sessionStorage.token;
  if (token) c.headers.Authorization = "Bearer " + token;
  return c;
});
api.interceptors.response.use(
  (r) => r.data,
  (e) => {
    if (e.response?.status === 401 && cloud)
      void cloud.auth.signOut({ scope: "local" });
    if (!cloud && e.response?.status === 401 && sessionStorage.token) {
      sessionStorage.removeItem("token");
      location.replace("/");
    }
    const d = e.response?.data?.detail;
    throw new Error(
      typeof d === "string"
        ? d
        : d?.[0]?.msg || "Could not reach the service. Please retry.",
    );
  },
);
export function useData(path) {
  const [state, set] = useState({}),
    [tick, bump] = useState(0);
  useEffect(() => {
    if (!path) return;
    let active = true;
    const refresh = (event) => {
      if (path === event.detail || path.startsWith(event.detail + "?"))
        bump((n) => n + 1);
    };
    window.addEventListener("folio:refresh", refresh);
    set({ path });
    api
      .get(path)
      .then((data) => active && set({ path, data }))
      .catch((e) => active && set({ path, error: e.message }));
    return () => {
      active = false;
      window.removeEventListener("folio:refresh", refresh);
    };
  }, [path, tick]);
  return {
    ...(state.path === path ? state : {}),
    retry: () => bump((n) => n + 1),
  };
}
export function Load({ req, children }) {
  if (req.error)
    return (
      <div role="alert">
        {req.error} <button onClick={req.retry}>Retry</button>
      </div>
    );
  if (req.data === undefined)
    return (
      <p role="status" className="pulse">
        Loading…
      </p>
    );
  return children(req.data);
}
export const num = (v) =>
  v == null ? "—" : v.toLocaleString("en-IN", { maximumFractionDigits: 2 });
export const pct = (v) => (v == null ? "—" : num(v * 100) + "%");
export function Direction({ signal }) {
  if (!signal) return <span aria-label="Direction unavailable">—</span>;
  return (
    <div>
      <strong>{signal.label}</strong>
      <small>
        {pct(signal.accuracy)} correct on {signal.n} historical forecasts
      </small>
    </div>
  );
}
export const money = (v) => (v == null ? "—" : "₹" + num(v));
export function Brand() {
  return (
    <div className="brand">
      <ChartNoAxesCombined size={34} strokeWidth={2.5} />
      folio<span>IN</span>
    </div>
  );
}
export function Stamp({ feed }) {
  return (
    <small>
      {feed.source} · {feed.status}{" "}
      {feed.fetched && new Date(feed.fetched).toLocaleString("en-IN")} · May be
      delayed
    </small>
  );
}
export function Card({ title, children, action }) {
  return (
    <section>
      <header>
        <h2>{title}</h2>
        {action}
      </header>
      {children}
    </section>
  );
}
export function chartWindow(rows, range, rebase) {
  const points = rows.slice(-range);
  if (!rebase || !points.length) return points;
  return points.map((row) => ({
    ...row,
    value: (1 + row.value) / (1 + points[0].value) - 1,
  }));
}
export function Graph({ rows, field = "close", format = num, rebase = false }) {
  const id = useId().replaceAll(":", ""),
    [range, set] = useState(63);
  if (!rows?.length) return <p>No observations available.</p>;
  const points = chartWindow(rows, range, rebase);
  return (
    <>
      <div className="tabs">
        {Object.entries({
          "1M": 21,
          "3M": 63,
          "1Y": 252,
          All: rows.length + 1,
        }).map(([label, n]) => (
          <button key={label} aria-pressed={n === range} onClick={() => set(n)}>
            {label}
          </button>
        ))}
      </div>
      <ResponsiveContainer width="100%" height={220}>
        <AreaChart data={points} margin={{ left: 5, right: 15, top: 14 }}>
          <defs>
            <linearGradient id={id} x1="0" y1="0" x2="0" y2="1">
              <stop offset="0%" stopColor="#145adc" stopOpacity={0.24} />
              <stop offset="100%" stopColor="#145adc" stopOpacity={0} />
            </linearGradient>
          </defs>
          <XAxis
            dataKey="date"
            minTickGap={40}
            tickLine={false}
            axisLine={false}
            tickFormatter={(d) => d.slice(2)}
          />
          <YAxis
            width={74}
            tickFormatter={format}
            domain={["auto", "auto"]}
            axisLine={false}
            tickLine={false}
          />
          <Tooltip formatter={format} />
          <Area
            type="linear"
            dataKey={field}
            stroke="#145adc"
            strokeWidth={2}
            fill={"url(#" + id + ")"}
          />
        </AreaChart>
      </ResponsiveContainer>
    </>
  );
}
export function Form({ children, label, submit }) {
  const [err, error] = useState(""),
    [busy, set] = useState(false);
  return (
    <form
      onSubmit={async (e) => {
        e.preventDefault();
        const form = e.currentTarget;
        error("");
        set(true);
        try {
          await submit(Object.fromEntries(new FormData(form)), form);
        } catch (e) {
          error(e.message);
        } finally {
          set(false);
        }
      }}
    >
      {children}
      {err && <p role="alert">{err}</p>}
      <button className="primary" disabled={busy}>
        {busy ? "Working…" : label}
      </button>
    </form>
  );
}
export function Feed({ req, title, children }) {
  return (
    <Card
      title={title}
      action={
        <button aria-label={"Refresh " + title} onClick={req.retry}>
          <RefreshCw size={16} />
        </button>
      }
    >
      <Load req={req}>
        {(f) => (
          <>
            {f.data?.length ? (
              children(f.data)
            ) : (
              <p>Data unavailable. Try refreshing later.</p>
            )}
            <Stamp feed={f} />
          </>
        )}
      </Load>
    </Card>
  );
}
