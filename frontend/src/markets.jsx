import { useState } from "react";
import { Link, useParams, useNavigate } from "react-router-dom";
import { Star } from "lucide-react";
import {
  api,
  useData,
  Load,
  Card,
  Direction,
  Form,
  Feed,
  Graph,
  Stamp,
  num,
  money,
  pct,
} from "./ui";
import { Portfolio, Funds } from "./assets";
function News({ symbol }) {
  const req = useData(
    "/news" + (symbol ? "?symbol=" + encodeURIComponent(symbol) : ""),
  );
  return (
    <Feed title="Market headlines" req={req}>
      {(rows) => (
        <>
          <p>
            Headline word balance · {rows.reduce((v, r) => v + r.score, 0)}{" "}
            (positive minus negative keywords)
          </p>
          {rows.map((r) => (
            <a
              className="story"
              key={r.link}
              href={r.link}
              target="_blank"
              rel="noreferrer"
            >
              {r.title}
              <small>
                {r.published.slice(0, 10)} · Score {r.score}
              </small>
            </a>
          ))}
        </>
      )}
    </Feed>
  );
}
export function Home({ user }) {
  const index = useData("/index");
  return (
    <>
      <div className="dashboard">
        <div>
          <Feed req={index} title="NIFTY 50 · Daily close">
            {(rows) => (
              <>
                <strong className="hero">{num(rows.at(-1).close)}</strong>
                <small>As of {rows.at(-1).date}</small>
                <Graph rows={rows} />
              </>
            )}
          </Feed>
          <Stocks picks compact />
          <Portfolio compact />
          <HistoryPage compact />
        </div>
        <div>
          <section className="accent">
            <small>YOUR RISK PROFILE</small>
            <h2>{user.risk.category}</h2>
            <p>
              {user.risk.score} / 100 · {user.name}
            </p>
            <Link to="/settings">View risk history →</Link>
          </section>
          <Funds compact />
          <News />
        </div>
      </div>
    </>
  );
}
function CompareStocks() {
  const inventory = useData("/predictions/coverage");
  const [report, setReport] = useState();
  const [mode, setMode] = useState("individual");
  const [selected, select] = useState([]);
  const available = inventory.data?.[mode] || [];
  return (
    <Card title="Compare forecasts">
      <Load req={inventory}>
        {(models) => (
          <>
            <div className="tabs">
              {["individual", "pooled"].map((key) => (
                <button
                  key={key}
                  aria-pressed={key === mode}
                  disabled={!models[key].length}
                  onClick={() => {
                    setMode(key);
                    select([]);
                    setReport(null);
                  }}
                >
                  {key === "individual" ? "Individual" : "Pooled"} ·{" "}
                  {models[key].length}
                </button>
              ))}
            </div>
            {available.length ? (
              <Form
                label="Run comparison"
                submit={async () => {
                  if (!selected.length)
                    throw new Error("Select at least one stock.");
                  setReport(null);
                  setReport(
                    await api.post("/predictions/batch", {
                      symbols: selected,
                      pooled: mode === "pooled",
                    }),
                  );
                }}
              >
                <label>
                  Choose up to 10 stocks
                  <select
                    value=""
                    onChange={(e) => {
                      select([...selected, e.target.value]);
                      setReport(null);
                    }}
                    disabled={selected.length >= 10}
                  >
                    <option value="" disabled>
                      Add a ticker
                    </option>
                    {available
                      .filter((s) => !selected.includes(s))
                      .map((s) => (
                        <option key={s}>{s}</option>
                      ))}
                  </select>
                </label>
                {selected.map((s) => (
                  <button
                    key={s}
                    type="button"
                    aria-label={"Remove " + s}
                    onClick={() => {
                      select(selected.filter((v) => v !== s));
                      setReport(null);
                    }}
                  >
                    {s} ×
                  </button>
                ))}
              </Form>
            ) : (
              <p>
                No individual models loaded. Train stocks and restart the API,
                or select a loaded pool.
              </p>
            )}
          </>
        )}
      </Load>
      {report && (
        <>
          {report.results.length > 0 && (
            <div className="scroll">
              <table>
                <thead>
                  <tr>
                    <th>Stock</th>
                    <th>As of</th>
                    <th>Sessions</th>
                    <th>Direction · experimental</th>
                    <th>Ensemble</th>
                    <th>Target 90% range</th>
                    <th>Bundle coverage</th>
                    <th>Test RMSE</th>
                    <th>Zero RMSE</th>
                  </tr>
                </thead>
                <tbody>
                  {report.results.map((r) => (
                    <tr key={r.symbol}>
                      <td>
                        <Link to={"/stocks/" + r.symbol}>{r.symbol}</Link>
                      </td>
                      <td>{r.date}</td>
                      <td>{r.horizon}</td>
                      <td>
                        <Direction signal={r.direction} />
                      </td>
                      <td>{pct(r.returns.Ensemble)}</td>
                      <td>{r.interval.map(pct).join(" to ")}</td>
                      <td>{pct(r.coverage)}</td>
                      <td>{pct(r.test_rmse.Ensemble)}</td>
                      <td>{pct(r.test_rmse["Zero return"])}</td>
                    </tr>
                  ))}
                </tbody>
              </table>
            </div>
          )}
          {Object.entries(report.errors).map(([s, e]) => (
            <p key={s} role="alert">
              {s} · {e}
            </p>
          ))}
          <small>
            A separate stock classifier estimates direction. It can disagree
            with the return ensemble. Ranges use historical calibration errors.
            Lower RMSE means smaller test errors. Forecasts are saved in
            Predictions.
          </small>
        </>
      )}
    </Card>
  );
}

export function Stocks({ picks = false, compact = false }) {
  const [q, set] = useState(""),
    [sort, order] = useState("fit"),
    [positive, filter] = useState(false),
    [only, watch] = useState(false);
  const req = useData("/screener"),
    saved = useData("/watchlist"),
    nav = useNavigate();
  return (
    <>
      {!picks && !compact && <CompareStocks />}
      <Card
        title={picks ? "Top picks" : "Index constituents"}
        action={<button onClick={req.retry}>Refresh</button>}
      >
        {!compact && (
          <>
            <Form
              label="Research stock"
              submit={({ symbol }) =>
                nav(
                  "/stocks/" + encodeURIComponent(symbol.trim().toUpperCase()),
                )
              }
            >
              <label>
                NSE ticker
                <input
                  name="symbol"
                  required
                  pattern="[A-Za-z0-9&\\-]{1,25}"
                  placeholder="Search by ticker"
                />
              </label>
            </Form>
            <div className="controls">
              <input
                aria-label="Filter index"
                placeholder="Filter companies"
                value={q}
                onChange={(e) => set(e.target.value)}
              />
              <select
                aria-label="Sort by"
                onChange={(e) => order(e.target.value)}
              >
                <option value="fit">Profile fit</option>
                <option value="symbol">Symbol</option>
                <option value="change">Daily change ↓</option>
                <option value="volatility">Volatility ↓</option>
              </select>
              <label>
                <input
                  type="checkbox"
                  checked={positive}
                  onChange={() => filter(!positive)}
                />{" "}
                Positive forecasts
              </label>
              <label>
                <input
                  type="checkbox"
                  checked={only}
                  onChange={() => watch(!only)}
                />{" "}
                Watchlist
              </label>
            </div>
          </>
        )}
        <p>
          Profile fit ranks stocks by proximity to your risk band in the
          available 60-session volatility range.
        </p>
        <Load req={req}>
          {(f) => {
            let rows = f.data.filter(
              (r) =>
                (!picks || r.distance != null) &&
                (!positive || r.forecast > 0) &&
                (!only || saved.data?.includes(r.symbol)) &&
                (r.name + r.symbol).toLowerCase().includes(q.toLowerCase()),
            );
            if (sort !== "fit")
              rows.sort((a, b) =>
                sort === "symbol"
                  ? a.symbol.localeCompare(b.symbol)
                  : (b[sort] ?? -Infinity) - (a[sort] ?? -Infinity),
              );
            return (
              <>
                {f.status === "unavailable" && (
                  <p role="status">
                    NSE list unavailable. Showing locally trained tickers only.
                  </p>
                )}
                {rows.length ? (
                  <div className="scroll">
                    <table>
                      <thead>
                        <tr>
                          <th>Stock</th>
                          <th>Close</th>
                          <th>Day</th>
                          <th>Volatility</th>
                          {!compact && (
                            <>
                              <th>Forecast</th>
                              <th>Direction · experimental</th>
                              <th>Save</th>
                            </>
                          )}
                        </tr>
                      </thead>
                      <tbody>
                        {rows
                          .slice(0, compact ? 4 : picks ? 10 : 50)
                          .map((r) => (
                            <tr key={r.symbol}>
                              <td>
                                <Link to={"/stocks/" + r.symbol}>
                                  {r.symbol}
                                </Link>
                                <small>{r.name}</small>
                              </td>
                              <td>
                                {money(r.price)}
                                <small>
                                  {r.date} {r.stale ? "stale" : ""}{" "}
                                  {r.source === "NSE bhavcopy" && "· NSE"}
                                </small>
                              </td>
                              <td>{pct(r.change)}</td>
                              <td>{pct(r.volatility)}</td>
                              {!compact && (
                                <>
                                  <td>
                                    {pct(r.forecast)}
                                    {r.horizon && (
                                      <small>
                                        {r.horizon} sessions ·{" "}
                                        {r.model === "POOLED"
                                          ? "Pooled"
                                          : "Individual"}
                                      </small>
                                    )}
                                  </td>
                                  <td>
                                    <Direction signal={r.direction} />
                                  </td>
                                  <td>
                                    <button
                                      aria-label={"Watch " + r.symbol}
                                      aria-pressed={
                                        saved.data?.includes(r.symbol) || false
                                      }
                                      onClick={async () => {
                                        try {
                                          await api.post(
                                            "/watchlist/" + r.symbol,
                                          );
                                          saved.retry();
                                        } catch (e) {
                                          alert(e.message);
                                        }
                                      }}
                                    >
                                      <Star size={16} />
                                    </button>
                                  </td>
                                </>
                              )}
                            </tr>
                          ))}
                      </tbody>
                    </table>
                  </div>
                ) : (
                  <p>
                    {picks
                      ? "No eligible matches. At least two fresh stock histories are needed."
                      : "No matching constituents."}
                  </p>
                )}
                <Stamp feed={f} />
              </>
            );
          }}
        </Load>
        {compact && <Link to="/picks">Explore picks →</Link>}
      </Card>
    </>
  );
}
function Contributions({ title, values }) {
  const max = Math.max(...Object.values(values).map(Math.abs), 1e-9);
  return (
    <div>
      <h3>{title}</h3>
      {Object.entries(values)
        .sort((a, b) => Math.abs(b[1]) - Math.abs(a[1]))
        .slice(0, 10)
        .map(([k, v]) => (
          <div key={k} className="bar">
            <span>{k}</span>
            <i
              style={{
                background: v < 0 ? "#ba4254" : "#0b806b",
                width: (Math.abs(v) / max) * 100 + "%",
              }}
            />
            {pct(v)}
          </div>
        ))}
    </div>
  );
}
function Result({ r }) {
  return (
    <div className="result">
      <h3>
        {r.symbol} · {r.horizon} sessions ahead
      </h3>
      <small>
        {r.date} · {r.model} · v{r.version}
      </small>
      {r.direction && (
        <>
          <h3>Experimental direction</h3>
          <Direction signal={r.direction} />
          <small>
            {r.direction.model} · v{r.direction.version}. This classifier can
            disagree with the return forecast. Past accuracy describes the full
            test period.
          </small>
        </>
      )}
      {Object.entries(r.returns).map(([k, v]) => (
        <p key={k}>
          {k} <b>{pct(v)}</b>
        </p>
      ))}
      {r.interval && (
        <small>
          Ensemble range · {r.interval.map(pct).join(" to ")}. Target coverage
          90%, observed test coverage {pct(r.coverage)} across this model
          bundle.
        </small>
      )}
      {r.test_rmse?.["Zero return"] != null && (
        <small>
          Test RMSE · Zero return {pct(r.test_rmse["Zero return"])}.{" "}
          {Object.keys(r.returns)
            .filter((k) => r.test_rmse[k] < r.test_rmse["Zero return"])
            .join(", ") || "No displayed model"}{" "}
          beat the baseline on this test.
        </small>
      )}
      {r.explained && (
        <>
          <h3>{r.explained} explanation</h3>
          {Object.entries({
            shap: "Local SHAP",
            global_importance: "Mean absolute SHAP · training sample",
            lime: "LIME · local approximation",
            ablation: "LSTM · feature replaced by training mean",
          }).map(
            ([k, t]) =>
              r[k] && <Contributions key={k} title={t} values={r[k]} />,
          )}
          <small>
            Feature effects describe model behaviour, not causation. Correlated
            inputs and perturbations can distort rankings.
          </small>
        </>
      )}
    </div>
  );
}
export function Stock() {
  const { symbol } = useParams();
  return <Research key={symbol} symbol={symbol} />;
}
function Research({ symbol }) {
  const inventory = useData("/predictions/coverage");
  const feed = useData("/stocks/" + symbol),
    statements = useData("/stocks/" + symbol + "/statements");
  const [ratios, fetchRatios] = useState(false);
  const info = useData(ratios ? "/stocks/" + symbol + "/fundamentals" : null);
  const [result, set] = useState(),
    [pooled, pool] = useState(false);
  return (
    <div className="grid2">
      <div>
        <Feed req={feed} title={symbol + " · NSE"}>
          {(rows) => (
            <>
              <h2>
                {money(rows.at(-1).close)} · {rows.at(-1).date}
              </h2>
              <Graph rows={rows} format={money} />
              <p>
                20-day adjusted average {money(feed.data.indicators?.sma20)} ·
                Annualized volatility {pct(feed.data.indicators?.volatility)}
              </p>
            </>
          )}
        </Feed>
        <Card title="Fundamentals">
          <Load req={statements}>
            {(f) => (
              <>
                {f.data?.map((r) => (
                  <div key={r.label} className="row">
                    <div>
                      {r.label}
                      <small>Year ended {r.date}</small>
                    </div>
                    <b>
                      {r.currency} {num(r.value)}
                    </b>
                  </div>
                ))}
                <Stamp feed={f} />
              </>
            )}
          </Load>
          {!ratios ? (
            <button onClick={() => fetchRatios(true)}>
              Load valuation ratios
            </button>
          ) : (
            <Load req={info}>
              {(f) => (
                <>
                  {Object.entries(f.data || {}).map(([k, v]) => (
                    <p key={k}>
                      {k} · {num(v)}
                    </p>
                  ))}
                  <Stamp feed={f} />
                </>
              )}
            </Load>
          )}
        </Card>
        <News symbol={symbol} />
      </div>
      <Card title="Forecast adjusted return">
        {inventory.data && (
          <p>
            Available for {symbol} ·{" "}
            {["individual", "pooled"]
              .filter((k) => inventory.data[k].includes(symbol))
              .join(", ") || "No trained models"}
          </p>
        )}
        <Form
          label="Run prediction"
          submit={async (b) => {
            set(null);
            set(
              await api.post("/predictions", {
                symbol,
                pooled,
                explain: b.explain || null,
              }),
            );
          }}
        >
          <label>
            <input
              type="checkbox"
              disabled={
                inventory.data && !inventory.data.pooled.includes(symbol)
              }
              checked={pooled}
              onChange={() => {
                pool(!pooled);
                set(null);
              }}
            />{" "}
            Pooled NIFTY ensemble
          </label>
          <label>
            Explain a model
            <select key={String(pooled)} name="explain">
              <option value="">Predictions only</option>
              {[
                "Random Forest",
                "XGBoost",
                "LightGBM",
                ...(pooled ? [] : ["LSTM"]),
              ].map((m) => (
                <option key={m}>{m}</option>
              ))}
            </select>
          </label>
        </Form>
        <Link to="/models">Compare test performance →</Link>
        {result && <Result r={result} />}
      </Card>
    </div>
  );
}
export function HistoryPage({ compact = false }) {
  const [offset, set] = useState(0),
    req = useData(
      "/predictions?limit=" + (compact ? 1 : 10) + "&offset=" + offset,
    );
  return (
    <Card title={compact ? "Latest forecast" : "Prediction history"}>
      <Load req={req}>
        {(data) => (
          <>
            {data.length ? (
              data.map((x) => (
                <details open={compact} key={x.id}>
                  <summary>
                    {x.symbol} · {new Date(x.created_at).toLocaleString()}
                  </summary>
                  <Result r={x.result} />
                  <p>
                    {x.actual
                      ? "Observed return to " +
                        x.actual.date +
                        " · " +
                        pct(x.actual.value)
                      : "Outcome pending or unavailable in cached history"}
                  </p>
                </details>
              ))
            ) : (
              <p>No predictions on this page.</p>
            )}
            {!compact && (
              <>
                <button disabled={!offset} onClick={() => set(offset - 10)}>
                  Previous
                </button>
                <button
                  disabled={data.length < 10}
                  onClick={() => set(offset + 10)}
                >
                  Next
                </button>
              </>
            )}
            <Link to="/stocks">Research a stock →</Link>
          </>
        )}
      </Load>
    </Card>
  );
}
export function Models() {
  const req = useData("/monitoring");
  return (
    <Card
      title="Model & data health"
      action={<button onClick={req.retry}>Refresh</button>}
    >
      <Load req={req}>
        {(d) => (
          <>
            {Object.entries(d.latest).map(([k, v]) => (
              <p key={k}>
                {k} · {v || "No records"}
              </p>
            ))}
            {Object.entries(d.sources).map(([k, v]) => (
              <p key={k}>
                {k} · {v.state} · {v.at}
              </p>
            ))}
            {d.direction && (
              <div>
                <h3>Experimental direction · {d.direction.selected}</h3>
                <p>
                  {d.direction.horizon} sessions ·{" "}
                  {d.direction.test.join(" to ")} ·{" "}
                  {d.direction.metrics.n.toLocaleString("en-IN")} paired
                  forecasts
                </p>
                <p>
                  Overall accuracy {pct(d.direction.metrics.accuracy)} · Return
                  ensemble sign {pct(d.direction.previous.accuracy)} · Balanced
                  accuracy {pct(d.direction.metrics.balanced)}
                </p>
                <small>
                  These figures weight each observation equally. The test period
                  was reused during development. The improvement may reflect
                  sampling variation.
                </small>
              </div>
            )}
            {!d.models.length && (
              <p>
                No model bundles loaded. Train on observed data and restart the
                API.
              </p>
            )}
            {d.models.map((m) => (
              <div key={m.name}>
                <h3>
                  {m.name} · {m.horizon} sessions · v{m.version}
                </h3>
                <small>
                  Test period {m.test.join(" to ")} · {m.metrics.Ensemble?.n}{" "}
                  targets · 90% range covered {pct(m.coverage)}
                  {m.mean_test_width != null &&
                    " · Mean range width " + pct(m.mean_test_width)}
                </small>
                {m.metrics.Ensemble?.rmse >= m.metrics["Zero return"]?.rmse && (
                  <p>
                    The ensemble did not beat a zero-return forecast on these
                    test dates.
                  </p>
                )}
                {m.folds && (
                  <details>
                    <summary>Walk-forward selection</summary>
                    {m.folds.map((f) => (
                      <p key={f.start}>
                        {f.start} – {f.end} · Ensemble RMSE {pct(f.ensemble)} ·
                        Zero {pct(f.baseline)}
                      </p>
                    ))}
                    <small>
                      These windows informed model selection. Range calibration
                      used {m.calibration.join(" to ")}.
                    </small>
                  </details>
                )}
                <div className="scroll">
                  <table>
                    <thead>
                      <tr>
                        <th>Model</th>
                        <th>MAE</th>
                        <th>RMSE</th>
                        <th>R²</th>
                        <th>Direction</th>
                      </tr>
                    </thead>
                    <tbody>
                      {Object.entries(m.metrics).map(([k, v]) => (
                        <tr key={k}>
                          <td>{k}</td>
                          <td>{pct(v.mae)}</td>
                          <td>{pct(v.rmse)}</td>
                          <td>{num(v.r2)}</td>
                          <td>{pct(v.direction)}</td>
                        </tr>
                      ))}
                    </tbody>
                  </table>
                </div>
              </div>
            ))}
          </>
        )}
      </Load>
    </Card>
  );
}
