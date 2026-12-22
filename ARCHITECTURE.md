# Five layers

1. React Router renders the dashboard, risk form, investor settings, picks, screener, stock research, fund analysis, portfolio, prediction history and monitoring. Recharts draws observed or explicitly reconstructed series. Vite proxies development requests. FastAPI can serve the built files.
2. FastAPI validates requests and authenticated sessions, then dispatches to the six routers in backend/routers. The profile identifier comes from the session. Stock forecasts never receive questionnaire answers.
3. forecast.py generates features, partitions observations, fits and evaluates models. FastAPI lifespan loads the newest compatible trusted bundle per name. Inference and explanations are on demand.
4. db.py owns SQLAlchemy records and sessions. The Windows launcher selects PostgreSQL with Supabase Auth. The explicit local launcher and isolated tests use SQLite. Read DATABASE_SCHEMA.md before deployment.
5. providers.py validates and caches external feeds. Yahoo daily history uses a one-hour cache. NSE and company fundamentals use a day, AMFI and MFAPI use six hours and news uses 15 minutes. Failed requests retry once and can serve marked stale snapshots. A failure cooldown limits repeated requests. Forecasts reject failed refreshes and observations over five calendar days old. The dashboard never assumes a freshly downloaded price is real time.

## Personalization

Five ordered answers each contribute 0–4 points. Multiplication by five gives 0–100. The default lower bounds for Conservative, Moderate, Balanced, Growth and Aggressive are 0, 20, 40, 60 and 80. RISK_CUTS changes the four nonzero thresholds. Historical profiles retain their assigned band.

The bands target volatility percentiles 0, 25, 50, 75 and 100 within eligible observed stocks or selected funds. Rank by absolute distance. Volatility uses the sample standard deviation of daily changes times sqrt(252), using 60 returns for stocks and up to 252 for funds. Portfolio comparisons use the same percentile among holdings. These are transparent educational heuristics without a validated suitability study. A low rank within an equity list does not establish safety. Fund returns use the last NAV on or before the target date within ten days. News sentiment counts positive and negative keyword matches without context or negation handling.

The screener and portfolio prefer individual models, with pooled coverage where available. A comparison request selects one model family. Portfolio returns are value-weighted across the same forecast horizon and price date. Missing coverage suppresses the total projection.

Portfolio edits record current share counts and average cost. A buy increases the holding at weighted average cost. A sale reduces quantity and leaves average cost unchanged. The last sale removes the holding and retains its transaction. No orders go to a broker. Enter post-split share counts and costs. The price gain excludes dividends. The separate adjusted historical chart reconstructs a basket ending at current weights, using dates common to all positions. It cannot represent actual transactions, taxes or cash flows.
