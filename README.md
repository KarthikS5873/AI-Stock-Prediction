# Folio India

Local investment research for Indian equities and mutual funds. Review price history, a risk questionnaire, fund comparisons, a holdings tracker and experimental return models. No trading or money movement.

## Open the prepared Windows workspace

Double-click **start.cmd**. After startup, open http://127.0.0.1:8000 and create a local account using a password of at least ten characters. No email delivery is involved in SQLite mode. Complete the five questions, open NIFTY 50, enter TCS under NSE ticker and choose Research stock. Select a model and run a prediction. Use Ctrl+C in the server window to stop it.

This workspace has a local TCS model bundle. A fresh checkout excludes the bundle, private database and downloaded records. Rebuild them locally using the steps below. Model outputs are educational. The tested individual models did not beat the zero-return baseline on RMSE.

## Fresh setup in PowerShell

Use Python 3.11 and Node 20.20 or 22. From the repository root run

```powershell
python -m venv .venv
.venv\Scripts\python -m pip install -r backend/ml.txt pytest
Set-Location frontend
npm ci
npm run build
Set-Location ../backend
../.venv/Scripts/python train.py TCS --horizon 5
Set-Location ..
.\start.cmd
```

Use backend/requirements.txt alone for a smaller API installation without training or full model support. Run the commands from the indicated directories. In a separate shell under backend, run `../.venv/Scripts/python refresh.py --loop` to cache constituents, prices, index, news and daily NAVs. Without the refresh process, the screener uses stock histories already cached through stock research. The index list depends on NSE availability.

## Development and tests

From backend run `../.venv/Scripts/python -m uvicorn main:app --reload` and `../.venv/Scripts/python -m pytest -q`. From frontend use `npm run dev` for hot reload, `npm test` for components and `npm run e2e` for the Windows Chrome workflow. Stop the normal API before browser tests so port 8000 is free. The tests use isolated records and substitute provider data.

Read [implementation status](IMPLEMENTATION_STATUS.md), [architecture](ARCHITECTURE.md), [API](API_DOCUMENTATION.md), [data model](DATABASE_SCHEMA.md), [models](MODEL_DOCUMENTATION.md) and [deployment](DEPLOYMENT.md).
