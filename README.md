# StockFlow

StockFlow helps a shop owner manage stock, record sales and explore demand estimates. Each account has a separate inventory. The React and TypeScript frontend calls a FastAPI backend with SQLAlchemy and PostgreSQL support.

## Try it locally

Use Python 3.12 and Node.js 24 in two terminals from the repository root.

### API

```sh
cd backend
python -m venv .venv
# Windows PowerShell users can run .venv\Scripts\Activate.ps1 instead
source .venv/bin/activate
python -m pip install -r requirements.txt
python -m unittest
python -m uvicorn main:app --reload
```

The API uses a local SQLite file by default. To use Neon, set the backend process environment variable `DATABASE_URL` to the PostgreSQL connection string from the dedicated StockFlow project before starting Uvicorn. Keep the TLS parameters. Never commit the URL or expose it to Vite. The API creates four tables on first startup. Switching databases leaves the original data in place and does not copy it.

### Dashboard

```sh
cd frontend
npm ci
npm run dev
```

Open the URL printed by Vite. Its development proxy forwards /api requests to port 8000. Run `npm run build` for type checking and a production bundle. A deployed frontend needs a reverse proxy for /api.

1. Create an account. Use a separate demo account if you want to explore sample data.
2. Choose **Load sample inventory** in an empty account to add six products with 56 days of synthetic sales.
3. Choose **Analyze sales** to see demand estimates, yesterday’s anomalies and relative sales pace for the entire inventory.
4. Use **Sell** to record a sale. **Edit** adjusts stock without recording sales. Deleting a product removes its sales history.

## API and storage

[Interactive API docs](http://127.0.0.1:8000/docs) are available locally. Register or sign in with a username and password. Send the returned token in the Authorization header as `Bearer <token>`. The dashboard keeps this token in session storage. Sign-out revokes it. Sessions expire after 12 hours.

| Endpoint | Purpose |
| --- | --- |
| POST /api/register, /api/login, /api/logout | Account and session management |
| GET or POST /api/products | List or create products |
| PUT or DELETE /api/products/{id}?version=N | Change or remove a product using its current version |
| POST /api/products/{id}/sales?version=N | Decrease stock and record units sold in one transaction |
| POST /api/demo | Seed an empty inventory |
| GET /api/insights | Train models on demand and return estimates |

Zero units means out of stock. A positive quantity at or below the reorder threshold means low stock. Stale edits and overselling return HTTP 409. Refresh before retrying.

## Model assumptions

Models use the last 28–56 complete UTC days since product creation, including at least one sale. Missing days count as zero, so stockouts and unrecorded sales can bias estimates. Today's sales enter the models tomorrow.

| Model | Output |
| --- | --- |
| XGBoost regression | Seven-day total from recursive daily predictions using weekday, one-day and seven-day lags, and a weekly average |
| Isolation Forest | Flags yesterday’s sales volume within the recent window using a 5% contamination setting |
| K-Means | Groups products by standardized average daily sales and variability, then ranks groups by mean volume. Requires three distinct profiles |

This is a development version for small inventories. Model behavior is tested on synthetic data. Accuracy on real stores is unknown. Before public deployment, add rate limiting, operational monitoring, versioned database migrations and background model jobs.

## Render

Deploy the repository root as one Python web service. Set Python to 3.12 and Node.js to 24. Use the following build and start commands.

```sh
pip install -r backend/requirements.txt && npm --prefix frontend ci --include=dev && npm --prefix frontend run build
```

```sh
cd backend && python -m uvicorn hosted:app --host 0.0.0.0 --port "$PORT"
```

Use `/healthz` for Render's health check. With a missing, blank or placeholder `DATABASE_URL` (`PENDING_NEON_URL`), only a setup page and health status are served. Replace the placeholder in Render's Environment page with the StockFlow Neon PostgreSQL connection string, then save and deploy. Use the connection URL alone, without a command, quotes or variable name. The hosted entry point requires PostgreSQL. A ready status indicates schema initialization succeeded at startup.
