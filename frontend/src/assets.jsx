import { useState } from "react";
import { Link } from "react-router-dom";
import { api, useData, Load, Card, Form, Graph, Stamp, money, pct } from "./ui";
export function Funds({ compact = false }) {
  const [q, set] = useState(""),
    [codes, choose] = useState([]),
    [offset, page] = useState(0),
    [match, filter] = useState(false);
  const list = useData(
    "/funds?q=" +
      encodeURIComponent(q) +
      "&limit=" +
      (compact ? 3 : 20) +
      "&offset=" +
      offset,
  );
  const comparison = useData(
    codes.length ? "/funds/compare?codes=" + codes.join(",") : null,
  );
  return (
    <>
      <Card title={compact ? "Latest fund NAVs" : "Scheme explorer"}>
        {!compact && (
          <Form
            label="Search"
            submit={(b) => {
              set(b.q);
              page(0);
            }}
          >
            <label>
              Scheme name or code
              <input name="q" type="search" />
            </label>
          </Form>
        )}
        <Load req={list}>
          {(feed) => (
            <>
              {!feed.data.length && (
                <p>No schemes available for this search.</p>
              )}
              {feed.data.map((f) => (
                <div key={f.code} className="row">
                  <div>
                    {f.name}
                    <small>
                      {f.code} · {money(f.nav)} · {f.date}
                    </small>
                  </div>
                  {!compact && (
                    <button
                      aria-pressed={codes.includes(f.code)}
                      disabled={!codes.includes(f.code) && codes.length === 4}
                      onClick={() =>
                        choose(
                          codes.includes(f.code)
                            ? codes.filter((c) => c !== f.code)
                            : [...codes, f.code],
                        )
                      }
                    >
                      {codes.includes(f.code) ? "Remove" : "Analyze"}
                    </button>
                  )}
                </div>
              ))}
              <Stamp feed={feed} />
              {compact ? (
                <Link to="/funds">Compare funds →</Link>
              ) : (
                <>
                  <button disabled={!offset} onClick={() => page(offset - 20)}>
                    Previous
                  </button>
                  <button
                    disabled={feed.data.length < 20}
                    onClick={() => page(offset + 20)}
                  >
                    Next
                  </button>
                </>
              )}
            </>
          )}
        </Load>
      </Card>
      {!!codes.length && (
        <Card title="Fund comparison">
          <p>
            Ranked by volatility fit among selected funds. Compare up to four
            schemes.
          </p>
          <div className="controls">
            {codes.map((c) => (
              <button
                key={c}
                onClick={() => choose(codes.filter((k) => c !== k))}
              >
                {c} ×
              </button>
            ))}
            <label>
              <input
                type="checkbox"
                checked={match}
                onChange={() => filter(!match)}
              />{" "}
              Closest fit only
            </label>
          </div>
          <Load req={comparison}>
            {(rows) => (
              <>
                {match && rows[0]?.distance == null && (
                  <p>Select at least two funds with valid risk history.</p>
                )}
                {rows
                  .filter((r, i) => !match || (!i && r.distance != null))
                  .map((r) => (
                    <div key={r.code}>
                      <h3>{r.name || r.code}</h3>
                      {r.nav && (
                        <>
                          <p>
                            {r.category} · {money(r.nav)} as of {r.date}
                          </p>
                          <p>
                            30 days {pct(r.month)} · 1 year {pct(r.year)} ·
                            Annualized volatility {pct(r.volatility)}
                          </p>
                          <Graph rows={r.history} field="nav" format={money} />
                        </>
                      )}
                      <Stamp feed={r} />
                    </div>
                  ))}
              </>
            )}
          </Load>
        </Card>
      )}
    </>
  );
}
export function Portfolio({ compact = false }) {
  const books = useData("/portfolios"),
    [selected, select] = useState("");
  const id = selected || books.data?.[0]?.id;
  return (
    <Card
      title={compact ? "Portfolio snapshot" : "My portfolios"}
      action={compact ? <Link to="/portfolio">Manage →</Link> : null}
    >
      {!compact && (
        <Form
          label="Create portfolio"
          submit={async (b, f) => {
            const book = await api.post("/portfolios", b);
            select(book.id);
            books.retry();
            f.reset();
          }}
        >
          <label>
            New portfolio name
            <input name="name" required maxLength={60} />
          </label>
        </Form>
      )}
      <Load req={books}>
        {(rows) =>
          rows.length ? (
            <>
              {!compact && (
                <select
                  aria-label="Active portfolio"
                  value={id}
                  onChange={(e) => select(e.target.value)}
                >
                  {rows.map((r) => (
                    <option key={r.id} value={r.id}>
                      {r.name}
                    </option>
                  ))}
                </select>
              )}
              {compact && <h3>{rows[0].name}</h3>}
              <Holdings id={id} key={id} compact={compact} />
            </>
          ) : (
            <p>Create a portfolio to track your holdings.</p>
          )
        }
      </Load>
    </Card>
  );
}
function Holdings({ id, compact }) {
  const url = "/portfolios/" + id,
    req = useData(url),
    [edit, set] = useState(null);
  return (
    <>
      {!compact && (
        <Form
          key={edit?.symbol}
          label={edit ? "Update holding" : "Save holding"}
          submit={async ({ symbol, quantity, cost }, f) => {
            await api.put(url + "/" + symbol.toUpperCase(), {
              quantity: +quantity,
              cost: +cost,
            });
            set(null);
            f.reset();
            req.retry();
          }}
        >
          <label>
            NSE symbol
            <input
              name="symbol"
              required
              readOnly={!!edit}
              defaultValue={edit?.symbol}
              pattern="[A-Za-z0-9&\\-]{1,25}"
            />
          </label>
          <label>
            Shares
            <input
              name="quantity"
              type="number"
              min="1"
              max="100000000"
              required
              defaultValue={edit?.quantity}
            />
          </label>
          <label>
            Average cost per share (₹)
            <input
              name="cost"
              type="number"
              min=".01"
              step=".01"
              required
              defaultValue={edit?.cost}
            />
          </label>
          {edit && (
            <button type="button" onClick={() => set(null)}>
              Cancel
            </button>
          )}
        </Form>
      )}
      <Load req={req}>
        {(d) => (
          <>
            {d.value != null ? (
              <>
                <strong className="hero">{money(d.value)}</strong>
                <p>
                  Price gain vs entered cost {pct(d.gain)} · Volatility{" "}
                  {pct(d.volatility)}
                </p>
                {d.above_profile && (
                  <p>
                    Recent basket volatility exceeds your profile percentile
                    among these holdings.
                  </p>
                )}
                <Graph rows={d.history} field="value" format={pct} />
                <small>
                  Backcast of current holdings with adjusted prices, including
                  splits and dividends. Actual cash flows excluded.
                </small>
              </>
            ) : (
              <p>
                {d.positions.length
                  ? "Incomplete or stale prices. Valuation withheld."
                  : "No holdings yet."}
              </p>
            )}
            {d.positions.map((h) => (
              <div key={h.symbol} className="row">
                <div>
                  <Link to={"/stocks/" + h.symbol}>{h.symbol}</Link> ·{" "}
                  {h.quantity} × {money(h.cost)}
                  <small>
                    {money(h.value)} · {pct(h.weight)} · {h.date} {h.status}
                  </small>
                </div>
                {!compact && (
                  <div>
                    <button onClick={() => set(h)}>Edit</button>
                    <button
                      onClick={async () => {
                        if (confirm("Remove " + h.symbol + "?"))
                          try {
                            await api.delete(url + "/" + h.symbol);
                            set(null);
                            req.retry();
                          } catch (e) {
                            alert(e.message);
                          }
                      }}
                    >
                      Remove
                    </button>
                  </div>
                )}
              </div>
            ))}
            {!compact && (
              <details>
                <summary>Holding change history</summary>
                {d.transactions.map((t) => (
                  <p key={t.id}>
                    {t.created_at.slice(0, 10)} · {t.action} {t.symbol} ·{" "}
                    {t.quantity} at {money(t.cost)}
                  </p>
                ))}
              </details>
            )}
          </>
        )}
      </Load>
    </>
  );
}
