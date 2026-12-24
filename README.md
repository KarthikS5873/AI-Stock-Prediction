# Folio India

Local investment research for Indian equities and mutual funds. Review price history, a risk questionnaire, fund comparisons, a holdings tracker and experimental return models. No trading or money movement.

## Open the prepared Windows workspace

**start.cmd** runs FastAPI with Supabase Auth and PostgreSQL. Complete the [private configuration](supabase/README.md#configuration) first. Open http://127.0.0.1:8000 after startup. Register with an email and a password of at least ten characters, confirm your email and complete the risk questionnaire.

Use **start-local.cmd** for the separate SQLite workspace. Existing local accounts stay there. SQLite mode sends no email.

* **NIFTY 50** lets you compare up to ten tickers using individual or pooled ensembles. Start with TCS and INFY. Open a ticker for the component forecasts and explanations.
* **Experimental direction** shows a separate five-session up/down call and its historical hit rate. The call may differ from the expected return. [See all 50 stock results and baselines](DIRECTION_RESULTS.md).
* **Portfolio** tracks multiple portfolios. Set an opening holding or record a completed buy or sell. The basket forecast requires complete coverage on a common date and horizon.
* **Predictions** shows saved runs and observed outcomes once the horizon passes and caches refresh. **Model health** shows walk-forward selection and held-out errors. Lower RMSE is better.

The prepared workspace includes 50 individual bundles and one pooled bundle. Market cache and bundles are local only. Data refresh runs with the Windows launcher, training is manual. Use Ctrl+C to stop. Forecasts are experimental. See [results and limitations](IMPLEMENTATION_STATUS.md).

## Supabase integration

[Setup, migration review and validation](supabase/README.md). The Windows launcher requires the backend database password in the ignored configuration file and stops if it is missing. Only the optional live verification script uses an Auth admin key.

## Fresh setup in PowerShell

Tested locally with Python 3.13 and Node 24. From the repository root run

```powershell
python -m venv .venv
.venv\Scripts\python -m pip install -r backend/ml.txt pytest
Set-Location frontend
npm ci
npm run build
Set-Location ../backend
../.venv/Scripts/python train.py NIFTY50 --horizon 5
../.venv/Scripts/python membership.py
../.venv/Scripts/python train.py POOLED --membership data/nifty-history.csv
../.venv/Scripts/python train_direction.py --membership data/nifty-history.csv --report ../DIRECTION_RESULTS.md --install
Set-Location ..
.\start-local.cmd
```

For a smaller run use `train.py TCS INFY RELIANCE` and skip membership, pooled and direction training. Re-run individual failures by symbol. Restart the API after training. The pinned membership dataset ends on 30 November 2026. Replace it with reviewed dated intervals to extend the pool. See [method](MODEL_DOCUMENTATION.md).

Direction training uses the cached histories and the matching individual bundles. Use a frozen cache for comparisons. Omit `--install` for an evaluation only. With `--install`, the script leaves an existing classifier untouched unless the selected model beats the previous ensemble sign and both constant baselines in overall accuracy. For a trained browser check, set both `E2E_TRAINED` and `E2E_DIRECTION` to `1` before `npm run e2e`.

The fresh setup above runs locally. To connect to the hosted project, configure the frontend and backend, rebuild and run `.\start.cmd`. Both Windows launchers start a background refresh thread. Other launch methods can use `../.venv/Scripts/python refresh.py --loop` from backend with the same environment as the API. Run one worker per database. The screener reads cached histories and may take a few minutes to populate.

## Development and tests

From backend run `../.venv/Scripts/python -m uvicorn main:app --reload` and `../.venv/Scripts/python -m pytest -q`. From frontend use `npm run dev` for hot reload, `npm test` for components and `npm run e2e` for the Windows Chrome workflow. Browser tests use isolated ports 5187 and 5188. The default tests use isolated records and substitute provider data. To exercise real comparisons and buy records, set `$env:E2E_TRAINED="1"` before running `npm run e2e` with trained TCS and INFY bundles and network access. Other feeds remain intercepted.

Read [implementation status](IMPLEMENTATION_STATUS.md), [architecture](ARCHITECTURE.md), [API](API_DOCUMENTATION.md), [data model](DATABASE_SCHEMA.md), [models](MODEL_DOCUMENTATION.md) and [deployment](DEPLOYMENT.md).
