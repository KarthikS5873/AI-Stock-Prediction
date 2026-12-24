# API v1

Open /docs or /openapi.json on the running FastAPI server for the route parameters, JSON schemas and status codes. Prefix every path below with /api/v1. Use Authorization Bearer with the token returned by registration or login. Registration with email confirmation may return a null token. Confirm the email and log in. Session expiration requires signing in again.

| Methods and paths | Purpose |
|---|---|
| GET /health | Public database check, auth mode and loaded bundle count |
| POST /auth/register, /auth/login, /auth/logout | Email and password for the first two, bearer session for logout |
| GET or PATCH /profile | Account and latest risk, change display name |
| POST /profile/risk, GET /profile/history | Submit five integer answers or read recent scores |
| GET /index, /news | Index prices and news, optional news symbol |
| GET /screener | q, positive, offset and limit. Personalized order when available |
| GET /stocks/{symbol}, /stocks/{symbol}/fundamentals | Daily price observations, indicators or company ratios |
| GET /watchlist, POST /watchlist/{symbol} | List or toggle a saved stock |
| GET or POST /predictions | Paginated history or infer with symbol, pooled boolean and optional explain model |
| GET /predictions/coverage | Tickers served by individual and pooled models |
| POST /predictions/batch | Supply 1–10 symbols and optional pooled boolean. Returns results and per-symbol errors. Saves each successful ticker once per request. |
| GET /stocks/{symbol}/statements | Annual values with reporting date and currency |
| POST /portfolios/{id}/trades/{symbol} | Record side (buy or sell), whole quantity and execution price per share in cost. Overselling returns 422. |
| GET /funds, /funds/compare | Search by q with offset and limit, compare one to four comma-separated codes |
| GET or POST /portfolios | List or create by name |
| GET /portfolios/{id} | Valuation, positions, change history and adjusted backcast |
| PUT or DELETE /portfolios/{id}/{symbol} | Set quantity and cost or remove a holding |
| GET /monitoring | Latest cache timestamps, process provider health and model results |

The screener, single forecast and batch results can include `direction` for a five-session forecast. The fields are `label` (Up or Down), `model`, `version`, `accuracy`, `balanced`, `n`, `flat` and `up_calls`. Statistics describe all historical test observations for that stock. The separate direction model is the same for individual and pooled return requests. Clients should allow missing or null direction when the classifier or recent history is unavailable and for earlier saved predictions. Monitoring reports aggregate direction results in `direction`.

Provider responses expose data, source, status and fetched time. Missing observations remain null or empty. Returns are fractional. Status 401 means missing or expired authentication, 404 conceals other users' portfolios, 409 signals conflicts or absent models, 422 means validation failed and 503 signals unavailable required data. Login, registration and prediction share a 15 requests per minute per client address limit in each process.
